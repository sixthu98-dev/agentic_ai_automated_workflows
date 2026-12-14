"""EV-M1-02: process-kill/restart and idempotent replay against SQLite reference store."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from aras_runtime.errors import IdempotencyConflict
from aras_runtime.control_plane import SQLiteControlPlaneStore


WORKER = ROOT / "scripts" / "m1_sqlite_crash_replay_worker.py"
TENANT = "m1-reference-tenant"
TOOL = "reference.effect"
EFFECT_KEY = "m1-reference-effect"


def launch_at_boundary(tmp_path: Path, stage: str):
    db = tmp_path / "control-plane.sqlite"
    marker = tmp_path / f"{stage}.ready"
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src") + os.pathsep + str(ROOT)}
    process = subprocess.Popen(
        [sys.executable, str(WORKER), "--db", str(db), "--stage", stage, "--marker", str(marker)],
        cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and not marker.exists():
        if process.poll() is not None:
            stdout, stderr = process.communicate()
            pytest.fail(f"worker exited before boundary: rc={process.returncode}; stdout={stdout}; stderr={stderr}")
        time.sleep(0.05)
    if not marker.exists():
        process.kill()
        process.communicate(timeout=5)
        pytest.fail(f"worker did not reach boundary {stage}")
    outcome = json.loads(marker.read_text(encoding="utf-8"))
    process.kill()
    process.communicate(timeout=5)
    assert process.returncode is not None and process.returncode != 0
    return db, outcome


def resume(db: Path) -> dict:
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    completed = subprocess.run(
        [sys.executable, str(WORKER), "--db", str(db), "--stage", "resume"],
        cwd=ROOT, env=env, capture_output=True, text=True, timeout=15, check=True,
    )
    return json.loads(completed.stdout.strip().splitlines()[-1])


def effect_count(db: Path) -> int:
    store = SQLiteControlPlaneStore(db)
    try:
        return store.effect_count(TENANT, TOOL, EFFECT_KEY)
    finally:
        store.close()


def test_sigkill_inside_effect_transaction_rolls_back_then_replays_once(tmp_path):
    db, boundary = launch_at_boundary(tmp_path, "during_effect_transaction")
    assert boundary["boundary"] == "effect_inserted_before_transaction_commit"
    assert effect_count(db) == 0

    resumed = resume(db)
    assert resumed["run_duplicate"] is True
    assert resumed["effect_duplicate"] is False
    assert resumed["effect_count"] == 1
    assert effect_count(db) == 1


def test_sigkill_after_effect_commit_replays_existing_receipt(tmp_path):
    db, boundary = launch_at_boundary(tmp_path, "after_effect")
    assert boundary["effect_duplicate"] is False
    assert effect_count(db) == 1

    resumed = resume(db)
    assert resumed["run_duplicate"] is True
    assert resumed["effect_duplicate"] is True
    assert resumed["receipt_ref"] == boundary["receipt_ref"]
    assert resumed["effect_count"] == 1


def test_sigkill_after_duplicate_replay_preserves_single_effect_and_receipt(tmp_path):
    db, boundary = launch_at_boundary(tmp_path, "after_replay")
    assert boundary["first_duplicate"] is False
    assert boundary["replay_duplicate"] is True
    assert boundary["receipt_ref"] == boundary["replay_receipt_ref"]
    assert effect_count(db) == 1

    resumed = resume(db)
    assert resumed["effect_duplicate"] is True
    assert resumed["receipt_ref"] == boundary["receipt_ref"]
    assert resumed["effect_count"] == 1


def test_reusing_effect_key_with_different_arguments_fails_closed(tmp_path):
    db, _ = launch_at_boundary(tmp_path, "after_effect")
    store = SQLiteControlPlaneStore(db)
    try:
        with pytest.raises(IdempotencyConflict):
            store.execute_effect(
                TENANT, TOOL, EFFECT_KEY, "f" * 64, {"value": 999}
            )
        assert store.effect_count(TENANT, TOOL, EFFECT_KEY) == 1
    finally:
        store.close()
