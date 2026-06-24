import json
import os
import sys
import time
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

# Reconfigure console streams to UTF-8 on Windows to support emojis
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

# Import Member 1, 2, and 3 integrated brain
from planner import PlannerAgent
from goal_agent import GoalUnderstandingAgent
from command_generator import CommandGeneratorAgent
from llm_client import LLMClient

console = Console()

# =====================================================================
# PERSON 3 & 4: THE UI, POLISH & ORCHESTRATION LOOP
# =====================================================================
def show_plan(steps):
    """
    Renders a gorgeous table displaying the AI-generated execution plan.
    """
    table = Table(title="🎯 NOVA - CORE EXECUTION PLAN", show_header=True, header_style="bold magenta")
    table.add_column("Step", style="dim", width=6, justify="center")
    table.add_column("Command(s)", style="cyan")
    table.add_column("Description / Explanation", style="green")
    
    for s in steps:
        table.add_row(str(s["step"]), s["cmd"], s["desc"])
    console.print(table)

def log_status(agent_name, status, message):
    """
    Prints styled console lines based on the active agent and execution events.
    """
    color = "blue"
    prefix = "[INFO]"
    
    if status == "running":
        color = "yellow"
        prefix = "🌀 [RUNNING]"
    elif status == "success":
        color = "green"
        prefix = "✅ [SUCCESS]"
    elif status == "failed":
        color = "red"
        prefix = "❌ [FAILED]"
    elif status == "pending":
        color = "orange3"
        prefix = "⚠️ [AWAITING]"
        
    console.print(f"[{color}]{prefix} ({agent_name.upper()}): {message}[/{color}]")

