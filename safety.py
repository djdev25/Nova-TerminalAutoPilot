import re

BLOCK_COMMANDS = [
    "rm -rf", "rmdir /s", "del /f", "format c:",
    "mkfs", "dd if=", ":(){:|:&};:",
    "shutdown", "reboot", "halt",
    "reg delete", "rd /s"
]

WARN_COMMANDS = [
    "pip uninstall", "npm uninstall",
    "drop table", "drop database",
    "kill", "taskkill",
    "chmod 777", "chown",
    "curl", "wget"
]

def classify_command(command: str):
    cmd_lower = command.lower().strip()

    for dangerous in BLOCK_COMMANDS:
        if dangerous in cmd_lower:
            return {
                "command": command,
                "status": "BLOCK",
                "reason": f"Dangerous pattern detected: '{dangerous}'",
                "allowed": False
            }

    for risky in WARN_COMMANDS:
        if risky in cmd_lower:
            return {
                "command": command,
                "status": "WARN",
                "reason": f"Risky operation detected: '{risky}'",
                "allowed": True
            }

    return {
        "command": command,
        "status": "SAFE",
        "reason": "No threats detected",
        "allowed": True
    }

def check_commands(commands: list):
    results = []
    for cmd in commands:
        results.append(classify_command(cmd))
    return results

if __name__ == "__main__":
    import json
    test_commands = [
        "python --version",
        "pip install flask",
        "rm -rf /",
        "curl http://example.com",
        "pip uninstall numpy",
        "shutdown /s"
    ]
    results = check_commands(test_commands)
    print(json.dumps(results, indent=2))