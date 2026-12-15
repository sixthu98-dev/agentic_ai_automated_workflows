import hashlib,json
from verification.m1_junit_contract import validate_m1_bundle
HEAD="0123456789abcdef0123456789abcdef01234567"; IMAGE="sha256:"+"a"*64
GATES={"EV-M1-01":5,"EV-M1-02":4,"EV-M1-03":4}
def build(root,mutation=None):
 for gate,n in GATES.items():
  d=root/gate; d.mkdir(); eid="evidence-"+gate.lower(); tid="trace-"+gate.lower()
  props=[("trace_id",tid),("gate_id",gate),("evidence_id",eid),("head_sha",HEAD),("image_digest",IMAGE)]
  if mutation: props=mutation(gate,props)
  p="".join(f'<property name="{k}" value="{v}"/>' for k,v in props)
  cases="".join(f'<testcase classname="suite.{gate}" name="case{i}"/>' for i in range(n))
  (d/"junit.xml").write_text(f'<testsuite tests="{n}" failures="0" errors="0" skipped="0"><properties>{p}</properties>{cases}</testsuite>')
  raw=(d/"junit.xml").read_bytes()
  record={"schema_version":"evidence-record.v1","evidence_id":eid,"trace_id":tid,"gate_id":gate,"repository":"sixthu98-dev/agentic_ai_automated_workflows","head_sha":HEAD,"image_digest":IMAGE,
  "suite":{"name":"m1","version":"1.0.0","expected_tests":n,"executed_tests":n,"failures":0,"errors":0,"skipped":0},
  "artifacts":[{"path":"junit.xml","sha256":hashlib.sha256(raw).hexdigest(),"size_bytes":len(raw)}],
  "canonicalization":{"algorithm":"RFC8785-JCS","canonical_sha256":"b"*64,"manifest_sha256":"c"*64},
  "attestation":{"plane":"plane-3","status":"NOT_ATTESTED","attestor_id":None},
  "evidence_lock":{"status":"NOT_LOCKED","locked_at_utc":None},"verdict":"UNVERIFIED","created_at_utc":"2026-12-15T00:00:00Z"}
  (d/"evidence_record.json").write_text(json.dumps(record))
def run(root): return validate_m1_bundle(root,expected_head_sha=HEAD)
def test_13_case_structure_pass_remains_unverified(tmp_path):
 build(tmp_path); r=run(tmp_path); assert r["status"]=="PASS" and r["validated_total_tests"]==13 and r["verdict"]=="UNVERIFIED"
def test_missing_property_blocks(tmp_path):
 build(tmp_path,lambda g,p:[x for x in p if x[0]!="image_digest"] if g=="EV-M1-01" else p); assert run(tmp_path)["status"]=="BLOCKED"
def test_mutable_image_tag_blocks(tmp_path):
 build(tmp_path,lambda g,p:[(k,"latest" if k=="image_digest" else v) for k,v in p]); assert run(tmp_path)["status"]=="BLOCKED"
def test_wrong_sha_blocks(tmp_path):
 build(tmp_path,lambda g,p:[(k,"f"*40 if k=="head_sha" else v) for k,v in p]); assert run(tmp_path)["status"]=="BLOCKED"
def test_shared_trace_blocks(tmp_path):
 build(tmp_path,lambda g,p:[(k,"shared-trace-identifier" if k=="trace_id" else v) for k,v in p]); assert run(tmp_path)["status"]=="BLOCKED"
def test_duplicate_testcase_blocks(tmp_path):
 build(tmp_path); f=tmp_path/"EV-M1-01"/"junit.xml"; f.write_text(f.read_text().replace('name="case1"','name="case0"')); assert run(tmp_path)["status"]=="BLOCKED"
def test_skip_blocks(tmp_path):
 build(tmp_path); f=tmp_path/"EV-M1-02"/"junit.xml"; f.write_text(f.read_text().replace('skipped="0"','skipped="1"').replace('name="case0"/>','name="case0"><skipped/></testcase>')); assert run(tmp_path)["status"]=="BLOCKED"
def test_record_binding_mismatch_blocks(tmp_path):
 build(tmp_path); f=tmp_path/"EV-M1-03"/"evidence_record.json"; r=json.loads(f.read_text()); r["evidence_id"]="wrong-evidence-id"; f.write_text(json.dumps(r)); assert run(tmp_path)["status"]=="BLOCKED"
def test_artifact_mutation_blocks(tmp_path):
 build(tmp_path); f=tmp_path/"EV-M1-01"/"junit.xml"; f.write_text("<testsuite/>"); assert run(tmp_path)["status"]=="BLOCKED"
def test_producer_cannot_assert_verified(tmp_path):
 build(tmp_path); f=tmp_path/"EV-M1-01"/"evidence_record.json"; r=json.loads(f.read_text()); r["verdict"]="VERIFIED"; f.write_text(json.dumps(r)); assert run(tmp_path)["status"]=="BLOCKED"
