#!/usr/bin/env python3
"""Create detached Plane 3 Ed25519 attestation; requires an independently held key."""
from __future__ import annotations
import argparse,base64,json,os,sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from verification.m1_integrity import canonical_json_bytes,verify_record_integrity
from verification.m1_junit_contract import validate_m1_bundle

def main()->int:
    p=argparse.ArgumentParser()
    p.add_argument("--bundle",required=True)
    p.add_argument("--head-sha",default=os.environ.get("GITHUB_SHA",""))
    p.add_argument("--attestor-id",default=os.environ.get("ARAS_PLANE3_ATTESTOR_ID",""))
    p.add_argument("--private-key-env",default="ARAS_PLANE3_ED25519_PRIVATE_KEY_B64")
    a=p.parse_args()
    try:
        encoded=os.environ.get(a.private_key_env,"")
        if not encoded or not a.attestor_id: raise ValueError("TRUSTED_PLANE3_IDENTITY_OR_KEY_MISSING")
        root=Path(a.bundle).resolve()
        record=json.loads((root/"evidence_record.json").read_text(encoding="utf-8"))
        structural=validate_m1_bundle(root.parent,expected_head_sha=a.head_sha)
        if structural.get("status")!="PASS": raise ValueError("INDEPENDENT_REVALIDATION_FAILED")
        integrity=verify_record_integrity(root,record)\n        provenance=json.loads((root/"image-provenance.json").read_text(encoding="utf-8"))\n        if provenance.get("schema_version")!="aras-image-provenance.v1" or provenance.get("image_digest")!=record.get("image_digest") or "@"+record.get("image_digest","") not in provenance.get("image_ref",""):\n            raise ValueError("ACTUAL_IMAGE_PROVENANCE_MISMATCH")
        private=Ed25519PrivateKey.from_private_bytes(base64.b64decode(encoded,validate=True))
        envelope={
          "schema_version":"aras-plane3-attestation.v1","plane":"plane-3","attestor_id":a.attestor_id,
          "evidence_id":record["evidence_id"],"trace_id":record["trace_id"],"gate_id":record["gate_id"],
          "head_sha":record["head_sha"],"image_digest":record["image_digest"],
          "canonical_sha256":integrity["canonical_sha256"],"manifest_sha256":integrity["manifest_sha256"]
        }
        envelope["signature"]=base64.b64encode(private.sign(canonical_json_bytes(envelope))).decode("ascii")
        target=root/"attestation.json"
        if target.exists(): raise ValueError("ATTESTATION_ALREADY_EXISTS")
        target.write_text(json.dumps(envelope,indent=2,sort_keys=True)+"\n",encoding="utf-8")
        print(json.dumps({"status":"ATTESTED","attestor_id":a.attestor_id,"evidence_id":record["evidence_id"],"record_verdict":record["verdict"]}))
        return 0
    except Exception as exc:
        print(json.dumps({"status":"REJECTED","reason_code":str(exc).split(":")[0]}))
        return 1
if __name__=="__main__": raise SystemExit(main())
