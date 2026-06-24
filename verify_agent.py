import os
import sys
import unittest
from unittest.mock import MagicMock

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from llm_client import LLMClient
from goal_agent import GoalUnderstandingAgent
from command_generator import CommandGeneratorAgent
from planner import PlannerAgent

class TestTerminalAutoPilot(unittest.TestCase):
    def setUp(self):
        self.mock_client = MagicMock(spec=LLMClient)
        self.mock_client.provider = "gemini"
        
    def test_goal_agent_parsing(self):
        """
        [Problem Statement: Goal Understanding]
        Verify that GoalUnderstandingAgent correctly queries LLM and outputs tasks.
        """
        self.mock_client.query_json.return_value = {
            "goal": "Setup Flask Environment",
            "tasks": ["Check Python", "Create venv", "Install Flask"]
        }
        
        agent = GoalUnderstandingAgent(llm_client=self.mock_client)
        result = agent.understand_goal("Setup Flask environment")
        
        self.assertEqual(result["goal"], "Setup Flask Environment")
        self.assertEqual(len(result["tasks"]), 3)
        
    def test_command_generator(self):
        """
        [Problem Statement: Workflow Planning]
        Verify that CommandGeneratorAgent parses tasks and returns structured commands.
        """
        self.mock_client.query_json.return_value = {
            "task": "Create venv",
            "commands": ["python -m venv venv"],
            "explanation": "Creates a virtual environment",
            "risk_level": "LOW",
            "validation_commands": ["test -d venv"],
            "exports": {"venv_name": "venv"}
        }
        
        generator = CommandGeneratorAgent(llm_client=self.mock_client)
        result = generator.generate_commands("Create venv", "Setup Flask environment")
        
        self.assertEqual(result["task"], "Create venv")
        self.assertEqual(result["commands"][0], "python -m venv venv")
        self.assertEqual(result["exports"]["venv_name"], "venv")

    def test_software_installation_workflow(self):
        """
        [Problem Statement: Software Installation & Validation]
        Verify that the agent plans, installs, and validates software packages.
        """
        self.mock_client.query_json.side_effect = [
            # 1. Goal Decompose
            {
                "goal": "Install Package",
                "tasks": ["Install Flask package"]
            },
            # 2. Command Gen
            {
                "task": "Install Flask package",
                "commands": ["pip install flask"],
                "explanation": "Install package via pip",
                "risk_level": "MEDIUM",
                "validation_commands": ["python -c \"import flask\""],
                "exports": {}
            }
        ]
        
        planner = PlannerAgent(llm_client=self.mock_client, dry_run=True, interactive=False)
        report = planner.execute_plan("Install Flask package")
        
        self.assertEqual(report["status"], "SUCCESS")
        self.assertEqual(report["steps"][0]["task"], "Install Flask package")
        self.assertEqual(report["steps"][0]["validation_status"], "PASSED")

    def test_environment_setup_and_blackboard(self):
        """
        [Problem Statement: Environment Setup & Shared Context]
        Verify that venv creation passes variables to blackboard memory for activation.
        """
        self.mock_client.query_json.side_effect = [
            # 1. Goal Decompose
            {
                "goal": "Venv Setup",
                "tasks": ["Create Venv", "Activate Venv"]
            },
            # 2. Command Gen for Step 1
            {
                "task": "Create Venv",
                "commands": ["python -m venv my_env"],
                "explanation": "Create venv",
                "risk_level": "LOW",
                "validation_commands": ["dir"],
                "exports": {"env_dir": "my_env"}
            },
            # 3. Command Gen for Step 2 (containing blackboard variable)
            {
                "task": "Activate Venv",
                "commands": ["{{env_dir}}\\Scripts\\activate"],
                "explanation": "Activate",
                "risk_level": "LOW",
                "validation_commands": ["echo {{env_dir}}"],
                "exports": {}
            }
        ]
        
        planner = PlannerAgent(llm_client=self.mock_client, dry_run=True, interactive=False)
        report = planner.execute_plan("Setup environment and activate it")
        
        self.assertEqual(report["status"], "SUCCESS")
        self.assertEqual(planner.blackboard["env_dir"], "my_env")
        
        # Verify variable was interpolated in task 2 command
        step2_commands = report["steps"][1]["commands_attempted"]
        self.assertEqual(step2_commands[0], "my_env\\Scripts\\activate")

    def test_troubleshooting_and_self_healing(self):
        """
        [Problem Statement: Automatic Recovery / Self-Healing]
        Verify that if a command fails, the planner builds a recovery payload and heals.
        """
        self.mock_client.query_json.side_effect = [
            # 1. Goal Decompose
            {
                "goal": "Run Python Script",
                "tasks": ["Execute script"]
            },
            # 2. Command Gen
            {
                "task": "Execute script",
                "commands": ["python run.py"],
                "explanation": "Run python code",
                "risk_level": "LOW",
                "validation_commands": ["dir"],
                "exports": {}
            },
            # 3. Self-healing / Recovery Agent decision
            {
                "explanation": "Missing requests module. Install package.",
                "action": "RETRY",
                "commands": ["pip install requests"],
                "validation_commands": []
            }
        ]
        
        # Mock executor to fail on first call but succeed on second (recovery)
        planner = PlannerAgent(llm_client=self.mock_client, dry_run=False, interactive=False)
        
        # Stateful execution mocker
        exec_count = 0
        def mock_execute(cmd, shell_name="powershell"):
            nonlocal exec_count
            exec_count += 1
            if cmd == "python run.py" and exec_count == 1:
                # First attempt fails with import error
                return {"exit_code": 1, "stdout": "", "stderr": "ModuleNotFoundError: No module named 'requests'"}
            # Recovery commands and retry attempts succeed
            return {"exit_code": 0, "stdout": "Success", "stderr": ""}
            
        planner.execute_shell_command = mock_execute
        report = planner.execute_plan("Run python script")
        
        self.assertEqual(report["status"], "SUCCESS")
        self.assertEqual(len(report["issues_fixed"]), 1)
        self.assertIn("ModuleNotFoundError", report["issues_fixed"][0]["error"])
        self.assertIn("pip install requests", report["issues_fixed"][0]["fix"])

    def test_log_analysis_and_process_monitoring(self):
        """
        [Problem Statement: Log Analysis & Process Monitoring Reports]
        Verify that log analyzer runs at completion and monitor metrics are saved.
        """
        self.mock_client.query_json.side_effect = [
            # 1. Goal Decompose
            {
                "goal": "Diagnostics Test",
                "tasks": ["Run diagnosis"]
            },
            # 2. Command Gen
            {
                "task": "Run diagnosis",
                "commands": ["echo 'Diagnostics OK'"],
                "explanation": "Check connection",
                "risk_level": "LOW",
                "validation_commands": ["echo 'Done'"],
                "exports": {}
            }
        ]
        
        planner = PlannerAgent(llm_client=self.mock_client, dry_run=True, interactive=False)
        report = planner.execute_plan("Run diagnostics check")
        
        self.assertEqual(report["status"], "SUCCESS")
        
        # Verify log analysis and process monitoring summary structures exist in report
        self.assertIn("performance", report)
        self.assertIn("log_summary", report["performance"])
        self.assertIn("monitor_details", report["performance"])
        
        # Check log analyzer outputs
        log_summary = report["performance"]["log_summary"]
        self.assertEqual(log_summary.get("total_lines", 0) > 0, True)
        self.assertEqual(log_summary["summary"]["total_errors"], 0)

if __name__ == "__main__":
    print("Running Terminal Auto Pilot Problem Statement verification tests...")
    unittest.main()
