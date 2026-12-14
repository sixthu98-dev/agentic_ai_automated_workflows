import base64
import json
import os
import subprocess
import sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

ROOT=Path(__file__).resolve().parents[1]
HEAD='0123456789abcdef0123456789abcdef01234567'
IMAGE='sha256:'+'a'*64
def _run(args,env=None):
    return subprocess.run([sys.executable,*map(str,args)],cwd=ROOT,env=env,capture_output=True,text=True)

def test_plane3_attestor_signs_and_verifier_accepts_detached_signature(tmp_path):
    evidence=tmp_path/'evidence'; evidence.mkdir()
    provenance={'schema_version':'aras-image-provenance.v1','image_ref':'registry.example/aras@'+IMAGE,'container_id':'container-id','image_id':'sha256:'+'b'*64,'image_digest':IMAGE,'captured_at_utc':'2026-12-15T00:00:00Z'}
    provenance_path=tmp_path/'image-provenance.json'; provenance_path.write_text(json.dumps(provenance))
    for gate,n in [('EV-M1-01',5),('EV-M1-02',4),('EV-M1-03',4)]:
        junit=tmp_path/(gate+'.xml')
        cases=''.join(f'<testcase classname="suite" name="case{i}"/>' for i in range(n))
        junit.write_text(f'<testsuite name="m1" tests="{n}" failures="0" errors="0" skipped="0">{cases}</testsuite>')
        run=_run(['scripts/package_m1_gate_evidence.py','--gate-id',gate,'--junit',junit,'--image-provenance',provenance_path,'--output-root',evidence,'--head-sha',HEAD])
        assert run.returncode==0,run.stderr
    validate=_run(['scripts/validate_m1_evidence.py','--evidence-root',evidence,'--head-sha',HEAD,'--output',tmp_path/'validation.json'])
    assert validate.returncode==0,validate.stdout+validate.stderr
    validation=json.loads((tmp_path/'validation.json').read_text())
    assert validation['status']=='PASS' and validation['verdict']=='UNVERIFIED'
    private=Ed25519PrivateKey.generate()
    raw_private=private.private_bytes(serialization.Encoding.Raw,serialization.PrivateFormat.Raw,serialization.NoEncryption())
    raw_public=private.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
    env=os.environ.copy(); env['ARAS_PLANE3_ED25519_PRIVATE_KEY_B64']=base64.b64encode(raw_private).decode(); env['ARAS_PLANE3_ATTESTOR_ID']='test-plane3-identity'
    gate_bundle=evidence/'EV-M1-01'
    sign=_run(['scripts/create_m1_attestation.py','--bundle',gate_bundle,'--head-sha',HEAD],env)
    assert sign.returncode==0,sign.stdout+sign.stderr
    verify=_run(['scripts/verify_m1_attestation.py','--bundle',gate_bundle,'--public-key',base64.b64encode(raw_public).decode()])
    assert verify.returncode==0,verify.stdout+verify.stderr
    record=json.loads((gate_bundle/'evidence_record.json').read_text())
    assert record['verdict']=='UNVERIFIED'

def test_plane3_attestor_fails_without_external_key(tmp_path):
    env=os.environ.copy(); env.pop('ARAS_PLANE3_ED25519_PRIVATE_KEY_B64',None); env.pop('ARAS_PLANE3_ATTESTOR_ID',None)
    run=_run(['scripts/create_m1_attestation.py','--bundle',tmp_path,'--head-sha',HEAD],env)
    assert run.returncode==1
