"""Create a fail-closed manifest binding CI reports, artifacts, logs, run and commit."""
from __future__ import annotations
import hashlib, json, os, re, sys, subprocess, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET, zipfile
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any

API="https://api.github.com"
EXPECTED_JOBS={"governed-verification-pipeline","postgresql-force-rls-integration","aras-native-runtime-conformance","full-regression"}
PREFIXES=("governed-ci-evidence-","ev-m1-02-sqlite-reference-junit-","postgresql-force-rls-evidence-","aras-native-runtime-conformance-","full-regression-evidence-","m1-contract-test-evidence-")

class ManifestError(RuntimeError): pass

class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected=super().redirect_request(req,fp,code,msg,headers,newurl)
        if redirected and urllib.parse.urlparse(req.full_url).netloc != urllib.parse.urlparse(newurl).netloc:
            redirected.remove_header("Authorization")
            redirected.remove_header("authorization")
        return redirected

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def parse_junit(data: bytes, archive_path: str) -> dict[str, Any]:
    root=ET.fromstring(data)
    suites=[root] if root.tag=="testsuite" else list(root.iter("testsuite"))
    if not suites: raise ManifestError(f"JUnit has no testsuite: {archive_path}")
    counts={k:0 for k in ("tests","failures","errors","skipped")}
    for suite in suites:
        for key in counts:
            try: counts[key]+=int(suite.attrib.get(key,"0"))
            except (TypeError,ValueError) as exc: raise ManifestError(f"Invalid JUnit {key}: {archive_path}") from exc
    skipped_cases=[]
    for suite in suites:
        for case in suite.findall(".//testcase"):
            skipped=case.find("skipped")
            if skipped is not None:
                reason=skipped.attrib.get("message") or (skipped.text or "").strip() or "unspecified"
                skipped_cases.append({"classname":case.attrib.get("classname"),
                    "name":case.attrib.get("name"),"reason":reason})
    return {"path":archive_path,"sha256":digest(data),**counts,"skipped_cases":skipped_cases}

SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")

def require_sha(value: Any, label: str) -> str:
    if not isinstance(value, str) or SHA_PATTERN.fullmatch(value) is None:
        raise ManifestError(f"Invalid or missing {label}")
    return value

def resolve_commit_identity(event_name: str, runner_sha: str, run_head_sha: str, event_payload: dict[str, Any]) -> dict[str, str | None]:
    """Resolve source, PR merge-ref, base, and actual merge commit identities."""
    runner_sha = require_sha(runner_sha, "runner SHA")
    run_head_sha = require_sha(run_head_sha, "workflow run head SHA")
    if not isinstance(event_payload, dict):
        raise ManifestError("GitHub event payload must be a JSON object")
    if event_name == "pull_request":
        pull_request = event_payload.get("pull_request")
        if not isinstance(pull_request, dict):
            raise ManifestError("pull_request event payload is missing pull_request object")
        head_ref = pull_request.get("head")
        base_ref = pull_request.get("base")
        if not isinstance(head_ref, dict) or not isinstance(base_ref, dict):
            raise ManifestError("pull_request event payload has invalid head/base structures")
        head = require_sha(head_ref.get("sha"), "PR source head SHA")
        base = require_sha(base_ref.get("sha"), "PR base SHA")
        if head != run_head_sha:
            raise ManifestError("PR source head SHA does not match workflow run head_sha")
        actual_merge = None
        if pull_request.get("merged") is True:
            actual_merge = require_sha(pull_request.get("merge_commit_sha"), "actual merge commit SHA")
        return {
            "head_commit_sha": head,
            "pr_merge_ref_sha": runner_sha,
            "base_commit_sha": base,
            "actual_merge_commit_sha": actual_merge,
        }
    if run_head_sha != runner_sha:
        raise ManifestError("Runner SHA does not match workflow run head_sha")
    return {
        "head_commit_sha": run_head_sha,
        "pr_merge_ref_sha": None,
        "base_commit_sha": None,
        "actual_merge_commit_sha": None,
    }

def load_event_payload(path: str | None) -> dict[str, Any]:
    if not path:
        raise ManifestError("GITHUB_EVENT_PATH is required for pull_request identity validation")
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(f"Cannot read GitHub event payload: {exc}") from exc
    if not isinstance(value, dict):
        raise ManifestError("GitHub event payload must be a JSON object")
    return value

