#!/usr/bin/env python3
"""Package one completed gate's JUnit output into an UNVERIFIED evidence bundle.

This command does not execute tests, attest evidence, lock evidence, or grant VERIFIED.
It binds a completed single-suite JUnit report to one gate and computes RFC 8785 hashes.
"""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, uuid, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verification.m1_integrity import canonical_json_bytes, sha256_bytes, write_integrity_fields

GATES={"EV-M1-01":5,"EV-M1-02":4,"EV-M1-03":4}
SHA=re.compile(r"^[0-9a-f]{40}$")
IMAGE=re.compile(r"^sha256:[0-9a-f]{64}$")
REQUIRED={"trace_id","gate_id","evidence_id","head_sha","image_digest"}

def main()->int:
    p=argparse.ArgumentParser()
    p.add_argument("--gate-id",required=True,choices=sorted(GATES))
    p.add_argument("--junit",required=True)
    p.add_argument("--output-root",default="artifacts/m1-fault-injection")
    p.add_argument("--head-sha",default="")
    p.add_argument("--image-digest",default="")
    p.add_argument("--repository",default="sixthu98-dev/agentic_ai_automated_workflows")
    a=p.parse_args()
    if not SHA.fullmatch(a.head_sha) or not IMAGE.fullmatch(a.image_digest):
        p.error("head-sha and immutable sha256 image-digest are required")
    source=Path(a.junit).resolve(strict=True)
    raw=source.read_bytes()
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper(): p.error("DTD/entity XML prohibited")
    root=ET.fromstring(raw)
    if root.tag!="testsuite": p.error("input must be a single testsuite JUnit root")
    cases=root.findall("./testcase")
    expected=GATES[a.gate_id]
    if len(cases)!=expected: p.error(f"expected {expected} testcases, got {len(cases)}")
    seen=set(); failures=errors=skipped=0
    for case in cases:
        identity=(case.get("classname"),case.get("name"))
        if not all(identity) or identity in seen: p.error("missing or duplicate testcase identity")
        seen.add(identity)
        failures+=len(case.findall("./failure")); errors+=len(case.findall("./error")); skipped+=len(case.findall("./skipped"))
    if failures or errors or skipped: p.error("JUnit must have zero failures, errors and skips")
    for key,actual in (("tests",len(cases)),("failures",failures),("errors",errors),("skipped",skipped)):
        declared=root.get(key)
        if declared is None or not declared.isdigit() or int(declared)!=actual: p.error(f"JUnit counter mismatch: {key}")
    output=Path(a.output_root).resolve()/a.gate_id
    output.mkdir(parents=True,exist_ok=False)
    trace_id="trace-"+uuid.uuid4().hex
    evidence_id="evidence-"+uuid.uuid4().hex
    for node in root.findall("./properties/property"): root.find("./properties").remove(node)
    properties=root.find("./properties")
    if properties is None:
        properties=ET.Element("properties")
        root.insert(0,properties)
    for key,value in (("trace_id",trace_id),("gate_id",a.gate_id),("evidence_id",evidence_id),("head_sha",a.head_sha),("image_digest",a.image_digest)):
        ET.SubElement(properties,"property",{"name":key,"value":value})
    junit=output/"junit.xml"
    ET.ElementTree(root).write(junit,encoding="utf-8",xml_declaration=True)
    junit_bytes=junit.read_bytes()
    decision={"gate_id":a.gate_id,"status":"STRUCTURAL_PASS","verdict":"UNVERIFIED","production_approval":"NOT_GRANTED"}
    decision_bytes=(json.dumps(decision,indent=2,sort_keys=True)+"\\n").encode("utf-8")
    (output/"gate-decision.json").write_bytes(decision_bytes)
    record={
      "schema_version":"evidence-record.v1","evidence_id":evidence_id,"trace_id":trace_id,"gate_id":a.gate_id,
      "repository":a.repository,"head_sha":a.head_sha,"image_digest":a.image_digest,
      "suite":{"name":root.get("name","m1_fault_injection_suite"),"version":"1.0.0","expected_tests":expected,"executed_tests":len(cases),"failures":0,"errors":0,"skipped":0},
      "artifacts":[{"path":"junit.xml","sha256":hashlib.sha256(junit_bytes).hexdigest(),"size_bytes":len(junit_bytes)},{"path":"gate-decision.json","sha256":hashlib.sha256(decision_bytes).hexdigest(),"size_bytes":len(decision_bytes)}],
      "canonicalization":{"algorithm":"RFC8785-JCS","canonical_sha256":"0"*64,"manifest_sha256":"0"*64},
      "attestation":{"plane":"plane-3","status":"NOT_ATTESTED","attestor_id":None},
      "evidence_lock":{"status":"NOT_LOCKED","locked_at_utc":None},
      "verdict":"UNVERIFIED","created_at_utc":datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
    }
    write_integrity_fields(output,record)
    manifest=[{"path":"junit.xml","sha256":record["artifacts"][0]["sha256"],"size_bytes":len(junit_bytes)}]
    (output/"SHA256SUMS.json").write_bytes(canonical_json_bytes(manifest)+b"\n")
    (output/"evidence_record.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    (output/"gate-decision.json").write_text(json.dumps({"gate_id":a.gate_id,"status":"STRUCTURAL_PASS","verdict":"UNVERIFIED","production_approval":"NOT_GRANTED"},indent=2)+"\n")
    print(json.dumps({"gate_id":a.gate_id,"evidence_id":evidence_id,"trace_id":trace_id,"bundle":str(output),"verdict":"UNVERIFIED"}))
    return 0
if __name__=="__main__": raise SystemExit(main())
