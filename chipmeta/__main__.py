# SPDX-License-Identifier: LicenseRef-Metavier-Proprietary
"""Entry point: python -m chipmeta ..."""
import os
import sys

from .cli import main

if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
        sys.exit(0)
