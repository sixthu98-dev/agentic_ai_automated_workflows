"""Strict fail-closed M1 per-gate JUnit/EvidenceRecord structural validator.
PASS is structural only; this module never grants VERIFIED.
"""
from __future__ import annotations
import hashlib, json, re, xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

REQUIRED={"trace_id","gate_id","evidence_id","head_sha","image_digest"}
GATES={"EV-M1-01","EV-M1-02","EV-M1-03"}
SHA=re.compile(r"^[0-9a-f]{64}$")
HEAD=re.compile(r"^[0-9a-f]{40}$")
IMAGE=re.compile(r"^sha256:[0-9a-f]{64}$")
IDENT=re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$")
RECORD_FIELDS={"schema_version","evidence_id","trace_id","gate_id","repository","head_sha","image_digest","suite","artifacts","canonicalization","attestation","evidence_lock","verdict","created_at_utc"}

def _parse_junit(path:Path,expected:int):
    raw=path.read_bytes()
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper(): raise ValueError("XML_DTD_OR_ENTITY_PROHIBITED")
    root=ET.fromstring(raw)
    if root.tag=="testsuite": suite,prop_parent=root,root
    elif root.tag=="testsuites":
        suites=root.findall("./testsuite")
        if len(suites)!=1: raise ValueError("UNSUPPORTED_JUNIT_SUITE_LAYOUT")
        suite=suites[0]; rp=root.findall("./properties/property"); sp=suite.findall("./properties/property")
        if rp and sp: raise ValueError("AMBIGUOUS_PROPERTY_LOCATION")
        prop_parent=root if rp else suite
        for k in ("tests","failures","errors","skipped"):
            if root.get(k) is None or suite.get(k) is None or root.get(k)!=suite.get(k):
                raise ValueError("JUNIT_AGGREGATE_COUNTER_MISMATCH")
    else: raise ValueError("UNSUPPORTED_JUNIT_ROOT")
    props={}
    for node in prop_parent.findall("./properties/property"):
        k,v=node.get("name"),node.get("value")
        if not k or v is None or k in props: raise ValueError("DUPLICATE_OR_MALFORMED_PROPERTY")
        props[k]=v
    if set(props)!=REQUIRED: raise ValueError("MISSING_OR_UNKNOWN_JUNIT_PROPERTY")
    if not IDENT.fullmatch(props["trace_id"]) or not IDENT.fullmatch(props["evidence_id"]): raise ValueError("INVALID_TRACE_OR_EVIDENCE_ID")
    if props["gate_id"] not in GATES: raise ValueError("INVALID_GATE_ID")
    if not HEAD.fullmatch(props["head_sha"]): raise ValueError("INVALID_HEAD_SHA")
    if not IMAGE.fullmatch(props["image_digest"]): raise ValueError("INVALID_OR_MUTABLE_IMAGE_DIGEST")
    cases=suite.findall("./testcase")
    if not cases: raise ValueError("EMPTY_TEST_SUITE")
    seen=set(); failures=errors=skipped=0
    for case in cases:
        cls,name=case.get("classname"),case.get("name")
        if not cls or not name: raise ValueError("MALFORMED_TESTCASE_IDENTITY")
        if (cls,name) in seen: raise ValueError("DUPLICATE_TESTCASE")
        seen.add((cls,name))
        failures+=len(case.findall("./failure")); errors+=len(case.findall("./error")); skipped+=len(case.findall("./skipped"))
    counts={"tests":len(cases),"failures":failures,"errors":errors,"skipped":skipped}
    for k,v in counts.items():
        d=suite.get(k)
        if d is None or not d.isdigit() or int(d)!=v: raise ValueError("JUNIT_COUNTER_MISMATCH_"+k.upper())
    if counts["tests"]!=expected: raise ValueError("EXPECTED_TEST_COUNT_MISMATCH")
    if failures or errors or skipped: raise ValueError("NONZERO_FAILURE_ERROR_OR_SKIP_COUNT")
    return props,counts

