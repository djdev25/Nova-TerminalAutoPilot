import subprocess
import os

CURRENT_DIR = os.getcwd()
_has_cded = False


def run_terminal_command(command: str, timeout: int = 30):
    global CURRENT_DIR, _has_cded
    import sys

    # If no stateful cd has executed yet, keep CURRENT_DIR synced with the current process working directory
    if not _has_cded:
        CURRENT_DIR = os.getcwd()

    # Intercept directory navigation commands (cd / Set-Location) to update the stateful CURRENT_DIR path
    cmd_stripped = command.strip()
    cmd_lower = cmd_stripped.lower()
    
    if cmd_lower == "cd" or cmd_lower == "cd ~" or cmd_lower == "set-location ~":
        CURRENT_DIR = os.path.expanduser("~")
        _has_cded = True
        return {
            "success": True,
            "command": command,
            "stdout": f"Directory changed to: {CURRENT_DIR}",
            "stderr": "",
            "return_code": 0
        }
    elif cmd_lower.startswith("cd ") or cmd_lower.startswith("set-location "):
        # Extract directory argument
        parts = cmd_stripped.split(None, 1)
        if len(parts) > 1:
            target_dir = parts[1].strip().strip('"').strip("'")
            new_dir = os.path.abspath(os.path.join(CURRENT_DIR, target_dir))
            if os.path.isdir(new_dir):
                CURRENT_DIR = new_dir
                _has_cded = True
                return {
                    "success": True,
                    "command": command,
                    "stdout": f"Directory changed to: {CURRENT_DIR}",
                    "stderr": "",
                    "return_code": 0
                }
            else:
                return {
                    "success": False,
                    "command": command,
                    "stdout": "",
                    "stderr": f"Directory does not exist: {new_dir}",
                    "return_code": 1
                }

    try:
        # On Windows, wrap the command in powershell execution if it isn't already wrapped
        if sys.platform == "win32" and not command.strip().lower().startswith("powershell"):
            escaped_command = command.replace('"', '\\"')
            command = f'powershell -NonInteractive -Command "{escaped_command}"'

        result = subprocess.run(
            command,
            shell=True,
            cwd=CURRENT_DIR,
            capture_output=True,
            text=True,
            timeout=timeout
        )

        return {
            "success": result.returncode == 0,
            "command": command,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
            "return_code": result.returncode
        }

    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "command": command,
            "stdout": "",
            "stderr": "Command timed out",
            "return_code": -1
        }

    except Exception as e:
        return {
            "success": False,
            "command": command,
            "stdout": "",
            "stderr": str(e),
            "return_code": -999
        }