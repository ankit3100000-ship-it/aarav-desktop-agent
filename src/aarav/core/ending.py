"""The last step of the program."""

import os
import sys


def leave(code: int) -> None:
    """End at once. Call it only when everything is saved and closed.

    The speech library crashes in Python's normal clean-up after it has used the graphics card. Windows then
    keeps the dying program for up to half a minute, and AARAV cannot be started again in that time.
    """
    for stream in (sys.stdout, sys.stderr):  # both are None without a terminal
        if stream:
            stream.flush()
    os._exit(code)
