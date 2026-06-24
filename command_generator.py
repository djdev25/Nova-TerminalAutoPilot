import os
import sys
import json
from typing import Dict, List, Any
from llm_client import LLMClient

class CommandGeneratorAgent:
    """
    Command Generation Agent: Translates abstract tasks into exact shell commands
    based on the current operating system, shell environment, and execution context.
    Supports Blackboard variable exports.
    """
    def __init__(self, llm_client: LLMClient = None):
        self.client = llm_client if llm_client else LLMClient()
        self.system_instruction = (
            "You are the Command Generation Agent of an agentic CLI automation tool.\n"
            "Your job is to translate a specific high-level task into concrete terminal commands and validation commands.\n"
            "Requirements:\n"
            "1. Output a JSON object matching this schema:\n"
            "   {\n"
            "     \"task\": \"<The task description provided>\",\n"
            "     \"commands\": [\"<shell command 1>\", \"<shell command 2>\", ...],\n"
            "     \"explanation\": \"<Brief plain-english explanation of what the commands do>\",\n"
            "     \"risk_level\": \"<LOW | MEDIUM | HIGH | DESTRUCTIVE>\",\n"
            "     \"validation_commands\": [\"<command 1 to verify task success>\", ...],\n"
            "     \"exports\": {\"<variable_name>\": \"<value_to_save_in_blackboard>\", ...}\n"
            "   }\n"
            "2. Keep the OS, SHELL, and execution HISTORY in mind to generate correct syntax (e.g. windows vs. linux, path separators, command chaining).\n"
            "3. Safety guidelines:\n"
            "   - LOW: Read-only operations, checking versions, listing files, creating folders, running simple python scripts.\n"
            "   - MEDIUM: Installing packages (pip, npm), running local servers, writing files, updating project configs.\n"
            "   - HIGH: Deleting directories, terminating processes, modifying global settings, using sudo.\n"
            "   - DESTRUCTIVE: Removing essential files, formatting disks, recursive deletion of root directories.\n"
            "4. Validation commands must return exit code 0 if successful, and non-zero if the task failed or is incomplete. (Avoid commands that prompt for user input).\n"
            "5. Blackboard Exports: Under the \"exports\" key, you can specify context variables that subsequent commands might reference (e.g., if you create a virtual env 'venv', export {\"venv_name\": \"venv\"} so future steps can reference it using {{venv_name}}).\n"
            "6. Do NOT output markdown code fences or conversational text other than the required JSON object.\n"
            "7. If a task is checking if a tool/dependency is installed, or ensuring it is installed (e.g., 'Ensure Python is installed'), you MUST generate conditional commands so that if the software is already present, it is a safe, successful no-op (returning exit code 0):\n"
            "   - Windows (PowerShell): Wrap the install command in an 'if' check, e.g.: if (Get-Command python -ErrorAction SilentlyContinue) { Write-Host 'Python is already installed.' } else { <install command> }\n"
            "   - Unix/Linux (Bash/Zsh): Wrap in command availability check, e.g.: if command -v python3 &>/dev/null; then echo 'Python is already installed.'; else <install command>; fi\n"
            "   - Ensure the command outputs a message stating it is already installed when the check passes.\n"
            "8. Windows/PowerShell validation commands that check file/folder existence/non-existence MUST explicitly exit with code 1 if the check fails. Since commands like 'Test-Path' return a boolean but always exit with code 0, format them as:\n"
            "   - To assert path exists: if (!(Test-Path -Path '<path>')) { exit 1 }\n"
            "   - To assert path does not exist: if (Test-Path -Path '<path>') { exit 1 }\n"
            "9. Use the 'Directory Contents' context provided to identify minor typos in paths or names and align commands with existing items on disk (e.g. if the task is 'Delete coa unit notes' but the directory contains 'cao unit notes', execute deletion on 'cao unit notes').\n"
            "10. If the overall goal specifies a target directory name or path (e.g., 'in 123' or 'in folder_name') and the Current Working Directory (CWD) is already that target directory (or ends with it), do NOT duplicate the directory name or path in your generated commands or validation commands. Generate paths relative to the CWD directly (e.g., use './hello_world.py' instead of '123/hello_world.py')."
        )

    def detect_environment(self) -> Dict[str, str]:
        """
        Detects the current OS, active shell, and working directory to feed to the LLM.
        """
        os_name = sys.platform
        if os_name == "win32":
            os_display = "Windows"
            shell = "powershell"
        elif os_name == "darwin":
            os_display = "macOS"
            shell = os.environ.get("SHELL", "/bin/zsh")
        else:
            os_display = "Linux"
            shell = os.environ.get("SHELL", "/bin/bash")
            
        files_list = []
        try:
            files_list = os.listdir(os.getcwd())
        except Exception:
            pass

        return {
            "os": os_display,
            "shell": shell,
            "cwd": os.getcwd().replace('\\', '/'),
            "files": str(files_list)
        }

    def generate_commands(
        self, 
        task: str, 
        goal: str, 
        history: List[Dict[str, Any]] = None,
        custom_env: Dict[str, str] = None
    ) -> Dict[str, Any]:
        """
        Generates platform-specific CLI command(s) and verification command(s).
        
        Args:
            task: The high-level task to convert.
            goal: The overall goal of the workflow.
            history: History of previously planned/executed tasks in this session.
            custom_env: Override OS and Shell detection (useful for testing).
        """
        env = custom_env if custom_env else self.detect_environment()
        history_formatted = json.dumps(history, indent=2) if history else "None"
        
        prompt = (
            f"Overall Goal: '{goal}'\n"
            f"Target OS: {env.get('os')}\n"
            f"Target Shell: {env.get('shell')}\n"
            f"Current Working Directory: '{env.get('cwd')}'\n"
            f"Directory Contents (Files/Folders): {env.get('files')}\n"
            f"Current Task: '{task}'\n"
            f"Execution History:\n{history_formatted}\n\n"
            "Generate the command workflow and validation command in the requested JSON format."
        )
        
        try:
            result = self.client.query_json(prompt, system_instruction=self.system_instruction)
            
            if not isinstance(result, dict):
                raise ValueError("Command generation LLM output is not a JSON object.")
                
            if "commands" not in result or not isinstance(result["commands"], list):
                result["commands"] = [result.get("commands", "echo 'No command'")]
                
            if "validation_commands" not in result or not isinstance(result["validation_commands"], list):
                result["validation_commands"] = [result.get("validation_commands", "echo 'Success'")]
                
            if "risk_level" not in result:
                result["risk_level"] = "LOW"
            else:
                result["risk_level"] = result["risk_level"].upper()
                
            if "exports" not in result:
                result["exports"] = {}
                
            return result
            
        except Exception as e:
            return {
                "task": task,
                "commands": [f"echo 'Failed to generate command for task: {task}'"],
                "explanation": f"Fallback due to generator error: {str(e)}",
                "risk_level": "LOW",
                "validation_commands": ["echo 'Fallback bypass'"],
                "exports": {}
            }

if __name__ == "__main__":
    print("Testing Command Generator Agent...")
    generator = CommandGeneratorAgent()
    test_task = "Create venv"
    test_goal = "Setup Flask environment"
    
    result = generator.generate_commands(test_task, test_goal)
    print(json.dumps(result, indent=2))
