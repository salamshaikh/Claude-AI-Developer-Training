"""Lets scripts in sub-folders import common.py and pricing.py from the parent folder."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