def validate_checkout_sha(runner_sha: str, checkout_sha: str) -> None:
    runner_sha = require_sha(runner_sha, "GITHUB_SHA")
    checkout_sha = require_sha(checkout_sha, "checked-out commit SHA")
    if checkout_sha != runner_sha:
        raise ManifestError("GITHUB_SHA does not match checked-out commit SHA")

def resolve_event_identity(
    event_name: str,
    event_path: str | None,
    runner_sha: str,
    run_head_sha: str,
    checkout_sha: str,
) -> dict[str, str | None]:
    event_payload = load_event_payload(event_path) if event_name == "pull_request" else {}
    identity = resolve_commit_identity(event_name, runner_sha, run_head_sha, event_payload)
    validate_checkout_sha(runner_sha, checkout_sha)
    return identity

def validate_artifact_workflow_binding(
    artifact: dict[str, Any], expected_run_id: int | str, expected_head_sha: str
) -> None:
    workflow_run = artifact.get("workflow_run") if isinstance(artifact, dict) else None
    if not isinstance(workflow_run, dict):
        raise ManifestError("Artifact is missing workflow_run identity")
    if str(workflow_run.get("id")) != str(expected_run_id):
        raise ManifestError("Artifact workflow_run.id does not match current run")
    if workflow_run.get("head_sha") != expected_head_sha:
        raise ManifestError("Artifact workflow_run.head_sha does not match source head SHA")

def request_bytes(url: str, token: str) -> bytes:
    req=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","Authorization":f"Bearer {token}","X-GitHub-Api-Version":"2022-11-28","User-Agent":"governed-ci-evidence-manifest"})
    try:
        with urllib.request.build_opener(SafeRedirectHandler()).open(req,timeout=90) as response: return response.read()
    except (urllib.error.URLError,TimeoutError) as exc: raise ManifestError(f"GitHub request failed: {url}: {exc}") from exc

def api_json(url: str, token: str) -> dict[str,Any]:
    try: value=json.loads(request_bytes(url,token))
    except json.JSONDecodeError as exc: raise ManifestError(f"Invalid GitHub API JSON: {url}") from exc
    if not isinstance(value,dict): raise ManifestError(f"Unexpected GitHub API response: {url}")
    return value

def inspect_zip(data: bytes, name: str):
    junit=[]; report=None; traceability=None
    try:
        with zipfile.ZipFile(BytesIO(data)) as archive:
            for path in sorted(archive.namelist()):
                if path.endswith("/") or path.startswith("__MACOSX/"): continue
                raw=archive.read(path); base=Path(path).name
                if base.lower().endswith(".xml"): junit.append(parse_junit(raw,path))
                elif base=="verification-report.json":
                    report=json.loads(raw.decode("utf-8")); report["_sha256"]=digest(raw)
                elif base=="traceability-validation.json": traceability=json.loads(raw.decode("utf-8"))
    except (zipfile.BadZipFile,OSError,UnicodeDecodeError,json.JSONDecodeError) as exc:
        raise ManifestError(f"Cannot inspect artifact {name}: {exc}") from exc
    return junit,report,traceability

