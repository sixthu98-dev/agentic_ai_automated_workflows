#!/usr/bin/env python3
"""Package one completed gate JUnit report; this never executes or verifies a test suite."""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, uuid, xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verification.m1_integrity import canonical_json_bytes, write_integrity_fields

GATES={"EV-M1-01":5,"EV-M1-02":4,"EV-M1-03":4}
SHA=re.compile(r"^[0-9a-f]{40}$")
IMAGE=re.compile(r"^sha256:[0-9a-f]{64}$")

def main()->int:
    p=argparse.ArgumentParser()
    p.add_argument("--gate-id",required=True,choices=sorted(GATES))
    p.add_argument("--junit",required=True)
    p.add_argument("--image-provenance",required=True)
    p.add_argument("--output-root",default="artifacts/m1-fault-injection")
    p.add_argument("--head-sha",default="")
    p.add_argument("--repository",default="sixthu98-dev/agentic_ai_automated_workflows")
    a=p.parse_args()
    if not SHA.fullmatch(a.head_sha): p.error("valid 40-character head-sha is required")
    provenance=json.loads(Path(a.image_provenance).read_text(encoding="utf-8"))
    if provenance.get("schema_version")!="aras-image-provenance.v1" or not IMAGE.fullmatch(str(provenance.get("image_digest",""))):
        p.error("actual immutable image provenance is missing or malformed")
    if "@"+provenance["image_digest"] not in provenance.get("image_ref","") or not provenance.get("container_id") or not provenance.get("image_id"):
        p.error("image provenance does not bind a digest-pinned running container")
    raw=Path(a.junit).read_bytes()
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper(): p.error("DTD/entity XML prohibited")
    root=ET.fromstring(raw)
    if root.tag!="testsuite": p.error("input must be one testsuite root")
    cases=root.findall("./testcase"); expected=GATES[a.gate_id]
    if len(cases)!=expected: p.error(f"expected {expected} testcases, got {len(cases)}")
    seen=set(); failures=errors=skipped=0
    for case in cases:
        ident=(case.get("classname"),case.get("name"))
        if not all(ident) or ident in seen: p.error("missing or duplicate testcase identity")
        seen.add(ident)
        failures+=len(case.findall("./failure")); errors+=len(case.findall("./error")); skipped+=len(case.findall("./skipped"))
    actual={"tests":len(cases),"failures":failures,"errors":errors,"skipped":skipped}
    for key,value in actual.items():
        declared=root.get(key)
        if declared is None or not declared.isdigit() or int(declared)!=value: p.error("JUnit counter mismatch: "+key)
    if failures or errors or skipped: p.error("JUnit must have zero failures, errors and skips")
    output=Path(a.output_root).resolve()/a.gate_id
    output.mkdir(parents=True,exist_ok=False)
    trace_id="trace-"+uuid.uuid4().hex
    evidence_id="evidence-"+uuid.uuid4().hex
    props=root.find("./properties")
    if props is None:
        props=ET.Element("properties"); root.insert(0,props)
    else:
        for node in list(props): props.remove(node)
    for key,value in (("trace_id",trace_id),("gate_id",a.gate_id),("evidence_id",evidence_id),("head_sha",a.head_sha),("image_digest",provenance["image_digest"])):
        ET.SubElement(props,"property",{"name":key,"value":value})
    junit=output/"junit.xml"
    ET.ElementTree(root).write(junit,encoding="utf-8",xml_declaration=True)
    (output/"image-provenance.json").write_text(json.dumps(provenance,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    decision={"gate_id":a.gate_id,"status":"STRUCTURAL_PASS","verdict":"UNVERIFIED","production_approval":"NOT_GRANTED"}
    (output/"gate-decision.json").write_text(json.dumps(decision,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    artifacts=[]
    for name in ("junit.xml","gate-decision.json","image-provenance.json"):
        data=(output/name).read_bytes()
        artifacts.append({"path":name,"sha256":hashlib.sha256(data).hexdigest(),"size_bytes":len(data)})
    record={
      "schema_version":"evidence-record.v1","evidence_id":evidence_id,"trace_id":trace_id,"gate_id":a.gate_id,
      "repository":a.repository,"head_sha":a.head_sha,"image_digest":provenance["image_digest"],
      "suite":{"name":root.get("name","m1_fault_injection_suite"),"version":"1.0.0","expected_tests":expected,"executed_tests":len(cases),"failures":0,"errors":0,"skipped":0},
      "artifacts":artifacts,
      "canonicalization":{"algorithm":"RFC8785-JCS","canonical_sha256":"0"*64,"manifest_sha256":"0"*64},
      "attestation":{"plane":"plane-3","status":"NOT_ATTESTED","attestor_id":None},
      "evidence_lock":{"status":"NOT_LOCKED","locked_at_utc":None},
      "verdict":"UNVERIFIED","created_at_utc":datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
    }
    write_integrity_fields(output,record)
    manifest=sorted([{"path":x["path"],"sha256":x["sha256"],"size_bytes":x["size_bytes"]} for x in artifacts],key=lambda item:item["path"])
    (output/"SHA256SUMS.json").write_bytes(canonical_json_bytes(manifest)+b"\n")
    (output/"evidence_record.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"gate_id":a.gate_id,"evidence_id":evidence_id,"trace_id":trace_id,"bundle":str(output),"verdict":"UNVERIFIED"}))
    return 0
if __name__=="__main__": raise SystemExit(main())
