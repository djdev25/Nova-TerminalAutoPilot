import os
import re
from datetime import datetime

LOG_PATTERNS = {
    "ERROR": r'(error|exception|failed|failure|critical)',
    "WARNING": r'(warning|warn|deprecated)',
    "SUCCESS": r'(success|completed|done|installed|ok)'
}

def analyze_log_file(filepath: str):
    if not os.path.exists(filepath):
        return {"error": f"File not found: {filepath}"}

    results = {
        "file": filepath,
        "total_lines": 0,
        "errors": [],
        "warnings": [],
        "successes": [],
        "summary": {}
    }

    with open(filepath, 'r', errors='ignore') as f:
        lines = f.readlines()

    results["total_lines"] = len(lines)

    for i, line in enumerate(lines, 1):
        line_lower = line.lower().strip()

        if re.search(LOG_PATTERNS["ERROR"], line_lower):
            results["errors"].append({
                "line_number": i,
                "content": line.strip()
            })
        elif re.search(LOG_PATTERNS["WARNING"], line_lower):
            results["warnings"].append({
                "line_number": i,
                "content": line.strip()
            })
        elif re.search(LOG_PATTERNS["SUCCESS"], line_lower):
            results["successes"].append({
                "line_number": i,
                "content": line.strip()
            })

    results["summary"] = {
        "total_errors": len(results["errors"]),
        "total_warnings": len(results["warnings"]),
        "total_successes": len(results["successes"]),
        "health": "CRITICAL" if len(results["errors"]) > 5
                  else "WARN" if len(results["errors"]) > 0
                  else "HEALTHY"
    }

    return results

def analyze_text_lines(lines: list):
    results = {"errors": [], "warnings": [], "successes": []}

    for i, line in enumerate(lines, 1):
        line_lower = line.lower().strip()
        if re.search(LOG_PATTERNS["ERROR"], line_lower):
            results["errors"].append({"line_number": i, "content": line.strip()})
        elif re.search(LOG_PATTERNS["WARNING"], line_lower):
            results["warnings"].append({"line_number": i, "content": line.strip()})
        elif re.search(LOG_PATTERNS["SUCCESS"], line_lower):
            results["successes"].append({"line_number": i, "content": line.strip()})

    return results

if __name__ == "__main__":
    import json

    # Create a dummy log file to test
    dummy_log = "test_log.txt"
    with open(dummy_log, 'w') as f:
        f.write("System started successfully\n")
        f.write("Loading modules... done\n")
        f.write("WARNING: Low disk space detected\n")
        f.write("ERROR: Failed to connect to database\n")
        f.write("ERROR: Exception in thread main\n")
        f.write("Retrying connection...\n")
        f.write("Connection completed successfully\n")

    result = analyze_log_file(dummy_log)
    print(json.dumps(result, indent=2))