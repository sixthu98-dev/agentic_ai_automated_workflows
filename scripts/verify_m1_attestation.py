"""Independent Ed25519 attestation verifier for M1 evidence bundles.

The attestation signing identity/key is provisioned outside the producer job.
This module verifies detached signatures; it never creates or self-asserts trust.
"""
from __future__ import annotations
import argparse, base64, json, sys
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from verification.m1_integrity import canonical_json_bytes, verify_record_integrity

def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument("--bundle",required=True)
    p.add_argument("--public-key",required=True,help="Raw 32-byte Ed25519 public key, base64 encoded")
    p.add_argument("--attestation",default="attestation.json")
    a=p.parse_args()
    root=Path(a.bundle).resolve()
    try:
        record=json.loads((root/"evidence_record.json").read_text())
        integrity=verify_record_integrity(root,record)
        provenance=json.loads((root/"image-provenance.json").read_text(encoding="utf-8"))
        if provenance.get("schema_version")!="aras-image-provenance.v1" or provenance.get("image_digest")!=record.get("image_digest") or "@"+record.get("image_digest","") not in provenance.get("image_ref",""):
            raise ValueError("ACTUAL_IMAGE_PROVENANCE_MISMATCH")
        envelope=json.loads((root/a.attestation).read_text())
        required={"schema_version","plane","attestor_id","evidence_id","trace_id","gate_id","head_sha","image_digest","canonical_sha256","manifest_sha256","signature"}
        if not isinstance(envelope,dict) or set(envelope)!=required: raise ValueError("ATTESTATION_SCHEMA_INVALID")
        if envelope["schema_version"]!="aras-plane3-attestation.v1" or envelope["plane"]!="plane-3": raise ValueError("ATTESTATION_IDENTITY_INVALID")
        for key in ("evidence_id","trace_id","gate_id","head_sha","image_digest"):
            if envelope[key]!=record[key]: raise ValueError("ATTESTATION_BINDING_MISMATCH_"+key.upper())
        if envelope["canonical_sha256"]!=integrity["canonical_sha256"] or envelope["manifest_sha256"]!=integrity["manifest_sha256"]:
            raise ValueError("ATTESTATION_DIGEST_BINDING_MISMATCH")
        payload={k:v for k,v in envelope.items() if k!="signature"}
        public=Ed25519PublicKey.from_public_bytes(base64.b64decode(a.public_key,validate=True))
        public.verify(base64.b64decode(envelope["signature"],validate=True),canonical_json_bytes(payload))
        print(json.dumps({"status":"ATTESTED","plane":"plane-3","attestor_id":envelope["attestor_id"],"evidence_id":record["evidence_id"]},sort_keys=True))
        return 0
    except Exception as exc:
        print(json.dumps({"status":"REJECTED","reason_code":str(exc).split(":")[0]}))
        return 1
if __name__=="__main__":
    raise SystemExit(main())
