import psutil
import os
from datetime import datetime

def get_running_processes():
    processes = []
    for proc in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent', 'status']):
        try:
            processes.append({
                "pid": proc.info['pid'],
                "name": proc.info['name'],
                "cpu_percent": proc.info['cpu_percent'],
                "memory_percent": round(proc.info['memory_percent'], 2),
                "status": proc.info['status']
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return processes

def get_high_cpu_processes(threshold=10.0):
    all_procs = get_running_processes()
    high_cpu = [p for p in all_procs if p['cpu_percent'] > threshold]
    high_cpu.sort(key=lambda x: x['cpu_percent'], reverse=True)
    return high_cpu

def get_high_memory_processes(threshold=1.0):
    all_procs = get_running_processes()
    high_mem = [p for p in all_procs if p['memory_percent'] > threshold]
    high_mem.sort(key=lambda x: x['memory_percent'], reverse=True)
    return high_mem

def get_network_stats():
    net = psutil.net_io_counters()
    return {
        "bytes_sent_mb": round(net.bytes_sent / 1024**2, 2),
        "bytes_recv_mb": round(net.bytes_recv / 1024**2, 2),
        "packets_sent": net.packets_sent,
        "packets_recv": net.packets_recv
    }

def get_monitor_report():
    return {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "high_cpu_processes": get_high_cpu_processes(),
        "high_memory_processes": get_high_memory_processes(),
        "network": get_network_stats()
    }

if __name__ == "__main__":
    import json
    result = get_monitor_report()
    print(json.dumps(result, indent=2))