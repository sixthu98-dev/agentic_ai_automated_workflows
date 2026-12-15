import json, os, re
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT=Path(__file__).resolve().parents[1]
GATE=ROOT/"docs/architecture/github-governance/gate-1-identity-governance"
DOCS=[
 ROOT/"docs/architecture/github-governance/GOVERNANCE-RELEASE-GATES.md",
 GATE/"ADR-001-gate-1-architecture.md",GATE/"CANONICAL-MODULE-MAP.md",
 GATE/"COMPONENT-SPECIFICATION.md",GATE/"DECISION-CONTRACT.md",
 GATE/"Gate 1 Identity Governance Test Specification.md",
 GATE/"SPECIFICATION-CONSOLIDATION-ACCEPTANCE.md",GATE/"TEST-TRACEABILITY-MATRIX.md"]
def lint(path):
 errors=[]; source=path.read_text(encoding="utf-8"); lines=source.splitlines(); inside=False; fences=0; width=None
 for n,line in enumerate(lines,1):
  if line.lstrip().startswith("```"): inside=not inside; fences+=1; width=None; continue
  if not inside and r"\\n" in line: errors.append(f"{path.relative_to(ROOT)}:{n}: literal escaped newline")
  if not inside and line.startswith("|"):
   w=len(line.split("|"))-2
   if width is not None and w!=width: errors.append(f"{path.relative_to(ROOT)}:{n}: Markdown table width mismatch")
   width=w
  elif not inside: width=None
 if fences%2: errors.append(f"{path.relative_to(ROOT)}: unbalanced code fences")
 for i,chunk in enumerate(re.findall(r"```json\s*(.*?)\s*```",source,re.S|re.I),1):
  try: json.loads(chunk)
  except json.JSONDecodeError as e: errors.append(f"{path.name}: JSON example {i}: {e}")
 return errors
def main():
 errors=[]
 for p in DOCS:
  if not p.is_file(): errors.append(f"missing document {p}")
  else: errors.extend(lint(p))
 schema_path=ROOT/"schemas/gate1-evidence.schema.json"
 schema=json.loads(schema_path.read_text()); Draft202012Validator.check_schema(schema)
 matrix=(GATE/"TEST-TRACEABILITY-MATRIX.md").read_text()
 spec=(GATE/"Gate 1 Identity Governance Test Specification.md").read_text()
 canonical=(GATE/"CANONICAL-MODULE-MAP.md").read_text()
 contract=(GATE/"DECISION-CONTRACT.md").read_text()
 for col in ("policy_domain","reason_code","expected_outcome","evidence_reference"):
  if col not in matrix: errors.append(f"matrix missing {col}")
 section_start=matrix.find("## 8. Canonical row-level traceability")
 section_end=matrix.find("## 9.",section_start)
 trace_section=matrix[section_start:section_end if section_end!=-1 else None]
 trace_rows=[line for line in trace_section.splitlines() if line.startswith("| TC-G1-")]
 seen={}
 codes=set()
 for line in trace_rows:
  cells=[cell.strip() for cell in line.strip("|").split("|")]
  if len(cells)!=6:
   errors.append(f"traceability row must have six columns: {line}")
   continue
  test_id,owner,domain,reason,outcome,evidence=cells
  seen[test_id]=seen.get(test_id,0)+1
  if not all((owner,domain,reason,outcome,evidence)):
   errors.append(f"incomplete traceability mapping: {test_id}")
  if domain not in ("GITHUB_ENTERPRISE","IPL_INTERNAL","CROSS_CUTTING"):
   errors.append(f"invalid policy domain for {test_id}: {domain}")
  if not re.fullmatch(r"G1_[A-Z0-9_]+",reason):
   errors.append(f"invalid stable reason code for {test_id}: {reason}")
  else:
   codes.add(reason)
 for n in range(1,63):
  tid=f"TC-G1-{n:02d}"
  if seen.get(tid,0)!=1: errors.append(f"expected exactly one canonical traceability row for {tid}, found {seen.get(tid,0)}")
  if tid not in spec: errors.append(f"test ID missing from test specification: {tid}")
 for code in codes:
  if code not in canonical: errors.append(f"reason code not registered in canonical map: {code}")
  if code not in contract: errors.append(f"reason code not in decision contract: {code}")
 for item in ("G1-M01","G1-M02","G1-M03","G1-M04","G1-C01"):
  if item not in canonical or item not in contract or item not in matrix: errors.append(f"module/control mismatch {item}")
 provider_suite=ROOT/"tests/test_perplexity_provider_adapter.py"
 provider_doc=ROOT/"docs/perplexity-orchestrator-provider.md"
 if not provider_suite.is_file(): errors.append("missing Perplexity provider traceability test suite")
 else:
  provider_source=provider_suite.read_text()
  for n in range(1,10):
   test_id=f"PXP-TC-{n:02d}"
   req_id=f"PXP-REQ-{n:02d}"
   if test_id not in matrix or req_id not in matrix:
    errors.append(f"missing Perplexity traceability identifier: {test_id}/{req_id}")
   if req_id not in provider_doc:
    errors.append(f"Perplexity requirement missing from provider documentation: {req_id}")
  for test_name in (
   "test_provider_uses_openai_compatible_chat_completions_contract",
   "test_provider_requires_api_key_without_injected_client",
   "test_provider_rejects_invalid_request_values",
   "test_provider_rejects_malformed_response",
   "test_ipl_denies_unlisted_provider_model_before_execution",
   "test_router_denies_unknown_provider_even_when_policy_lists_route",
   "test_router_authorizes_then_dispatches_to_selected_provider",
   "test_router_validates_token_limit_after_governance",
   "test_provider_default_endpoint_is_perplexity_orchestrator",
  ):
   if f"def {test_name}" not in provider_source:
    errors.append(f"Perplexity traceability test missing: {test_name}")
 report={"status":"PASS" if not errors else "FAIL","source_sha":os.getenv("EXPECTED_SOURCE_SHA","LOCAL_UNBOUND"),"pr_head_sha":os.getenv("PR_HEAD_SHA","LOCAL_UNBOUND"),"documents_checked":[str(p.relative_to(ROOT)) for p in DOCS],"schema":str(schema_path.relative_to(ROOT)),"errors":errors}
 out=ROOT/"artifacts/test-evidence/gate1/documentation-validation.json"; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
 print(json.dumps(report,indent=2)); return 1 if errors else 0
if __name__=="__main__": raise SystemExit(main())