def _validate_record(record:Any,binding:dict[str,str],counts:dict[str,int],folder:Path):
    if not isinstance(record,dict) or set(record)!=RECORD_FIELDS: raise ValueError("EVIDENCE_RECORD_SCHEMA_FIELDS_MISMATCH")
    if record["schema_version"]!="evidence-record.v1": raise ValueError("UNSUPPORTED_EVIDENCE_RECORD_VERSION")
    for k in REQUIRED:
        if record.get(k)!=binding[k]: raise ValueError("JUNIT_RECORD_BINDING_MISMATCH_"+k.upper())
    if record["repository"]!="sixthu98-dev/agentic_ai_automated_workflows": raise ValueError("REPOSITORY_BINDING_MISMATCH")
    suite=record["suite"]
    if not isinstance(suite,dict) or set(suite)!={"name","version","expected_tests","executed_tests","failures","errors","skipped"}: raise ValueError("INVALID_SUITE_RECORD")
    if suite["expected_tests"]!=counts["tests"] or suite["executed_tests"]!=counts["tests"]: raise ValueError("EVIDENCE_RECORD_TEST_COUNT_MISMATCH")
    for k in ("failures","errors","skipped"):
        if suite[k]!=0 or counts[k]!=0: raise ValueError("EVIDENCE_RECORD_NONZERO_"+k.upper())
    artifacts=record["artifacts"]
    if not isinstance(artifacts,list) or not artifacts: raise ValueError("MISSING_ARTIFACT_MANIFEST")
    seen=set(); junit_found=False
    for item in artifacts:
        if not isinstance(item,dict) or set(item)!={"path","sha256","size_bytes"}: raise ValueError("INVALID_ARTIFACT_ENTRY")
        rel=item["path"]
        if not isinstance(rel,str) or not rel or rel.startswith("/") or ".." in Path(rel).parts or "\\" in rel or rel in seen: raise ValueError("UNSAFE_OR_DUPLICATE_ARTIFACT_PATH")
        seen.add(rel); target=(folder/rel).resolve()
        if folder.resolve() not in target.parents or not target.is_file() or (folder/rel).is_symlink(): raise ValueError("MISSING_OR_UNSAFE_ARTIFACT")
        raw=target.read_bytes()
        if not SHA.fullmatch(str(item["sha256"])) or hashlib.sha256(raw).hexdigest()!=item["sha256"]: raise ValueError("ARTIFACT_DIGEST_MISMATCH")
        if item["size_bytes"]!=len(raw): raise ValueError("ARTIFACT_SIZE_MISMATCH")
        if rel=="junit.xml": junit_found=True
    if not junit_found: raise ValueError("JUNIT_NOT_IN_ARTIFACT_MANIFEST")
    c=record["canonicalization"]
    if not isinstance(c,dict) or set(c)!={"algorithm","canonical_sha256","manifest_sha256"} or c["algorithm"]!="RFC8785-JCS" or not SHA.fullmatch(str(c["canonical_sha256"])) or not SHA.fullmatch(str(c["manifest_sha256"])): raise ValueError("INVALID_CANONICALIZATION_RECORD")
    a=record["attestation"]
    if not isinstance(a,dict) or set(a)!={"plane","status","attestor_id"} or a["plane"]!="plane-3": raise ValueError("INVALID_ATTESTATION_RECORD")
    lock=record["evidence_lock"]
    if not isinstance(lock,dict) or set(lock)!={"status","locked_at_utc"}: raise ValueError("INVALID_EVIDENCE_LOCK_RECORD")
    if record["verdict"]!="UNVERIFIED": raise ValueError("PRODUCER_CANNOT_ASSERT_VERIFIED")

def validate_m1_bundle(root:str|Path,*,expected_head_sha:str,expectations_path:str|Path="config/m1-gate-expectations.json")->dict[str,Any]:
    base=Path(root).resolve(); results=[]; traces=set(); evidences=set()
    try:
        if not HEAD.fullmatch(expected_head_sha): raise ValueError("INVALID_EXPECTED_HEAD_SHA")
        config=json.loads(Path(expectations_path).read_text(encoding="utf-8"))
        if config.get("schema_version")!="m1-gate-expectations.v1": raise ValueError("INVALID_GATE_CONFIG_VERSION")
        gates=config["gates"]
        if set(gates)!=GATES: raise ValueError("INVALID_GATE_CONFIGURATION")
        for gate in sorted(GATES):
            folder=(base/gate).resolve()
            try:
                if base not in folder.parents: raise ValueError("PATH_ESCAPE")
                junit,record_path=folder/"junit.xml",folder/"evidence_record.json"
                if not junit.is_file() or not record_path.is_file(): raise ValueError("MISSING_GATE_ARTIFACT")
                binding,counts=_parse_junit(junit,int(gates[gate]["expected_tests"]))
                if binding["gate_id"]!=gate: raise ValueError("GATE_ID_DIRECTORY_MISMATCH")
                if binding["head_sha"]!=expected_head_sha: raise ValueError("HEAD_SHA_MISMATCH")
                if binding["trace_id"] in traces or binding["evidence_id"] in evidences: raise ValueError("SHARED_GATE_BINDING")
                _validate_record(json.loads(record_path.read_text(encoding="utf-8")),binding,counts,folder)
                traces.add(binding["trace_id"]); evidences.add(binding["evidence_id"])
                results.append({"gate_id":gate,"status":"PASS","reason_codes":[],"tests":counts["tests"]})
            except (OSError,ValueError,TypeError,KeyError,ET.ParseError,json.JSONDecodeError) as exc:
                results.append({"gate_id":gate,"status":"BLOCKED","reason_codes":[str(exc).split(":")[0]],"tests":0})
        total=int(config["total_expected_tests"]); actual=sum(x["tests"] for x in results if x["status"]=="PASS")
        status="PASS" if all(x["status"]=="PASS" for x in results) and actual==total else "BLOCKED"
        return {"schema_version":"m1-junit-validation.v1","status":status,"verdict":"UNVERIFIED","expected_total_tests":total,"validated_total_tests":actual,"gates":results}
    except (OSError,ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:
        return {"schema_version":"m1-junit-validation.v1","status":"BLOCKED","verdict":"UNVERIFIED","reason_codes":[str(exc)],"gates":[]}
