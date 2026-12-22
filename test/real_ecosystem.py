"""Explicit integration test against local worktrees. No writes or network access."""

from pathlib import Path
import subprocess
import sys


def test_real_pre_bump():
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-I", "-B", str(root / "scripts/check_ecosystem.py"), "--mode", "pre-bump"],
        capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "PASS pre-bump" in result.stdout
    assert "llms.txt + 10 Markdown" in result.stdout
    assert "https://dl.cleannest.si/releases/download/" in result.stdout
