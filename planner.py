import os
import json
import sys
from typing import Dict, List, Any

# Import Member 1 Agents (Goal and Generator)
from goal_agent import GoalUnderstandingAgent
from command_generator import CommandGeneratorAgent
from llm_client import LLMClient

# Import Member 2 Functions (Execution & Healing)
from executor import run_terminal_command
from validator import validate_command
from recovery import build_recovery_payload

# Import Member 3 Functions (as exported in __init__.py)
from safety import classify_command
from inspector import inspect_system
from monitor import get_monitor_report
from log_analyzer import analyze_log_file

class PlannerAgent:
    """
    Planner Agent: Orchestrates the overall execution workflow, tracks execution history,
    coordinates safety audits, executes commands, manages Blackboard state variables,
    tracks durations, and uses Member 3's inspector, safety, monitoring, and log analysis scripts.
    """
    def __init__(self, llm_client: LLMClient = None, dry_run: bool = False, interactive: bool = True):
        self.client = llm_client if llm_client else LLMClient()
        self.dry_run = dry_run
        self.interactive = interactive
        
        # Instantiate Member 1 components
        self.goal_agent = GoalUnderstandingAgent(self.client)
        self.command_gen = CommandGeneratorAgent(self.client)
        
        # State tracking
        self.history: List[Dict[str, Any]] = []
        self.blackboard: Dict[str, Any] = {} # Blackboard variables
        self.execution_report: Dict[str, Any] = {}
        self.current_step_callback = None
        
        # Self-healing LLM prompt configuration
        self.healing_system_instruction = (
            "You are the Self-Healing CLI Agent.\n"
            "A terminal command executed by the auto-pilot agent failed with a non-zero exit code or failed validation.\n"
            "Your job is to analyze the failure, explain why it failed, and generate a correction plan.\n"
            "Requirements:\n"
            "1. Output a JSON object matching this schema:\n"
            "   {\n"
            "     \"explanation\": \"<Brief analysis of why the command failed based on the stderr/validation output>\",\n"
            "     \"action\": \"<RETRY | ALTERNATIVE | ABORT>\",\n"
            "     \"commands\": [\"<corrected command 1>\", \"<corrected command 2>\", ...],\n"
            "     \"validation_commands\": [\"<corrected validation command 1>\", ...]\n"
            "   }\n"
            "2. Keep the OS, Shell, and context in mind.\n"
            "3. If the error is fatal or cannot be fixed via CLI commands, select 'ABORT'.\n"
            "4. Do NOT output markdown code fences or conversational text other than the required JSON object."
        )

    def set_callback(self, callback):
        """
        Register a callback function to stream progress events.
        """
        self.current_step_callback = callback

    def send_event(self, agent_name: str, status: str, message: str, data: Any = None):
        """
        Helper to send status events back to the orchestrator.
        """
        if self.current_step_callback:
            self.current_step_callback(agent_name, status, message, data)

    def interpolate(self, text: str) -> str:
        """
        Replaces {{variable_name}} with values stored in the blackboard.
        """
        for key, value in self.blackboard.items():
            text = text.replace(f"{{{{{key}}}}}", str(value))
        return text

    def execute_shell_command(self, command: str) -> Dict[str, Any]:
        """
        Executes a command using Member 2's executor function.
        """
        if self.dry_run:
            return {
                "exit_code": 0,
                "stdout": f"[Dry-Run Output] Success for: {command}",
                "stderr": ""
            }
            
        try:
            res = run_terminal_command(command)
            return {
                "exit_code": res.get("return_code", 0),
                "stdout": res.get("stdout", ""),
                "stderr": res.get("stderr", "")
            }
        except Exception as e:
            return {
                "exit_code": -1,
                "stdout": "",
                "stderr": f"Executor Exception: {str(e)}"
            }

    def self_heal(
        self, 
        task: str, 
        failed_payload: Dict[str, Any], 
        exit_code: int,
        attempt: int
    ) -> Dict[str, Any]:
        """
        Calls LLM to formulate a healing plan based on Member 2's recovery payload.
        """
        prompt = (
            f"Task: '{task}'\n"
            f"Failed Command: '{failed_payload.get('failed_command')}'\n"
            f"Exit Code: {exit_code}\n"
            f"Error Message: '{failed_payload.get('error_message')}'\n"
            f"Current Retry Attempt: {attempt}\n"
            f"OS/Shell Environment: {self.command_gen.detect_environment()}\n\n"
            "Analyze the failure and generate a correction plan in the requested JSON format."
        )
        try:
            return self.client.query_json(prompt, system_instruction=self.healing_system_instruction)
        except Exception as e:
            return {
                "explanation": f"Failed to execute self-healing: {str(e)}",
                "action": "ABORT",
                "commands": [],
                "validation_commands": []
            }

    def execute_plan(self, goal_str: str) -> Dict[str, Any]:
        """
        Orchestration loop calling all team member agents to solve the goal.
        """
        self.send_event("planner", "running", f"Initiating execution plan for goal: {goal_str}")
        
        # 1. System Inspection (Member 3)
        self.send_event("inspector", "running", "Performing system diagnostics check...")
        sys_info = {}
        try:
            sys_info = inspect_system()
            self.send_event("inspector", "success", "System inspection complete", sys_info)
        except Exception as e:
            # Safe fallback if psutil throws SystemError on disk usage path
            sys_info = {
                "system": {"os": sys.platform, "python_version": sys.version.split()[0]},
                "error": f"Failed to inspect full resources: {str(e)}"
            }
            self.send_event("inspector", "success", "System inspection fallback loaded", sys_info)
            
        # 2. Goal Understanding (Member 1)
        self.send_event("goal_agent", "running", f"Decomposing goal: '{goal_str}'")
        goal_plan = self.goal_agent.understand_goal(goal_str)
        goal_name = goal_plan.get("goal", goal_str)
        tasks = goal_plan.get("tasks", [])
        
        if not tasks:
            self.send_event("goal_agent", "failed", "No tasks identified for the goal.")
            self.send_event("planner", "failed", "Planner failed: No tasks identified.")
            return {"goal": goal_name, "status": "FAILED", "reason": "No tasks identified"}
            
        self.send_event("goal_agent", "success", f"Formulated plan with {len(tasks)} tasks", goal_plan)
        
        self.execution_report = {
            "goal": goal_name,
            "tasks_count": len(tasks),
            "status": "IN_PROGRESS",
            "system_info": sys_info,
            "steps": [],
            "issues_fixed": [],
            "blackboard": self.blackboard
        }
        
        # Open a session log file to write terminal streams (Member 3 Log Analyzer inputs)
        logs_dir = "logs"
        os.makedirs(logs_dir, exist_ok=True)
        log_filepath = os.path.join(logs_dir, "session.log")
        log_file = open(log_filepath, "w", encoding="utf-8")
        
        overall_success = True
        
        # 3. Iterate through each task
        for task_idx, task in enumerate(tasks):
            step_status = {
                "task": task,
                "status": "IN_PROGRESS",
                "commands_attempted": [],
                "validation_status": "PENDING",
                "safety_checks": []
            }
            
            self.send_event("planner", "running", f"Task {task_idx+1}/{len(tasks)}: {task}")
            
            # Translate task to CLI commands (Member 1)
            gen_data = self.command_gen.generate_commands(task, goal_name, self.history)
            commands = gen_data.get("commands", [])
            validation_commands = gen_data.get("validation_commands", [])
            explanation = gen_data.get("explanation", "")
            exports = gen_data.get("exports", {})
            
            # Interpolate blackboard variables
            commands = [self.interpolate(cmd) for cmd in commands]
            validation_commands = [self.interpolate(cmd) for cmd in validation_commands]
            
            self.send_event("planner", "running", f"Proposed command: {', '.join(commands)} ({explanation})")
            
            task_success = True
            
            # Execute commands sequentially
            for cmd in commands:
                step_status["commands_attempted"].append(cmd)
                
                # Syntax Check (Member 2 Validator)
                self.send_event("validator", "running", f"Syntax audit check: {cmd}")
                syntax_report = validate_command(cmd)
                if not syntax_report.get("valid", True):
                    self.send_event("validator", "failed", f"Syntax invalid: {syntax_report.get('reason')}")
                    task_success = False
                    overall_success = False
                    break
                    
                # Safety Audit Check (Member 3 Safety Agent)
                self.send_event("safety", "running", f"Auditing command safety: {cmd}")
                safety_report = classify_command(cmd)
                step_status["safety_checks"].append(safety_report)
                
                allowed = safety_report.get("allowed", True)
                status = safety_report.get("status", "SAFE")
                reason = safety_report.get("reason", "")
                
                if not allowed or status == "BLOCK":
                    self.send_event("safety", "failed", f"Safety block on: {cmd}. Warning: {reason}")
                    task_success = False
                    overall_success = False
                    break
                    
                self.send_event("safety", "success", f"Safety passed (Status: {status})")
                
                # Warn Interactive Prompt
                if status == "WARN" and self.interactive and not self.dry_run:
                    self.send_event("planner", "pending", f"Awaiting user approval for risky command: {reason}...")
                    confirm = input(f"\n[?] Warning: Command '{cmd}' is flagged as risky. Proceed? (y/n): ").strip().lower()
                    if confirm != 'y':
                        self.send_event("planner", "failed", "Command execution rejected by user.")
                        task_success = False
                        overall_success = False
                        break
                
                # Command Execution (Member 2 Executor)
                self.send_event("executor", "running", f"Executing CLI: {cmd}")
                exec_result = self.execute_shell_command(cmd)
                
                # Write to session.log for log analyzer later
                if exec_result["stdout"]:
                    self.send_event("executor", "running", f"STDOUT: {exec_result['stdout'].strip()}")
                    log_file.write(f"STDOUT: {exec_result['stdout'].strip()}\n")
                if exec_result["stderr"]:
                    self.send_event("executor", "running", f"STDERR: {exec_result['stderr'].strip()}")
                    log_file.write(f"STDERR: {exec_result['stderr'].strip()}\n")
                
                if exec_result["exit_code"] != 0:
                    error_msg = exec_result["stderr"] if exec_result["stderr"] else "Failed with non-zero exit code."
                    self.send_event("executor", "failed", f"Execution failed: {error_msg}")
                    
                    # Build recovery payload using Member 2's function
                    fail_payload = build_recovery_payload(cmd, error_msg)
                    
                    # Self-Healing Loop
                    healed = False
                    for attempt in range(1, 3):
                        self.send_event("recovery", "running", f"Self-healing error (Attempt {attempt}/2)...")
                        
                        healing_plan = self.self_heal(
                            task=task,
                            failed_payload=fail_payload,
                            exit_code=exec_result["exit_code"],
                            attempt=attempt
                        )
                        
                        action = healing_plan.get("action", "ABORT").upper()
                        healing_explanation = healing_plan.get("explanation", "")
                        recovery_commands = healing_plan.get("commands", [])
                        
                        recovery_commands = [self.interpolate(rc) for rc in recovery_commands]
                        
                        self.send_event("recovery", "running", f"Healing strategy: {healing_explanation}")
                        
                        if action == "ABORT" or not recovery_commands:
                            self.send_event("recovery", "failed", "Self-healing unable to fix issue automatically.")
                            break
                            
                        # Run recovery commands
                        recovery_success = True
                        for r_cmd in recovery_commands:
                            self.send_event("executor", "running", f"Running recovery command: {r_cmd}")
                            r_res = self.execute_shell_command(r_cmd)
                            # Write recovery logs to file
                            if r_res["stdout"]: log_file.write(f"STDOUT (Recovery): {r_res['stdout'].strip()}\n")
                            if r_res["stderr"]: log_file.write(f"STDERR (Recovery): {r_res['stderr'].strip()}\n")
                            
                            if r_res["exit_code"] != 0:
                                recovery_success = False
                                fail_payload = build_recovery_payload(r_cmd, r_res["stderr"])
                                exec_result = r_res
                                break
                                
                        if recovery_success:
                            self.send_event("recovery", "success", "Self-healing successfully resolved errors!")
                            self.execution_report["issues_fixed"].append({
                                "error": error_msg,
                                "fix": f"Executed recovery commands: {', '.join(recovery_commands)}"
                            })
                            healed = True
                            break
                            
                    if not healed:
                        task_success = False
                        break
                        
            # Verification/Validation step (Executing validation commands using the runner)
            if task_success:
                validation_passed = True
                for val_cmd in validation_commands:
                    self.send_event("validator", "running", f"Running validation check: {val_cmd}")
                    
                    # Validate syntax of validation command first
                    val_syntax = validate_command(val_cmd)
                    if not val_syntax.get("valid", True):
                        self.send_event("validator", "failed", f"Validation command syntax invalid: {val_syntax.get('reason')}")
                        validation_passed = False
                        break
                        
                    # Execute validation command
                    val_res = self.execute_shell_command(val_cmd)
                    if val_res["exit_code"] != 0:
                        self.send_event("validator", "failed", f"Validation check failed: {val_cmd}")
                        validation_passed = False
                        
                        # Self-healing on validation check failure
                        self.send_event("recovery", "running", "Attempting self-healing on validation check...")
                        fail_payload = build_recovery_payload(val_cmd, "Validation command returned non-zero exit code.")
                        healing_plan = self.self_heal(
                            task=task,
                            failed_payload=fail_payload,
                            exit_code=val_res["exit_code"],
                            attempt=1
                        )
                        
                        heal_cmds = healing_plan.get("commands", [])
                        if heal_cmds:
                            for h_cmd in heal_cmds:
                                self.execute_shell_command(self.interpolate(h_cmd))
                            # Re-run validation
                            val_recheck = self.execute_shell_command(val_cmd)
                            if val_recheck["exit_code"] == 0:
                                validation_passed = True
                                self.send_event("recovery", "success", "Self-healed validation failure!")
                                self.execution_report["issues_fixed"].append({
                                    "error": f"Validation failed for: {val_cmd}",
                                    "fix": f"Self-healed with validation recovery commands."
                                })
                                break
                        break
                        
                if validation_passed:
                    step_status["status"] = "SUCCESS"
                    step_status["validation_status"] = "PASSED"
                    self.history.append({"task": task, "status": "SUCCESS"})
                    
                    # Store exports in blackboard
                    for k, v in exports.items():
                        resolved_val = self.interpolate(str(v))
                        self.blackboard[k] = resolved_val
                        self.send_event("planner", "running", f"Blackboard Saved: {k} = {resolved_val}")
                        
                    self.send_event("planner", "success", f"Completed: {task}")
                else:
                    step_status["status"] = "FAILED"
                    step_status["validation_status"] = "FAILED"
                    self.history.append({"task": task, "status": "FAILED"})
                    task_success = False
                    overall_success = False
            else:
                step_status["status"] = "FAILED"
                self.history.append({"task": task, "status": "FAILED"})
                overall_success = False
                
            self.execution_report["steps"].append(step_status)
            
            if not task_success:
                break
                
        # Close the log file
        log_file.close()
        
        # 4. Compile monitoring and log summaries (Member 3)
        self.send_event("reporter", "running", "Compiling monitoring and log summaries...")
        
        self.send_event("monitor", "running", "Fetching process monitor snapshots...")
        monitor_report = {}
        try:
            monitor_report = get_monitor_report()
            self.send_event("monitor", "success", "Process monitor details retrieved", monitor_report)
        except Exception as e:
            monitor_report = {"error": f"Failed to read monitor data: {str(e)}"}
            self.send_event("monitor", "success", "Monitor fallback loaded", monitor_report)
            
        # Analyze log files
        self.send_event("log_analyzer", "running", "Running file log parsing statistics...")
        log_report = {}
        try:
            log_report = analyze_log_file(log_filepath)
            self.send_event("log_analyzer", "success", "Log file analysis complete", log_report)
        except Exception as e:
            log_report = {"error": f"Failed to analyze log file: {str(e)}"}
            self.send_event("log_analyzer", "success", "Log analyzer fallback loaded", log_report)
            
        self.execution_report["performance"] = {
            "elapsed_seconds": 0.0,  # CLI timer handles overall time, or we can use delta
            "monitor_details": monitor_report,
            "log_summary": log_report
        }
        
        self.execution_report["status"] = "SUCCESS" if overall_success else "FAILED"
        self.save_execution_report()
        
        self.send_event("reporter", "success", "Reporting completed successfully.")
        
        # Finalize status grid for all agents to clear any stuck 'running' states
        executor_failed = any(step.get("status") == "FAILED" and step.get("validation_status") != "FAILED" for step in self.execution_report.get("steps", []))
        validator_failed = any(step.get("validation_status") == "FAILED" for step in self.execution_report.get("steps", []))
        safety_failed = any(any(sc.get("status") == "BLOCK" for sc in step.get("safety_checks", [])) for step in self.execution_report.get("steps", []))
        
        if overall_success:
            self.send_event("executor", "success", "Executor completed successfully.")
            self.send_event("validator", "success", "Validator completed successfully.")
            self.send_event("safety", "success", "Safety checks passed.")
            if self.execution_report.get("issues_fixed"):
                self.send_event("recovery", "success", "Recovery completed successfully.")
            else:
                self.send_event("recovery", "idle", "Recovery not needed.")
            self.send_event("planner", "success", f"Goal execution completed: {self.execution_report['status']}", self.execution_report)
        else:
            self.send_event("planner", "failed", f"Goal execution completed: {self.execution_report['status']}", self.execution_report)
            
            if executor_failed:
                self.send_event("executor", "failed", "Executor encountered errors.")
            else:
                has_commands = any(step.get("commands_attempted") for step in self.execution_report.get("steps", []))
                self.send_event("executor", "success" if has_commands else "idle", "Executor finished.")
                
            if validator_failed:
                self.send_event("validator", "failed", "Validator detected failure.")
            else:
                has_validation = any(len(step.get("commands_attempted", [])) > 0 for step in self.execution_report.get("steps", []))
                self.send_event("validator", "success" if has_validation else "idle", "Validator finished.")
                
            if safety_failed:
                self.send_event("safety", "failed", "Safety check blocked execution.")
            else:
                self.send_event("safety", "success", "Safety checks finished.")
                
            recovery_attempted = executor_failed or validator_failed
            if recovery_attempted:
                self.send_event("recovery", "failed", "Recovery failed to heal errors.")
            else:
                self.send_event("recovery", "idle", "Recovery not active.")
                
        return self.execution_report

    def save_execution_report(self):
        """
        Saves the execution history and outcome to a JSON report file.
        """
        logs_dir = "logs"
        os.makedirs(logs_dir, exist_ok=True)
        report_filename = os.path.join(logs_dir, "execution_report.json")
        try:
            with open(report_filename, "w", encoding="utf-8") as f:
                json.dump(self.execution_report, f, indent=2)
            print(f"\n[+] Execution report saved to: {os.path.abspath(report_filename)}")
        except Exception as e:
            print(f"[!] Failed to write execution report file: {e}")

if __name__ == "__main__":
    print("Testing Integrated Planner Agent (Dry-Run mode)...")
    planner = PlannerAgent(dry_run=True, interactive=False)
    
    def mock_callback(agent, status, message, data=None):
        print(f"[{agent.upper()} - {status.upper()}] {message}")
        
    planner.set_callback(mock_callback)
    
    test_goal = "Setup Flask environment"
    report = planner.execute_plan(test_goal)
    print(f"\nOverall Execution Status: {report['status']}")
