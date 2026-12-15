#!/usr/bin/env python3
"""Strict M1 bundle validator. Structural PASS never grants VERIFIED."""
from __future__ import annotations
import argparse, json, os, sys
from pathlib import Path
import jsonschema
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verification.m1_integrity import verify_record_integrity
from verification.m1_junit_contract import validate_m1_bundle

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--evidence-root",required=True)
    p.add_argument("--head-sha",default=os.environ.get("GITHUB_SHA",""))
    p.add_argument("--expectations",default=str(ROOT/"config/m1-gate-expectations.json"))
    p.add_argument("--schema",default=str(ROOT/"schemas/evidence-record.v1.json"))
    p.add_argument("--output",default="m1-validation-report.json")
    a=p.parse_args()
    root=Path(a.evidence_root).resolve()
    report=validate_m1_bundle(root,expected_head_sha=a.head_sha,expectations_path=a.expectations)
    checks=[]
    if report.get("status")=="PASS":
        schema=json.loads(Path(a.schema).read_text(encoding="utf-8"))
        validator=jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker())
        seen_trace=set(); seen_evidence=set()
        for gate in ("EV-M1-01","EV-M1-02","EV-M1-03"):
            folder=root/gate
            try:
                record=json.loads((folder/"evidence_record.json").read_text(encoding="utf-8"))
                errors=list(validator.iter_errors(record))
                if errors: raise ValueError("EVIDENCE_RECORD_SCHEMA_INVALID")
                if record["trace_id"] in seen_trace or record["evidence_id"] in seen_evidence:
                    raise ValueError("SHARED_GATE_BINDING")
                seen_trace.add(record["trace_id"]); seen_evidence.add(record["evidence_id"])
                provenance=json.loads((folder/"image-provenance.json").read_text(encoding="utf-8"))
                if provenance.get("schema_version")!="aras-image-provenance.v1" or provenance.get("image_digest")!=record.get("image_digest") or "@"+record.get("image_digest","") not in provenance.get("image_ref",""):
                    raise ValueError("ACTUAL_IMAGE_PROVENANCE_MISMATCH")
                integrity=verify_record_integrity(folder,record)
                checks.append({"gate_id":gate,"status":"PASS","integrity":integrity})
            except (OSError,ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:
                checks.append({"gate_id":gate,"status":"BLOCKED","reason_code":str(exc).split(":")[0]})
        if any(item["status"]!="PASS" for item in checks): report["status"]="BLOCKED"
    report["integrity_checks"]=checks
    report["verdict"]="UNVERIFIED"
    report["production_approval"]="NOT_GRANTED"
    Path(a.output).write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps(report,sort_keys=True))
    return 0 if report.get("status")=="PASS" else 1
if __name__=="__main__": raise SystemExit(main())
