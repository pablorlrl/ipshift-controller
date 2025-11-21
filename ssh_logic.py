# ssh_logic.py

import paramiko
import time
import tkinter as tk

MAX_RETRIES = 5


def run_commands_channel(chan, commands, log_text):
    """Run commands over a persistent SSH channel and log outputs."""
    for cmd in commands:
        log_text.insert(tk.END, f"$ {cmd}\n")
        log_text.see(tk.END)
        chan.send(cmd + "\n")
        time.sleep(1)

        while chan.recv_ready():
            output = chan.recv(65535).decode(errors="ignore")
            log_text.insert(tk.END, output)
            log_text.see(tk.END)


def get_active_network_interface(chan, log_text):
    """Determine which network interface (eth0 or eth1) is active."""

    def check_interface(iface):
        chan.send(f"ifconfig {iface}\n")
        time.sleep(1)

        output = ""
        while chan.recv_ready():
            output += chan.recv(65535).decode(errors="ignore")

        log_text.insert(tk.END, f"ifconfig {iface} output:\n{output}\n")
        log_text.see(tk.END)

        if "Device not found" in output or "no such device" in output.lower():
            return False

        chan.send(f"ethtool {iface}\n")
        time.sleep(1)

        ethtool_output = ""
        while chan.recv_ready():
            ethtool_output += chan.recv(65535).decode(errors="ignore")

        log_text.insert(tk.END, f"ethtool {iface} output:\n{ethtool_output}\n")
        log_text.see(tk.END)

        return "Link detected: yes" in ethtool_output

    if check_interface("eth0"):
        return "eth0"
    elif check_interface("eth1"):
        return "eth1"
    else:
        raise Exception("Neither eth0 nor eth1 are available or active.")


def change_ip_and_reboot(ip, username, key_path, new_ip, log_text):
    log_prefix = "[ChangeIPAddressThroughSSHAndRebootDevice]"
    log_text.insert(tk.END, f"{log_prefix} -> Start. device={ip}, new IP={new_ip}\n\n")
    log_text.see(tk.END)

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            log_text.insert(tk.END, f"{log_prefix} Attempt {attempt}/{MAX_RETRIES}\n")
            log_text.see(tk.END)

            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            client.connect(ip, username=username, key_filename=key_path, look_for_keys=False)

            chan = client.invoke_shell()
            time.sleep(1)
            chan.recv(65535)

            chan.send("su\n")
            time.sleep(1)
            chan.recv(65535)

            active_iface = get_active_network_interface(chan, log_text)
            log_text.insert(tk.END, f"Active network interface detected: {active_iface}\n")
            log_text.see(tk.END)

            awk_cmd = (
                f"awk '{{"
                f"if ($0 ~ /^iface[[:space:]]+{active_iface}[[:space:]]+inet[[:space:]]+static$/) "
                f"{{inblock=1; print; print \"        address {new_ip}\"; next;}} "
                f"if (inblock && /^iface[[:space:]]+/) {{inblock=0;}} "
                f"if (inblock && /^[[:space:]]*address[[:space:]]+/) {{next;}} "
                f"print;"
                f"}}' /etc/network/interfaces > /tmp/interfaces.new && mv /tmp/interfaces.new /etc/network/interfaces"
            )

            commands = [
                "echo '===== BEFORE ====='",
                "cat /etc/network/interfaces",
                "mount -o remount,rw /",
                awk_cmd,
                "mount -o remount,ro /",
                "echo '===== AFTER ====='",
                "cat /etc/network/interfaces"
            ]

            run_commands_channel(chan, commands, log_text)

            log_text.insert(tk.END, "Waiting 5 seconds before reboot...\n")
            log_text.see(tk.END)
            time.sleep(5)

            run_commands_channel(chan, ["reboot"], log_text)
            log_text.insert(tk.END, "Reboot command sent.\n")
            log_text.see(tk.END)

            client.close()
            log_text.insert(tk.END, f"{log_prefix} -> Success!\n")
            log_text.see(tk.END)
            return True

        except Exception as ex:
            log_text.insert(tk.END, f"{log_prefix} Attempt {attempt} failed: {ex}\n\n")
            log_text.see(tk.END)
            time.sleep(3)

    log_text.insert(tk.END, f"{log_prefix} -> Failed after {MAX_RETRIES} attempts.\n")
    log_text.see(tk.END)
    return False
