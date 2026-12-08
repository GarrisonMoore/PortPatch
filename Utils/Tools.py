import os
import subprocess

"""
colors
"""
RED = '\033[91m'
GREEN = '\033[92m'
YELLOW = '\033[93m'
BLUE = '\033[94m'
MAGENTA = '\033[95m'
CYAN = '\033[96m'
WHITE = '\033[97m'
RESET = '\033[0m'

def clear_terminal():
    """
    Helper method to clear terminal output.
    """
    command = "cls" if os.name == "nt" else "clear"
    subprocess.run(command, shell=True)

def truncate_text(text: str, max_len: int = 15) -> str:
    return text if len(text) <= max_len else text[:max_len - 3] + "..."
