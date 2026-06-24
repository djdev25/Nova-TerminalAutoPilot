import os
import json
from typing import Dict, List, Any
from llm_client import LLMClient

class GoalUnderstandingAgent:
    """
    Goal Understanding Agent: Parses natural language objectives, identifies 
    underlying constraints/platforms, and generates a structured, step-by-step task list.
    """
    def __init__(self, llm_client: LLMClient = None):
        self.client = llm_client if llm_client else LLMClient()
        self.system_instruction = (
            "You are the Goal Understanding Agent, the core planner component of an agentic CLI automation tool.\n"
            "Your role is to translate a user's high-level goal (given in natural language) into a structured plan.\n"
            "Requirements:\n"
            "1. Output a JSON object matching this schema:\n"
            "   {\n"
            "     \"goal\": \"<Clean, standardized name of the goal>\",\n"
            "     \"tasks\": [\n"
            "       \"<Task Step 1 (Clear, action-oriented phrase)>\",\n"
            "       \"<Task Step 2>\",\n"
            "       ...\n"
            "     ]\n"
            "   }\n"
            "2. Break down the goal into concrete, logical, sequential tasks. For example, if the goal is to set up an environment, "
            "make sure to check pre-requisites (like Python or Node), initialize folders/repositories, install dependencies, and run validation.\n"
            "   - Do NOT generate redundant tasks like 'Navigate to current directory' or 'cd' if the target directory is the current working directory. Likewise, if the user's goal specifies a target directory name or path (e.g., 'in 123' or 'in folder_name') and the Current Working Directory is already that directory, do NOT include tasks to create the directory or navigate into it.\n"
            "   - If the goal is to install software or tools (like Python, Git, Node, etc.), the plan must consist of a single unified task: 'Ensure <software> is installed'. Do NOT split this into separate 'Check if installed' and 'Install' tasks, because the planner executes all tasks sequentially. This single 'Ensure' task allows the command generator to produce a conditional command that checks if the software is present and exits successfully if it is already installed, or proceeds with installation if it is missing.\n"
            "   - For software installation tasks, recommend using standard package managers (like winget on Windows, brew on macOS, apt on Linux) in a single step, rather than manual step-by-step downloading of installer executables from URLs.\n"
            "   - If the goal is to delete or remove a file or folder, do NOT include tasks to create, write, or ensure it exists beforehand. The tasks should only delete the target and verify its removal.\n"
            "   - Inspect the 'Directory Contents' context provided to identify potential typos in user goals (e.g., if the user asks to delete 'coa unit notes' but the directory contains 'cao unit notes', use the existing name 'cao unit notes' for the goal and tasks).\n"
            "3. Keep task descriptions brief and actionable (e.g. 'Create virtual environment', 'Install Flask', 'Verify Flask installation').\n"
            "4. Do NOT output markdown code fences or conversational text other than the required JSON object."
        )

    def understand_goal(self, goal_str: str) -> Dict[str, Any]:
        """
        Processes a natural language goal and returns the structured tasks.
        
        Args:
            goal_str: The natural language objective (e.g. "Setup Flask environment")
            
        Returns:
            A dict with keys "goal" (str) and "tasks" (list of str).
        """
        files_list = []
        try:
            files_list = os.listdir(os.getcwd())
        except Exception:
            pass
        prompt = (
            f"User Goal: '{goal_str}'\n"
            f"Current Working Directory: '{os.getcwd().replace('\\', '/')}'\n"
            f"Directory Contents (Files/Folders): {files_list}\n\n"
            "Generate the structured JSON task list."
        )
        try:
            parsed_json = self.client.query_json(prompt, system_instruction=self.system_instruction)
            
            # Simple validation of output format
            if not isinstance(parsed_json, dict) or "goal" not in parsed_json or "tasks" not in parsed_json:
                raise ValueError("LLM response did not contain 'goal' and 'tasks' fields.")
            
            if not isinstance(parsed_json["tasks"], list):
                parsed_json["tasks"] = [str(parsed_json["tasks"])]
                
            return parsed_json
            
        except Exception as e:
            # Fallback structure in case LLM completely fails
            return {
                "goal": goal_str,
                "tasks": [
                    f"Perform task: {goal_str}"
                ],
                "error": str(e)
            }

if __name__ == "__main__":
    # Quick standalone test
    import sys
    print("Testing Goal Understanding Agent...")
    agent = GoalUnderstandingAgent()
    test_goal = "Setup Flask environment"
    if len(sys.argv) > 1:
        test_goal = " ".join(sys.argv[1:])
    
    try:
        result = agent.understand_goal(test_goal)
        print(json.dumps(result, indent=2))
    except Exception as e:
        print(f"Error executing agent: {e}")
