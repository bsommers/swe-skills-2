#!/usr/bin/env python3
"""Backwards-compatible shim forwarding to skills/routing-work-across-harnesses/scripts/detect-harness.py."""
import importlib.util
import sys
from pathlib import Path

_TARGET = Path(__file__).resolve().parent.parent / "skills" / "routing-work-across-harnesses" / "scripts" / "detect-harness.py"
_SPEC = importlib.util.spec_from_file_location("detect_harness_canonical", _TARGET)
_MOD = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(_MOD)
globals().update({k: v for k, v in vars(_MOD).items() if not k.startswith("__")})

if __name__ == "__main__":
    sys.exit(_MOD.main())
