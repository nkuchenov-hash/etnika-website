#!/usr/bin/env python3
"""Compatibility entrypoint: test the current December tariff widget, not the archived v3 design."""
import runpy
import sys
from pathlib import Path
if "--local" not in sys.argv:
    sys.argv.append("--local")
runpy.run_path(str(Path(__file__).with_name("verify_live_prices.py")),run_name="__main__")
