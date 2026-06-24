import os
import threading
import json
from typing import Any

from planner import PlannerAgent
from llm_client import LLMClient
from voice_assistant import VoiceAssistant

# Import rich components for the premium CLI experience
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.text import Text
from rich.columns import Columns

console = Console()

def make_agent_grid_panel(agent_states: dict, active_msg: str) -> Panel:
    """
    Generates a gorgeous panel showing active agent statuses.
    """
    grid_table = Table.grid(expand=True, padding=(0, 2))
    grid_table.add_column("Agent", style="bold cyan")
    grid_table.add_column("Status", justify="right")
    
    agents = ["goal_agent", "planner", "inspector", "safety", "executor", "recovery", "validator", "reporter"]
    labels = ["Goal Agent", "Planning Agent", "Inspector Agent", "Safety Agent", "Execution Agent", "Recovery Agent", "Validation Agent", "Reporting Agent"]
    
    # Build 2-column list of agents
    row_cells = []
    for idx, (ag, label) in enumerate(zip(agents, labels)):
        state = agent_states.get(ag, "idle").upper()
        color = "grey50"
        spin = " "
        if state == "RUNNING":
            color = "bold blue animate_pulse"
            spin = "🌀 "
        elif state == "SUCCESS":
            color = "bold green"
            spin = "✅ "
        elif state == "FAILED":
            color = "bold red"
            spin = "❌ "
        elif state == "PENDING":
            color = "bold yellow"
            spin = "⏳ "
            
        cell_text = Text(f"{spin}{label}: ", style="bold") + Text(state, style=color)
        row_cells.append(cell_text)
        
        if len(row_cells) == 2 or idx == len(agents) - 1:
            if len(row_cells) == 1:
                grid_table.add_row(row_cells[0], "")
            else:
                grid_table.add_row(row_cells[0], row_cells[1])
            row_cells = []
            
    panel_content = Table.grid()
    panel_content.add_row(Panel(grid_table, border_style="purple", title="Agent Status Grid"))
    panel_content.add_row(Text(f"\n⚡ Current Action: {active_msg}", style="italic yellow", overflow="ellipsis"))
    return Panel(panel_content, title="🚀 NOVA: AI-powered Terminal Auto Pilot", subtitle="Active Execution", border_style="bold blue")

