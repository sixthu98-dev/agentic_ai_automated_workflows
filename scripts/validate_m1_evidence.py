#!/usr/bin/env python3
"""CLI for strict M1 per-gate evidence validation."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verification.m1_junit_contract import validate_m1_bundle
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--evidence-root",required=True); p.add_argument("--head-sha",required=True)
    p.add_argument("--expectations",default="config/m1-gate-expectations.json")
    a=p.parse_args()
    result=validate_m1_bundle(a.evidence_root,expected_head_sha=a.head_sha,expectations_path=a.expectations)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
    return 0 if result["status"]=="PASS" else 1
if __name__=="__main__": raise SystemExit(main())
