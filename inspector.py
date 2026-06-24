import psutil
import os
import platform

def get_system_info():
    info = {
        "os": platform.system(),
        "os_version": platform.version(),
        "python_version": platform.python_version(),
        "hostname": platform.node()
    }
    return info

def get_cpu_usage():
    return {
        "cpu_percent": psutil.cpu_percent(interval=1),
        "cpu_cores": psutil.cpu_count(logical=False),
        "cpu_threads": psutil.cpu_count(logical=True)
    }

def get_memory_usage():
    mem = psutil.virtual_memory()
    return {
        "total_mb": round(mem.total / 1024**2, 2),
        "used_mb": round(mem.used / 1024**2, 2),
        "available_mb": round(mem.available / 1024**2, 2),
        "percent_used": mem.percent
    }

def get_disk_usage():
    disk = psutil.disk_usage('/')
    return {
        "total_gb": round(disk.total / 1024**3, 2),
        "used_gb": round(disk.used / 1024**3, 2),
        "free_gb": round(disk.free / 1024**3, 2),
        "percent_used": disk.percent
    }

def inspect_system():
    report = {
        "system": get_system_info(),
        "cpu": get_cpu_usage(),
        "memory": get_memory_usage(),
        "disk": get_disk_usage()
    }
    return report

if __name__ == "__main__":
    import json
    result = inspect_system()
    print(json.dumps(result, indent=2))