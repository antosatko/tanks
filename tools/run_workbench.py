#!/usr/bin/env python3
"""Start the local Tanks workbench: python tools/run_workbench.py --open"""
from pathlib import Path
import sys

TOOLS = Path(__file__).resolve().parent
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from workbench.server import main  # noqa: E402

if __name__ == "__main__":
    main()
