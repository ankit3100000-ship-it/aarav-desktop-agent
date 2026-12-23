"""Starting AARAV together with Windows: a shortcut in the user's own Startup folder."""

import os
import subprocess
from pathlib import Path

LINK = (
    Path(os.environ.get("APPDATA", ""))
    / "Microsoft/Windows/Start Menu/Programs/Startup/AARAV.lnk"
)
_SCRIPT = Path(__file__).parents[3] / "scripts" / "make_shortcut.ps1"


def is_on() -> bool:
    return LINK.exists()


def switch(on: bool) -> None:
    """Raises OSError when it did not work."""
    if not on:
        LINK.unlink(missing_ok=True)
        return
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(_SCRIPT), "Startup"],
        capture_output=True,
        timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if not is_on():
        raise OSError("The Startup shortcut could not be made.")
