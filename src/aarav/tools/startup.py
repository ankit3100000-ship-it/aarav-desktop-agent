"""Starting AARAV together with Windows.

An entry in the user's own "Run" list, without administrator rights. Windows works through this list
before the Startup folder, which on a laptop with many start-up programs came minutes later.
"""

import sys
import winreg
from pathlib import Path

KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
NAME = "AARAV"
APP = Path(sys.executable).with_name("aarav-app.exe")


def is_on() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KEY) as key:
            return bool(winreg.QueryValueEx(key, NAME)[0])
    except FileNotFoundError:
        return False


def switch(on: bool) -> None:
    """Raises OSError when it did not work."""
    if on and not APP.exists():
        raise OSError(f"{APP} is missing. Run: uv sync")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, KEY) as key:
        if on:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, f'"{APP}"')
        elif is_on():
            winreg.DeleteValue(key, NAME)
