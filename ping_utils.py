import subprocess
import platform
import ipaddress
from concurrent.futures import ThreadPoolExecutor, as_completed
import tkinter as tk


def log_insert(log_text: tk.Text, text: str):
    """Insert text into a Text widget. Scrolls only if user is at the bottom."""
    last_visible = log_text.yview()[1]
    at_bottom = last_visible > 0.95  # near bottom

    log_text.insert(tk.END, text)
    
    if at_bottom:
        log_text.see(tk.END)


def ping_ip(ip: str) -> str:
    """Ping a single IP and return result text."""
    if platform.system().lower() == "windows":
        cmd = ["ping", "-n", "1", "-w", "250", ip]
    else:
        cmd = ["ping", "-c", "1", "-W", "1", ip]

    try:
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if result.returncode == 0:
            return f"[OK]   {ip}"
        else:
            return f"[FAIL] {ip}"
    except Exception as e:
        return f"[ERROR] {ip}: {e}"


def ping_range(start_ip: str, end_ip: str, log_text: tk.Text, max_threads: int = 200):
    """Ping a range of IPs in parallel and log results in the given tk.Text widget."""
    try:
        start_addr = ipaddress.ip_address(start_ip)
        end_addr = ipaddress.ip_address(end_ip)
    except ValueError:
        log_insert(log_text, "Invalid IP range.\n")
        return

    if end_addr < start_addr:
        log_insert(log_text, "Error: End IP must be >= Start IP.\n")
        return

    # Generate IPs
    ips = [str(ipaddress.ip_address(ip_int)) for ip_int in range(int(start_addr), int(end_addr) + 1)]
    total = len(ips)
    log_insert(log_text, f"Starting parallel scan of {total} hosts...\n")

    # Thread-safe logging helper
    def log_result(result: str):
        log_insert(log_text, result + "\n")

    # Run pings in parallel
    with ThreadPoolExecutor(max_workers=max_threads) as executor:
        futures = {executor.submit(ping_ip, ip): ip for ip in ips}
        for f in as_completed(futures):
            log_result(f.result())

    log_insert(log_text, "Scan completed.\n")
