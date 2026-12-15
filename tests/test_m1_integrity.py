import hashlib
import pytest
from verification.m1_integrity import canonical_json_bytes, artifact_manifest, record_integrity_payload, write_integrity_fields, verify_record_integrity

def _record(raw):
    return {
        'schema_version':'evidence-record.v1','evidence_id':'evidence-ev-m1-01-0001',
        'trace_id':'trace-ev-m1-01-0001','gate_id':'EV-M1-01',
        'repository':'sixthu98-dev/agentic_ai_automated_workflows',
        'head_sha':'0123456789abcdef0123456789abcdef01234567','image_digest':'sha256:'+'a'*64,
        'suite':{'name':'m1','version':'1.0.0','expected_tests':5,'executed_tests':5,'failures':0,'errors':0,'skipped':0},
        'artifacts':[{'path':'junit.xml','sha256':hashlib.sha256(raw).hexdigest(),'size_bytes':len(raw)}],
        'canonicalization':{'algorithm':'RFC8785-JCS','manifest_sha256':'0'*64,'canonical_sha256':'0'*64},
        'attestation':{'plane':'plane-3','status':'NOT_ATTESTED','attestor_id':None},
        'evidence_lock':{'status':'NOT_LOCKED','locked_at_utc':None},
        'verdict':'UNVERIFIED','created_at_utc':'2026-12-15T00:00:00Z'
    }

def _write_bundle(tmp_path):
    raw=b'<testsuite/>'
    (tmp_path/'junit.xml').write_bytes(raw)
    record=write_integrity_fields(tmp_path,_record(raw))
    manifest=artifact_manifest(tmp_path,record)
    (tmp_path/'SHA256SUMS.json').write_bytes(canonical_json_bytes(manifest)+b'\n')
    return record

def test_jcs_canonical_bytes():
    assert canonical_json_bytes({'b':2,'a':1}) == b'{"a":1,"b":2}'

def test_hash_projection_omits_self_referential_hash():
    projection=record_integrity_payload(_record(b'<testsuite/>'))
    assert 'canonical_sha256' not in projection['canonicalization']

def test_record_and_manifest_integrity_round_trip(tmp_path):
    record=_write_bundle(tmp_path)
    assert verify_record_integrity(tmp_path,record)['canonical_sha256'] == record['canonicalization']['canonical_sha256']

def test_artifact_mutation_rejected(tmp_path):
    record=_write_bundle(tmp_path)
    (tmp_path/'junit.xml').write_bytes(b"<testsuite tampered='yes'/>")
    with pytest.raises(ValueError,match='ARTIFACT_DIGEST_OR_SIZE_MISMATCH'):
        verify_record_integrity(tmp_path,record)

def test_record_mutation_rejected(tmp_path):
    record=_write_bundle(tmp_path)
    record['head_sha']='f'*40
    with pytest.raises(ValueError,match='EVIDENCE_RECORD_CANONICAL_HASH_MISMATCH'):
        verify_record_integrity(tmp_path,record)

def test_manifest_mutation_rejected(tmp_path):
    record=_write_bundle(tmp_path)
    (tmp_path/'SHA256SUMS.json').write_text('[]')
    with pytest.raises(ValueError,match='MANIFEST_FILE_CONTENT_MISMATCH'):
        verify_record_integrity(tmp_path,record)
