def build_recovery_payload(
        failed_command,
        error_message
):
    return {
        "failed_command": failed_command,
        "error_message": error_message
    }