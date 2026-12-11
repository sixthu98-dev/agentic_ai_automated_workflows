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
 for n in range(1,63):
  tid=f"TC-G1-{n:02d}"
  if tid not in matrix or tid not in spec: errors.append(f"unmapped test ID {tid}")
 codes=set(re.findall(r"\| TC-G1-\d{2} \| [^|]+ \| [^|]+ \| (G1_[A-Z0-9_]+) \|",matrix))
 for code in codes:
  if code not in canonical: errors.append(f"reason code not registered in canonical map: {code}")
  if code not in contract: errors.append(f"reason code not in decision contract: {code}")
 for item in ("G1-M01","G1-M02","G1-M03","G1-M04","G1-C01"):
  if item not in canonical or item not in contract or item not in matrix: errors.append(f"module/control mismatch {item}")
 report={"status":"PASS" if not errors else "FAIL","source_sha":os.getenv("EXPECTED_SOURCE_SHA","LOCAL_UNBOUND"),"pr_head_sha":os.getenv("PR_HEAD_SHA","LOCAL_UNBOUND"),"documents_checked":[str(p.relative_to(ROOT)) for p in DOCS],"schema":str(schema_path.relative_to(ROOT)),"errors":errors}
 out=ROOT/"artifacts/test-evidence/gate1/documentation-validation.json"; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
 print(json.dumps(report,indent=2)); return 1 if errors else 0
if __name__=="__main__": raise SystemExit(main())