def build_manifest():
    token=os.environ.get("GITHUB_TOKEN"); repo=os.environ.get("GITHUB_REPOSITORY")
    run_id=os.environ.get("GITHUB_RUN_ID"); attempt=os.environ.get("GITHUB_RUN_ATTEMPT"); sha=os.environ.get("GITHUB_SHA")
    if not all((token,repo,run_id,attempt,sha)): raise ManifestError("Missing required GitHub runner identity environment")
    rid=int(run_id); att=int(attempt); root=f"{API}/repos/{repo}"
    run=api_json(f"{root}/actions/runs/{rid}",token)
    if str(run.get("id"))!=run_id: raise ManifestError("Run ID does not match runner context")
    if int(run.get("run_attempt",att))!=att: raise ManifestError("Run attempt mismatch")
    event_name=os.environ.get("GITHUB_EVENT_NAME") or run.get("event") or ""
    event_path=os.environ.get("GITHUB_EVENT_PATH")
    try:
        checkout_sha=subprocess.check_output(["git","rev-parse","HEAD"],text=True,stderr=subprocess.STDOUT).strip()
    except (OSError,subprocess.CalledProcessError) as exc:
        raise ManifestError(f"Cannot resolve checked-out commit SHA: {exc}") from exc
    identity=resolve_event_identity(event_name,event_path,sha,run.get("head_sha"),checkout_sha)
    head_sha=identity["head_commit_sha"]
    jobs_data=api_json(f"{root}/actions/runs/{rid}/jobs?per_page=100",token)
    jobs=[]; seen=set()
    for job in jobs_data.get("jobs",[]):
        name=job.get("name")
        if name not in EXPECTED_JOBS: continue
        seen.add(name)
        jobs.append({"job_id":job.get("id"),"name":name,"status":job.get("status"),"conclusion":job.get("conclusion"),
          "started_at":job.get("started_at"),"completed_at":job.get("completed_at"),
          "log_url":job.get("html_url") or f"https://github.com/{repo}/actions/runs/{rid}/job/{job.get('id')}",
          "steps":[{"name":s.get("name"),"number":s.get("number"),"status":s.get("status"),"conclusion":s.get("conclusion")} for s in job.get("steps",[])]})
    errors=[]; missing_jobs=sorted(EXPECTED_JOBS-seen)
    if missing_jobs: errors.append("Missing required jobs: "+", ".join(missing_jobs))
    artifacts_data=api_json(f"{root}/actions/runs/{rid}/artifacts?per_page=100",token)
    required={f"{p}{rid}-{att}" for p in PREFIXES}; seen_artifacts=set()
    artifacts=[]; report_binding=None; traceability_status=None
    for item in artifacts_data.get("artifacts",[]):
        name=item.get("name","")
        if name not in required: continue
        seen_artifacts.add(name)
        try:
            validate_artifact_workflow_binding(item,rid,head_sha)
        except ManifestError as exc:
            errors.append(f"{exc}: {name}"); continue
        if item.get("expired"): errors.append(f"Artifact expired: {name}"); continue
        url=item.get("archive_download_url")
        if not url: errors.append(f"Artifact download URL missing: {name}"); continue
        archive=request_bytes(url,token); actual="sha256:"+digest(archive); declared=item.get("digest")
        if not declared or actual!=declared: errors.append(f"Artifact digest mismatch: {name}"); continue
        junit,report,trace=inspect_zip(archive,name)
        artifacts.append({"artifact_id":item.get("id"),"name":name,"digest":declared,"downloaded_digest":actual,
          "digest_verified":True,"size_in_bytes_api":item.get("size_in_bytes"),"downloaded_size_bytes":len(archive),
          "created_at":item.get("created_at"),"expires_at":item.get("expires_at"),"junit_files":junit})
        if report is not None:
            report_binding={"path":"verification-report.json","sha256":report.pop("_sha256"),"status":report.get("status"),
              "artifact_id":item.get("id"),"artifact_name":name,"artifact_digest":declared,
              "gate_results_sha256":report.get("gate_results_sha256"),"junit_summary":report.get("junit",{})}
        if trace is not None: traceability_status=trace.get("status")
    missing=sorted(required-seen_artifacts)
    if missing: errors.append("Missing required artifacts: "+", ".join(missing))
    if report_binding is None: errors.append("verification-report.json missing from governed CI artifact")
    elif report_binding.get("status")!="PASS": errors.append("verification-report status is not PASS")
    if traceability_status!="PASS": errors.append("traceability validation is not PASS")
    for job in jobs:
        if job["status"]!="completed" or job["conclusion"]!="success": errors.append(f"Job did not succeed: {job['name']} ({job['conclusion']})")
    job_logs=[]
    for job in jobs:
        job_id=job.get("job_id")
        if not job_id:
            errors.append(f"Missing job ID for log binding: {job['name']}")
            job_logs.append({"name":job["name"],"status":"UNAVAILABLE"})
            continue
        log_url=f"{root}/actions/jobs/{job_id}/logs"
        try:
            log_archive=request_bytes(log_url,token)
            log_record={"job_id":job_id,"name":job["name"],"api_url":log_url,
                "archive_sha256":digest(log_archive),"archive_size_bytes":len(log_archive),
                "digest_algorithm":"SHA-256","status":"VERIFIED"}
            job["logs_sha256"]=log_record["archive_sha256"]
            job["logs_size_bytes"]=len(log_archive)
        except ManifestError as exc:
            errors.append(f"Unable to verify workflow job log for {job['name']}: {exc}")
            log_record={"job_id":job_id,"name":job["name"],"api_url":log_url,
                "status":"UNAVAILABLE","error":str(exc)}
        job_logs.append(log_record)
    job_logs.sort(key=lambda item:item.get("name",""))
    log_hash_input=json.dumps(job_logs,sort_keys=True,separators=(",",":")).encode("utf-8")
    log_binding={"run_url":run.get("html_url"),"jobs":job_logs,
        "aggregate_sha256":digest(log_hash_input),"digest_algorithm":"SHA-256"}
    upstream_jobs_pass=all(job.get("status")=="completed" and job.get("conclusion")=="success" for job in jobs)
    status="PASS" if not errors and upstream_jobs_pass else "FAIL"
    return {"schema_version":"1.1","manifest_type":"governed-ci-verification-evidence","status":status,
      "generated_at_utc":datetime.now(timezone.utc).isoformat(),
      "source":{"repository":repo,"workflow":run.get("name"),"workflow_path":run.get("path"),
        "workflow_ref":os.environ.get("GITHUB_WORKFLOW_REF"),"workflow_sha":os.environ.get("GITHUB_WORKFLOW_SHA"),
        "event":event_name,"ref":run.get("head_branch"),"commit_sha":head_sha,
        "head_commit_sha":head_sha,"pr_merge_ref_sha":identity["pr_merge_ref_sha"],
        "base_commit_sha":identity["base_commit_sha"],
        "actual_merge_commit_sha":identity["actual_merge_commit_sha"]},
      "run":{"run_id":rid,"run_number":run.get("run_number"),"run_attempt":att,"status":run.get("status"),
        "conclusion":run.get("conclusion"),"url":run.get("html_url"),"created_at":run.get("created_at"),"updated_at":run.get("updated_at")},
      "jobs":sorted(jobs,key=lambda x:x["name"]),"workflow_logs":log_binding,"verification_report":report_binding,
      "traceability_validation_status":traceability_status,"artifacts":sorted(artifacts,key=lambda x:x["name"]),
      "errors":errors,"chain":{"verification_report_sha256":report_binding.get("sha256") if report_binding else None,
        "verification_report_artifact_digest":report_binding.get("artifact_digest") if report_binding else None,
        "workflow_run_id":rid,"commit_sha":head_sha,"head_commit_sha":head_sha,
        "pr_merge_ref_sha":identity["pr_merge_ref_sha"],"base_commit_sha":identity["base_commit_sha"],
        "actual_merge_commit_sha":identity["actual_merge_commit_sha"],
        "workflow_logs_aggregate_sha256":log_binding["aggregate_sha256"]},
      "limitations":["The manifest artifact's own ZIP digest is recorded by GitHub after upload and cannot be self-embedded.",
        "Job log archive digest covers the downloaded run log ZIP; individual log text is not reinterpreted as test evidence.",
        "Skipped tests remain skipped and are never counted as passed."]}

def main():
    out=Path(os.environ.get("VERIFICATION_MANIFEST_PATH","artifacts/verification-manifest/verification-manifest.json"))
    out.parent.mkdir(parents=True,exist_ok=True)
    try: manifest=build_manifest()
    except (ManifestError,ValueError,KeyError,TypeError) as exc:
        manifest={"schema_version":"1.0","manifest_type":"governed-ci-verification-evidence","status":"FAIL",
          "errors":[str(exc)],"source":{"repository":os.environ.get("GITHUB_REPOSITORY"),"commit_sha":os.environ.get("GITHUB_SHA")},
          "run":{"run_id":os.environ.get("GITHUB_RUN_ID"),"run_attempt":os.environ.get("GITHUB_RUN_ATTEMPT")}}
    tmp=out.with_suffix(out.suffix+".tmp"); tmp.write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8"); tmp.replace(out)
    print(json.dumps(manifest,indent=2,sort_keys=True))
    return 0 if manifest.get("status")=="PASS" else 1

if __name__=="__main__": raise SystemExit(main())