def run_console_interactive():
    """
    Runs Nova interactively via the command line interface with a premium Rich layout.
    """
    console.print(Panel.fit(
        "⚡ NOVA ⚡\n[bold white]AI-powered Terminal Auto Pilot[/bold white]\n\n[bold cyan]Tip: Enter 'v' at the goal prompt to enable Voice Assistant[/bold cyan]",
        border_style="bold green",
        title="Welcome",
        subtitle="Agentic CLI Auto Pilot"
    ))
    
    llm = LLMClient()
    if not llm.gemini_key and not llm.openai_key and not llm.groq_key:
        console.print("[yellow][!] Warning: No API keys detected. Enabling dry-run mode by default.[/yellow]")
        dry_run_opt = True
    else:
        dry_run_input = console.input("[?] Enable Dry-Run mode? (y/n, default: n): ").strip().lower()
        dry_run_opt = True if dry_run_input == 'y' else False
        
    voice_mode = False
    
    # Ask for target directory
    default_dir = os.getcwd().replace('\\', '/')
    target_dir_input = console.input(f"[?] Enter target working directory (default: {default_dir}): ").strip()
    if target_dir_input:
        target_dir = os.path.abspath(target_dir_input)
        if not os.path.isdir(target_dir):
            console.print(f"[yellow][!] Directory '{target_dir}' does not exist. Creating it...[/yellow]")
            try:
                os.makedirs(target_dir, exist_ok=True)
            except Exception as e:
                console.print(f"[bold red][!] Failed to create directory: {e}. Using default directory.[/bold red]")
                target_dir = os.getcwd()
    else:
        target_dir = os.getcwd()
        
    # Change active Python process working directory to the target directory
    os.chdir(target_dir)
    
    planner = PlannerAgent(llm_client=llm, dry_run=dry_run_opt, interactive=True)
    
    console.print("\n[bold cyan][*] Nova session started. Press Ctrl+C at any prompt to exit.[/bold cyan]\n")
    
    while True:
        try:
            # Dictionaries to maintain status in the console live view
            agent_states = {
                "goal_agent": "idle",
                "planner": "idle",
                "inspector": "idle",
                "safety": "idle",
                "executor": "idle",
                "recovery": "idle",
                "validator": "idle",
                "reporter": "idle"
            }
            
            active_msg = "Starting up core workflow..."
            terminal_outputs = []
            
            assistant = None
            if voice_mode:
                assistant = VoiceAssistant()
                goal = assistant.listen_for_goal()
            else:
                goal = console.input("\n[?] Enter CLI Goal (or 'v' for voice, 'exit' / Ctrl+C to quit): ").strip()
                
            if not goal:
                continue
                
            if not voice_mode and goal.lower() == 'v':
                console.print("[bold yellow][*] Voice Recognition activated. Speak your goal now...[/bold yellow]")
                try:
                    assistant = VoiceAssistant()
                    goal = assistant.listen_for_goal()
                except Exception as e:
                    console.print(f"[bold red][!] Voice mode activation failed: {e}[/bold red]")
                    continue
                if not goal:
                    continue
            elif goal.lower() in ['exit', 'quit']:
                console.print("[yellow][*] Exiting Nova session. Goodbye![/yellow]")
                break
                
            # Callback to handle status updates and pipe them to the live display
            def rich_callback(agent: str, status: str, message: str, data: Any = None):
                nonlocal active_msg
                if agent in agent_states:
                    agent_states[agent] = status
                    
                active_msg = message
                
                # Log terminal outputs to show in live display
                if message.startswith("STDOUT: "):
                    terminal_outputs.append(f"[dim white]  {message[8:]}[/dim white]")
                elif message.startswith("STDERR: "):
                    terminal_outputs.append(f"[bold red]  {message[8:]}[/bold red]")
                else:
                    color = "blue"
                    if status == "success": color = "green"
                    if status == "failed": color = "red"
                    if status == "pending": color = "yellow"
                    terminal_outputs.append(f"[{color}][{agent.upper()}] {message}[/{color}]")

                # Speak updates out loud if Voice Mode is active
                if (voice_mode or assistant is not None) and assistant:
                    if agent == "goal_agent" and status == "success":
                        assistant.speak("Plan formulated. Beginning execution.")
                    elif agent == "planner" and status == "running" and message.startswith("Task"):
                        assistant.speak(message)
                    elif agent == "safety" and status == "failed":
                        assistant.speak("Warning. Command blocked by safety policies.")
                    elif agent == "recovery" and status == "running":
                        assistant.speak("Error detected. Attempting self-healing recovery.")
                    elif agent == "recovery" and status == "success":
                        assistant.speak("Environment healed successfully.")
                    elif agent == "planner" and status == "success" and "completed" in message:
                        assistant.speak("Goal achieved successfully.")
                    elif agent == "planner" and status == "failed":
                        assistant.speak("Execution failed.")

            planner.set_callback(rich_callback)
            
            # Setup Live display panel
            with Live(make_agent_grid_panel(agent_states, active_msg), refresh_per_second=4, auto_refresh=True) as live_view:
                
                # Start executing plan in background or running block
                def run_execution():
                    planner.execute_plan(goal)
                    
                execution_thread = threading.Thread(target=run_execution, daemon=True)
                execution_thread.start()
                
                while execution_thread.is_alive():
                    # Update panel contents dynamically
                    live_view.update(make_agent_grid_panel(agent_states, active_msg))
                    execution_thread.join(timeout=0.1)
                    
                # Final refresh once thread completes
                live_view.update(make_agent_grid_panel(agent_states, active_msg))

            # Retrieve execution report and show final report table
            report = planner.execution_report
            if not report:
                console.print("[bold red][!] Execution failed before report could be generated.[/bold red]")
                continue
                
            console.print("\n" + "=" * 60)
            console.print("[bold green]📊 FINAL EXECUTION REPORT[/bold green]")
            console.print(f"Goal: [bold white]{report.get('goal', goal)}[/bold white]")
            console.print(f"Status: " + ("[bold green]SUCCESS[/bold green]" if report.get('status') == 'SUCCESS' else "[bold red]FAILED[/bold red]"))
            
            # Output steps table
            steps_table = Table(title="Execution Steps Summary", border_style="dim")
            steps_table.add_column("Step", justify="center", style="dim")
            steps_table.add_column("Task Name", style="bold")
            steps_table.add_column("Status", justify="center")
            steps_table.add_column("Validation", justify="center")
            
            for idx, step in enumerate(report.get("steps", [])):
                st_color = "green" if step.get("status") == "SUCCESS" else "red"
                val_color = "green" if step.get("validation_status") == "PASSED" else "red"
                
                steps_table.add_row(
                    str(idx + 1),
                    step.get("task", ""),
                    f"[{st_color}]{step.get('status', 'FAILED')}[/{st_color}]",
                    f"[{val_color}]{step.get('validation_status', 'FAILED')}[/{val_color}]"
                )
            console.print(steps_table)
            
            # Output blackboard memory
            if planner.blackboard:
                bb_table = Table(title="Blackboard Variable Memory", border_style="dim")
                bb_table.add_column("Key", style="bold cyan")
                bb_table.add_column("Value", style="bold yellow")
                for k, v in planner.blackboard.items():
                    bb_table.add_row(k, str(v))
                console.print(bb_table)

            # Output self-healed errors
            if report.get("issues_fixed"):
                console.print("\n[bold yellow]⚠️ Auto-Healed Faults during execution:[/bold yellow]")
                for idx, issue in enumerate(report["issues_fixed"]):
                    console.print(f"  [bold]{idx + 1}. Error:[/bold] [red]{issue['error']}[/red]")
                    console.print(f"     [bold]Fix:[/bold] [green]{issue['fix']}[/green]")
                    
        except KeyboardInterrupt:
            console.print("\n[yellow][*] Ctrl+C detected. Exiting Nova session. Goodbye![/yellow]")
            break

if __name__ == "__main__":
    run_console_interactive()