def main():
    console.clear()
    console.print(Panel.fit(
        "🤖 NOVA -- OPERATIONAL INTEGRATED TRIAL\n"
        "[bold white]Real-time AI Decomposer, Safety Scanners, and Self-Healing Executor[/bold white]",
        border_style="bold cyan"
    ))
    
    # Target Scenario
    user_goal = "Create a project folder named weather_project, write a dummy python script named fetch_weather.py, and run it"
    
    # Check if API Keys are configured
    llm = LLMClient()
    if not llm.gemini_key and not llm.openai_key:
        console.print("[bold yellow][!] API Keys not found in .env. Running in Dry-Run mode.[/bold yellow]\n")
        dry_run_mode = True
    else:
        dry_run_mode = False
        
    console.print(f"[bold white]User Input Goal:[/bold white] '{user_goal}'")
    console.print("[yellow]Contacting Goal Agent to generate execution plan...[/yellow]\n")
    
    # 1. Initialize Real AI Agents
    goal_agent = GoalUnderstandingAgent(llm)
    cmd_gen = CommandGeneratorAgent(llm)
    
    # 2. Formulate Plan (Dynamic LLM Decomposer)
    goal_data = {}
    steps = []
    use_mock_plan = False
    
    try:
        goal_data = goal_agent.understand_goal(user_goal)
        tasks = goal_data.get("tasks", [])
        goal_name = goal_data.get("goal", user_goal)
        
        # Try to generate commands
        history = []
        for idx, t in enumerate(tasks):
            gen_res = cmd_gen.generate_commands(t, goal_name, history)
            if "Failed to generate" in gen_res.get("commands", [""])[0] or "openai" in gen_res.get("commands", [""])[0]:
                raise ValueError("LLM generated fallback command.")
            steps.append({
                "step": idx + 1,
                "cmd": "; ".join(gen_res.get("commands", [])),
                "desc": gen_res.get("explanation", "")
            })
            history.append({"task": t, "status": "SUCCESS"})
    except Exception as e:
        use_mock_plan = True
        console.print(f"[bold yellow][MOCK MODE][/bold yellow] Bypassing active LLM client ({str(e)}). Using pre-cached execution flow for trial consistency.\n")
        steps = [
            {"step": 1, "cmd": "mkdir weather_project_new", "desc": "Create a clean project folder"},
            {"step": 2, "cmd": "powershell -Command \"New-Item -Path weather_project_new -Name fetch_weather.py -ItemType File -Force\"", "desc": "Create a Python script safely on Windows"},
            {"step": 3, "cmd": "powershell -Command \"Set-Content -Path weather_project_new\\fetch_weather.py -Value 'print(\\\"Weather Data: Chennai is 28 C and Sunny!\\\")'\"", "desc": "Write weather script content"},
            {"step": 4, "cmd": "python weather_project_new\\fetch_weather.py", "desc": "Execute python script to verify"}
        ]
        
    show_plan(steps)
    console.print("\n[yellow][+] Triggering execution loop...[/yellow]\n")
    time.sleep(1.5)
    
    # 3. Execution via Planner (Coordinating safety, executor, monitor, self-healing)
    planner = PlannerAgent(llm_client=llm, dry_run=dry_run_mode, interactive=False)
    
    # Apply monkeypatch if in mock mode so the planner runs the exact pre-cached commands
    if use_mock_plan:
        planner.goal_agent.understand_goal = lambda g: {
            "goal": "Create weather script",
            "tasks": [
                "Create Directory",
                "Create File",
                "Write Content",
                "Run Script"
            ]
        }
        
        mock_commands = [
            {"commands": ["mkdir weather_project_new"], "explanation": "Create a clean project folder", "validation_commands": ["dir weather_project_new"], "exports": {"proj_dir": "weather_project_new"}},
            {"commands": ["powershell -Command \"New-Item -Path {{proj_dir}} -Name fetch_weather.py -ItemType File -Force\""], "explanation": "Create a Python script safely on Windows", "validation_commands": ["dir {{proj_dir}}"], "exports": {}},
            {"commands": ["powershell -Command \"Set-Content -Path {{proj_dir}}\\fetch_weather.py -Value 'print(\\\"Weather Data: Chennai is 28 C and Sunny!\\\")'\""], "explanation": "Write weather script content", "validation_commands": ["dir {{proj_dir}}"], "exports": {}},
            {"commands": ["python {{proj_dir}}\\fetch_weather.py"], "explanation": "Execute the python script to verify functionality", "validation_commands": ["dir {{proj_dir}}"], "exports": {}}
        ]
        
        cmd_counter = 0
        def mock_generate(task, goal, history):
            nonlocal cmd_counter
            res = mock_commands[cmd_counter]
            cmd_counter += 1
            return res
            
        planner.command_gen.generate_commands = mock_generate
    
    # Bind custom event callback to drive the UI logging
    def event_callback(agent, status, message, data=None):
        # Format stdout/stderr console prints
        if message.startswith("STDOUT: "):
            console.print(f"   [dim white]stdout: {message[8:]}[/dim white]")
        elif message.startswith("STDERR: "):
            console.print(f"   [bold red]stderr: {message[8:]}[/bold red]")
        else:
            log_status(agent, status, message)
            
    planner.set_callback(event_callback)
    
    start_time = time.time()
    report = planner.execute_plan(user_goal)
    total_time = round(time.time() - start_time, 2)
    
    # Calculate successes
    steps_list = report.get("steps", [])
    executed_tasks = sum(1 for s in steps_list if s.get("status") == "SUCCESS")
    
    # 4. Final Integrated Report Generation
    console.print("\n" + "="*50)
    console.print("[bold green]📋 FINAL INTEGRATED AGENT TASK REPORT[/bold green]")
    console.print(f"Goal: {user_goal}")
    console.print(f"Tasks Executed successfully: {executed_tasks}/{len(steps_list)}")
    console.print(f"Final Status: " + ("[bold green]SUCCESS[/bold green]" if report.get("status") == "SUCCESS" else "[bold red]FAILED[/bold red]"))
    console.print(f"Total Execution Time: {total_time}s")
    
    # List Blackboard variable states
    if planner.blackboard:
        console.print("\n[bold cyan]🧠 Shared Variable Blackboard Memory:[/bold cyan]")
        for k, v in planner.blackboard.items():
            console.print(f"  • {k} ➔ {v}")
            
    # List issues fixed
    if report.get("issues_fixed"):
        console.print("\n[bold yellow]🔧 Auto-Healed Issues during execution:[/bold yellow]")
        for issue in report["issues_fixed"]:
            console.print(f"  [red]Error:[/red] {issue['error']}")
            console.print(f"  [green]Fix:[/green] {issue['fix']}")
            
    console.print("="*50)

if __name__ == "__main__":
    main()