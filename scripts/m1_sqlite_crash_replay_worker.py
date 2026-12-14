"""Crash/replay worker for EV-M1-02 SQLite reference conformance.

This is a test harness for SQLiteControlPlaneStore, not a production worker.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aras_runtime.contracts import RuntimeRequest
from aras_runtime.control_plane import SQLiteControlPlaneStore


TENANT = "m1-reference-tenant"
RUN_ID = "m1-reference-run"
TOOL = "reference.effect"
EFFECT_KEY = "m1-reference-effect"
ARGUMENTS = {"value": 7}
ARGUMENTS_SHA256 = hashlib.sha256(b'{"value":7}').hexdigest()
RESULT = {"accepted": True, "reference": "sqlite-only"}


def request() -> RuntimeRequest:
    return RuntimeRequest(
        tenant_id=TENANT,
        principal_id="m1-reference-principal",
        run_id=RUN_ID,
        workflow_id="m1-reference-workflow",
        workflow_version="1",
        idempotency_key="m1-reference-idempotency",
        correlation_id="m1-reference-correlation",
        goal="exercise durable SQLite effect replay",
        input={"value": 7},
        policy_context_ref="policy:m1-reference",
        runtime_profile="sqlite-reference",
    )


def effect(store: SQLiteControlPlaneStore) -> tuple[dict, bool]:
    return store.execute_effect(
        TENANT, TOOL, EFFECT_KEY, ARGUMENTS_SHA256, RESULT
    )


def pause_at_boundary(marker: Path, outcome: dict | None = None) -> None:
    marker.write_text(json.dumps(outcome or {}, sort_keys=True), encoding="utf-8")
    while True:
        time.sleep(1)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", required=True)
    parser.add_argument("--stage", choices=("during_effect_transaction", "after_effect", "after_replay", "resume"), required=True)
    parser.add_argument("--marker")
    args = parser.parse_args()

    store = SQLiteControlPlaneStore(args.db)
    try:
        run, duplicate_run = store.create_run(request(), "m1-sqlite-worker", "1.0")
        if args.stage == "during_effect_transaction":
            original_transaction = store.transaction

            @contextmanager
            def pause_before_commit():
                with original_transaction() as db:
                    yield db
                    pause_at_boundary(
                        Path(args.marker),
                        {"boundary": "effect_inserted_before_transaction_commit"},
                    )

            # Run the real execute_effect INSERT, then block before commit.
            store.transaction = pause_before_commit
        first, first_duplicate = effect(store)
        if args.stage == "after_effect":
            pause_at_boundary(Path(args.marker), {
                "run_duplicate": duplicate_run,
                "effect_duplicate": first_duplicate,
                "receipt_ref": first["receipt_ref"],
            })
        if args.stage == "after_replay":
            replay, replay_duplicate = effect(store)
            pause_at_boundary(Path(args.marker), {
                "run_duplicate": duplicate_run,
                "first_duplicate": first_duplicate,
                "replay_duplicate": replay_duplicate,
                "receipt_ref": first["receipt_ref"],
                "replay_receipt_ref": replay["receipt_ref"],
            })
        print(json.dumps({
            "run_duplicate": duplicate_run,
            "effect_duplicate": first_duplicate,
            "receipt_ref": first["receipt_ref"],
            "effect_count": store.effect_count(TENANT, TOOL, EFFECT_KEY),
        }, sort_keys=True), flush=True)
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
