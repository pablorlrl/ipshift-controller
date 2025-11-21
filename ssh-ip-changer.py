import paramiko
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import json
import os
import time

MAX_RETRIES = 5
SETTINGS_FILE = "settings.json"

# ---------------------------------------------------------------------
# SSH Logic
# ---------------------------------------------------------------------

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
        # Check if the interface exists
        chan.send(f"ifconfig {iface}\n")
        time.sleep(1)
        output = ""
        while chan.recv_ready():
            output += chan.recv(65535).decode(errors="ignore")
        log_text.insert(tk.END, f"ifconfig {iface} output:\n{output}\n")
        log_text.see(tk.END)
        if "Device not found" in output or "no such device" in output.lower():
            return False
        # Check if link is up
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
            chan.recv(65535)  # Clear initial banner

            # Send su (no password expected)
            chan.send("su\n")
            time.sleep(1)
            chan.recv(65535)

            # Determine active interface
            active_iface = get_active_network_interface(chan, log_text)
            log_text.insert(tk.END, f"Active network interface detected: {active_iface}\n")
            log_text.see(tk.END)

            # AWK command for the detected interface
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

            # Wait 5 seconds before sending reboot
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

# ---------------------------------------------------------------------
# Tkinter GUI
# ---------------------------------------------------------------------

class SSHChangerApp:
    def __init__(self, root):
        self.root = root
        root.title("SSH IP Changer")
        root.geometry("700x550")
        root.resizable(False, False)

        tk.Label(root, text="Device IP:").grid(row=0, column=0, sticky="e", padx=5, pady=5)
        self.entry_ip = tk.Entry(root, width=40)
        self.entry_ip.grid(row=0, column=1, padx=5, pady=5)

        tk.Label(root, text="Username:").grid(row=1, column=0, sticky="e", padx=5, pady=5)
        self.entry_user = tk.Entry(root, width=40)
        self.entry_user.grid(row=1, column=1, padx=5, pady=5)

        tk.Label(root, text="Private Key:").grid(row=2, column=0, sticky="e", padx=5, pady=5)
        self.entry_key = tk.Entry(root, width=40)
        self.entry_key.grid(row=2, column=1, padx=5, pady=5)
        tk.Button(root, text="Browse", command=self.browse_key).grid(row=2, column=2, padx=5, pady=5)

        tk.Label(root, text="New IP:").grid(row=3, column=0, sticky="e", padx=5, pady=5)
        self.entry_new_ip = tk.Entry(root, width=40)
        self.entry_new_ip.grid(row=3, column=1, padx=5, pady=5)

        self.btn_change = tk.Button(root, text="Change IP & Reboot", command=self.run_thread, bg="#3b82f6", fg="white")
        self.btn_change.grid(row=4, column=1, pady=10)
        self.btn_save = tk.Button(root, text="Save Settings", command=self.save_settings)
        self.btn_save.grid(row=4, column=2, padx=5)

        self.log_text = tk.Text(root, height=25, width=85, wrap="word")
        self.log_text.grid(row=5, column=0, columnspan=3, padx=10, pady=10)
        self.log_text.insert(tk.END, "Logs will appear here...\n")

        self.load_settings()

    def load_settings(self):
        if not os.path.exists(SETTINGS_FILE):
            return
        try:
            with open(SETTINGS_FILE, "r") as f:
                data = json.load(f)
            self.entry_ip.insert(0, data.get("ip", ""))
            self.entry_user.insert(0, data.get("username", ""))
            self.entry_key.insert(0, data.get("private_key", ""))
            self.entry_new_ip.insert(0, data.get("new_ip", ""))
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load settings.json:\n{e}")

    def save_settings(self):
        data = {
            "ip": self.entry_ip.get().strip(),
            "username": self.entry_user.get().strip(),
            "private_key": self.entry_key.get().strip(),
            "new_ip": self.entry_new_ip.get().strip()
        }
        try:
            with open(SETTINGS_FILE, "w") as f:
                json.dump(data, f, indent=4)
            messagebox.showinfo("Saved", "Settings saved successfully.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save settings:\n{e}")

    def browse_key(self):
        path = filedialog.askopenfilename(title="Select SSH Private Key", filetypes=[("Private key files", "*.*")])
        if path:
            self.entry_key.delete(0, tk.END)
            self.entry_key.insert(0, path)

    def run_thread(self):
        ip = self.entry_ip.get().strip()
        username = self.entry_user.get().strip()
        key_path = self.entry_key.get().strip()
        new_ip = self.entry_new_ip.get().strip()

        if not all([ip, username, key_path, new_ip]):
            messagebox.showwarning("Missing Data", "Please fill in all fields.")
            return

        threading.Thread(
            target=change_ip_and_reboot,
            args=(ip, username, key_path, new_ip, self.log_text),
            daemon=True
        ).start()

# ---------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------

if __name__ == "__main__":
    root = tk.Tk()
    app = SSHChangerApp(root)
    root.mainloop()
