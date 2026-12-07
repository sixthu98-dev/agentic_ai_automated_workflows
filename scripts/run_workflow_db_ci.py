"""Run the CI verification contract locally and in GitHub Actions."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "artifacts" / "test-evidence"


def run(command: list[str]) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> int:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    try:
        run(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/test_protocol_message_contract.py",
                "tests/test_eval_batch_slo.py",
                "-v",
                f"--junitxml={EVIDENCE / 'pytest.xml'}",
            ]
        )
        run(["npm", "run", "test:ci"])
        run([sys.executable, "scripts/ci_extra_checks.py"])
    except subprocess.CalledProcessError as exc:
        print(f"CI verification failed (exit={exc.returncode})", file=sys.stderr)
        return exc.returncode or 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
