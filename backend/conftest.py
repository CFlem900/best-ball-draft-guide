"""Pytest configuration for the backend test suite.

Ensures `from server import ...` resolves regardless of the directory pytest
is invoked from (repo root or backend/).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
