import hashlib, json, os, subprocess, sys
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/"artifacts/test-evidence/gate1"
SUITES=[
 ("gate1-identity-validation","G1-M01","tests/gate1/test_identity_validation.py",["TC-G1-01","TC-G1-02","TC-G1-03","TC-G1-10","TC-G1-11","TC-G1-12"]),
 ("gate1-pat-access-restriction","G1-M02","tests/gate1/test_pat_access_restriction.py",["TC-G1-04","TC-G1-05"]+[f"TC-G1-{n}" for n in range(31,43)]),
 ("gate1-pat-lifecycle-governance","G1-M03","tests/gate1/test_pat_lifecycle_governance.py",[f"TC-G1-{n:02d}" for n in [8,9,16,17,18,51,52,53,54,55,56,57,58]]),
 ("gate1-approval-governance","G1-M04","tests/gate1/test_approval_governance.py",[f"TC-G1-{n}" for n in list(range(19,26))+list(range(43,51))]),
 ("gate1-credential-resource-scope","G1-C01","tests/gate1/test_credential_resource_scope.py",["TC-G1-06","TC-G1-07","TC-G1-13","TC-G1-14","TC-G1-15"]),
 ("gate1-execution-boundary","Cross-module","tests/gate1/test_governance_execution_boundary.py",[f"TC-G1-{n}" for n in range(26,31)]),
 ("gate1-evidence-contracts","CROSS_CUTTING","tests/gate1/test_evidence_contract_schemas.py",[f"TC-G1-{n}" for n in range(59,63)])]
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def counts(p):
 root=ET.parse(p).getroot(); suites=[root] if root.tag=="testsuite" else list(root.iter("testsuite"))
 return {k:sum(int(s.attrib.get(k,"0")) for s in suites) for k in ("tests","failures","errors","skipped")}
def main():
 OUT.mkdir(parents=True,exist_ok=True)
 source=os.getenv("EXPECTED_SOURCE_SHA","")
 if not source: raise SystemExit("EXPECTED_SOURCE_SHA required; refusing unbound evidence")
 run_id=os.getenv("GITHUB_RUN_ID","local"); attempt=os.getenv("GITHUB_RUN_ATTEMPT","local")
 common={"source_sha":source,"pr_head_sha":os.getenv("PR_HEAD_SHA",source),"repository":os.getenv("GITHUB_REPOSITORY","local"),"repository_id":os.getenv("GITHUB_REPOSITORY_ID","unknown"),"run_id":run_id,"run_attempt":attempt,"workflow":os.getenv("GITHUB_WORKFLOW","local"),"policy_version":"1.1.0"}
 results=[]
 for name,module,path,covered_test_ids in SUITES:
  folder=OUT/name; folder.mkdir(parents=True,exist_ok=True); junit=folder/"junit.xml"
  command=[sys.executable,"-m","pytest","-q",path,f"--junitxml={junit}"]
  proc=subprocess.run(command,cwd=ROOT,text=True,capture_output=True)
  c=counts(junit) if junit.is_file() else {"tests":0,"failures":0,"errors":1,"skipped":0}
  ok=proc.returncode==0 and c["tests"]>0 and not c["failures"] and not c["errors"]
  item={"suite":name,"module_or_control_id":module,"test_path":path,"return_code":proc.returncode,"covered_test_ids":covered_test_ids,**c,"status":"PASS" if ok else "FAIL","junit_path":str(junit.relative_to(OUT)),"junit_sha256":digest(junit) if junit.exists() else None}
  (folder/"verification-report.json").write_text(json.dumps({**common,**item},indent=2,sort_keys=True)+"\n")
  results.append(item); print(proc.stdout); print(proc.stderr,file=sys.stderr) if proc.stderr else None
 docs=OUT/"documentation-validation.json"
 docs_state=json.loads(docs.read_text()).get("status") if docs.is_file() else "MISSING"
 expected_ids=[f"TC-G1-{n:02d}" for n in range(1,63)]
 covered_ids=[test_id for result in results for test_id in result["covered_test_ids"]]
 covered_set=set(covered_ids)
 duplicates=sorted({item for item in covered_ids if covered_ids.count(item)>1})
 missing=sorted(set(expected_ids)-covered_set)
 unknown=sorted(covered_set-set(expected_ids))
 coverage={"status":"PASS" if not missing and not unknown and not duplicates else "FAIL",
           "expected_count":len(expected_ids),"covered_count":len(covered_set),
           "missing_test_ids":missing,"unknown_test_ids":unknown,"duplicate_test_ids":duplicates}
 ok=docs_state=="PASS" and coverage["status"]=="PASS" and all(x["status"]=="PASS" for x in results)
 summary={**common,"status":"PASS" if ok else "FAIL","documentation_status":docs_state,
          "test_id_coverage":coverage,"suites":results,
          "totals":{k:sum(x[k] for x in results) for k in ("tests","failures","errors","skipped")}}
 sp=OUT/"gate1-summary.json"; sp.write_text(json.dumps(summary,indent=2,sort_keys=True)+"\n")
 hashes={str(p.relative_to(OUT)):digest(p) for p in sorted(OUT.rglob("*")) if p.is_file() and p.name!="verification-report.json"}
 report={**common,"status":"PASS" if ok else "FAIL","gate1_summary_sha256":digest(sp),"artifact_sha256":hashes,"reason_code_registry":"CANONICAL-MODULE-MAP.md@1.1.0","policy_domains":["GITHUB_ENTERPRISE","IPL_INTERNAL","CROSS_CUTTING"],"evidence_classification":"SPECIFICATION_REFERENCE_CONTRACT_TESTS_NOT_PRODUCTION_RUNTIME_ACCEPTANCE"}
 (OUT/"verification-report.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
 print(json.dumps({"summary":summary,"verification_report":report},indent=2))
 return 0 if ok else 1
if __name__=="__main__": raise SystemExit(main())
