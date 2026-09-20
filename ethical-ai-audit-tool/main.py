"""Entry point for the complete ethical AI audit."""
from __future__ import annotations

import json

from ethical_audit.main import run_demo_audit


if __name__ == "__main__":
    print(json.dumps(run_demo_audit(), indent=2, ensure_ascii=False))
