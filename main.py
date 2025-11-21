# main.py

import tkinter as tk
from gui import SSHChangerApp

if __name__ == "__main__":
    root = tk.Tk()
    app = SSHChangerApp(root)
    root.mainloop()
