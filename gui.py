# gui.py

import tkinter as tk
from tkinter import filedialog, messagebox
import threading

from ssh_logic import change_ip_and_reboot
from settings_manager import load_settings, save_settings
from ping_utils import ping_range


class SSHChangerApp:
    def __init__(self, root):
        self.root = root
        root.title("SSH IP Changer")
        root.geometry("750x750")
        root.resizable(False, False)

        # ---------------------------------------------------------
        # SSH IP CHANGE SECTION
        # ---------------------------------------------------------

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

        self.btn_change = tk.Button(
            root, text="Change IP & Reboot",
            command=self.run_ssh_thread,
            bg="#3b82f6", fg="white"
        )
        self.btn_change.grid(row=4, column=1, pady=10)

        self.btn_save = tk.Button(root, text="Save Settings", command=self.save_settings_clicked)
        self.btn_save.grid(row=4, column=2, padx=5)

        # ---------------------------------------------------------
        # PING RANGE SECTION
        # ---------------------------------------------------------

        separator = tk.Label(root, text="━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        separator.grid(row=5, column=0, columnspan=3, pady=10)

        tk.Label(root, text="Ping From:").grid(row=6, column=0, sticky="e", padx=5, pady=5)
        self.entry_ping_from = tk.Entry(root, width=40)
        self.entry_ping_from.grid(row=6, column=1, padx=5, pady=5)

        tk.Label(root, text="Ping To:").grid(row=7, column=0, sticky="e", padx=5, pady=5)
        self.entry_ping_to = tk.Entry(root, width=40)
        self.entry_ping_to.grid(row=7, column=1, padx=5, pady=5)

        self.btn_ping = tk.Button(
            root, text="Ping Range",
            command=self.run_ping_thread,
            bg="#16a34a", fg="white"
        )
        self.btn_ping.grid(row=8, column=1, pady=10)

        # ---------------------------------------------------------
        # LOG SECTION
        # ---------------------------------------------------------

        tk.Label(root, text="Logs:").grid(row=9, column=0, sticky="w", padx=10)

        self.log_text = tk.Text(root, height=25, width=95, wrap="word")
        self.log_text.grid(row=10, column=0, columnspan=3, padx=10, pady=10)
        self.log_text.insert(tk.END, "Logs will appear here...\n")

        # Load saved settings
        self.load_settings()

    # -----------------------------------------------------------------
    # SETTINGS
    # -----------------------------------------------------------------

    def load_settings(self):
        settings = load_settings()
        self.entry_ip.insert(0, settings.get("ip", ""))
        self.entry_user.insert(0, settings.get("username", ""))
        self.entry_key.insert(0, settings.get("private_key", ""))
        self.entry_new_ip.insert(0, settings.get("new_ip", ""))
        self.entry_ping_from.insert(0, settings.get("ping_from", ""))
        self.entry_ping_to.insert(0, settings.get("ping_to", ""))

    def save_settings_clicked(self):
        data = {
            "ip": self.entry_ip.get().strip(),
            "username": self.entry_user.get().strip(),
            "private_key": self.entry_key.get().strip(),
            "new_ip": self.entry_new_ip.get().strip(),
            "ping_from": self.entry_ping_from.get().strip(),
            "ping_to": self.entry_ping_to.get().strip(),
        }
        save_settings(data)
        messagebox.showinfo("Saved", "Settings saved successfully.")

    # -----------------------------------------------------------------
    # BROWSE FILE
    # -----------------------------------------------------------------

    def browse_key(self):
        path = filedialog.askopenfilename(
            title="Select SSH Private Key",
            filetypes=[("Private key files", "*.*")]
        )
        if path:
            self.entry_key.delete(0, tk.END)
            self.entry_key.insert(0, path)

    # -----------------------------------------------------------------
    # THREAD HANDLERS
    # -----------------------------------------------------------------

    def run_ssh_thread(self):
        ip = self.entry_ip.get().strip()
        username = self.entry_user.get().strip()
        key_path = self.entry_key.get().strip()
        new_ip = self.entry_new_ip.get().strip()

        if not all([ip, username, key_path, new_ip]):
            messagebox.showwarning("Missing Data", "Please fill in all SSH fields.")
            return

        threading.Thread(
            target=change_ip_and_reboot,
            args=(ip, username, key_path, new_ip, self.log_text),
            daemon=True
        ).start()

    def run_ping_thread(self):
        start_ip = self.entry_ping_from.get().strip()
        end_ip = self.entry_ping_to.get().strip()

        if not start_ip or not end_ip:
            messagebox.showwarning("Missing Data", "Please enter both From and To IPs.")
            return

        # Launch parallel ping in a thread so GUI does not freeze
        threading.Thread(
            target=ping_range,
            args=(start_ip, end_ip, self.log_text),
            daemon=True
        ).start()
