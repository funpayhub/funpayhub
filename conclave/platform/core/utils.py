from __future__ import annotations

__all__ = ['replace_with_retry']

from pathlib import Path
import time
import os

def replace_with_retry(src: Path, dst: Path, attempts: int = 10, delay: float = 0.5) -> None:
    # Windows defender / OneDrive / other staff can hold a handle to path for some time.
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay)
