"""Reads CPU, RAM, and storage usage using psutil."""
import os
import psutil

BYTES_PER_GB = 1024 ** 3


def get_system_stats():
    """Return current CPU, RAM, and main-drive storage stats."""
    cpu_percent = psutil.cpu_percent(interval=0.5)
    memory = psutil.virtual_memory()
    disk_path = os.path.abspath(os.sep)
    disk = psutil.disk_usage(disk_path)

    return {
        "cpu_percent": round(cpu_percent, 1),
        "ram_used_gb": round(memory.used / BYTES_PER_GB, 2),
        "ram_total_gb": round(memory.total / BYTES_PER_GB, 2),
        "ram_percent": round(memory.percent, 1),
        "disk_path": disk_path,
        "disk_used_gb": round(disk.used / BYTES_PER_GB, 2),
        "disk_total_gb": round(disk.total / BYTES_PER_GB, 2),
        "disk_percent": round(disk.percent, 1),
    }


def format_system_stats(stats=None):
    """Format system stats into a readable multi-line summary."""
    if stats is None:
        stats = get_system_stats()

    return "\n".join([
        f"CPU: {stats['cpu_percent']}%",
        f"RAM: {stats['ram_used_gb']} / {stats['ram_total_gb']} GB ({stats['ram_percent']}%)",
        f"Storage ({stats['disk_path']}): {stats['disk_used_gb']} / {stats['disk_total_gb']} GB ({stats['disk_percent']}%)",
    ])
