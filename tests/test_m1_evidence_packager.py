import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from verification.m1_integrity import verify_record_integrity
SCRIPT = ROOT / 'scripts/package_m1_gate_evidence.py'
HEAD = '0123456789abcdef0123456789abcdef01234567'
IMAGE = 'sha256:' + 'a' * 64
PROVENANCE = {'schema_version':'aras-image-provenance.v1','image_ref':'registry.example/aras@'+IMAGE,'container_id':'container-id-1','image_id':'sha256:'+'b'*64,'image_digest':IMAGE,'captured_at_utc':'2026-12-15T00:00:00Z'}

def _junit(path, n):
    cases = ''.join(f'<testcase classname="suite" name="case{i}"/>' for i in range(n))
    path.write_text(f'<testsuite name="gate" tests="{n}" failures="0" errors="0" skipped="0">{cases}</testsuite>')

def test_packages_gate_with_unique_bindings_and_unverified_verdict(tmp_path):
    source = tmp_path / 'source.xml'
    _junit(source, 5)
    provenance = tmp_path / 'image-provenance.json'
    provenance.write_text(json.dumps(PROVENANCE))
    out = tmp_path / 'out'
    run = subprocess.run([sys.executable, str(SCRIPT), '--gate-id', 'EV-M1-01', '--junit', str(source), '--image-provenance', str(provenance), '--output-root', str(out), '--head-sha', HEAD], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    bundle = out / 'EV-M1-01'
    record = json.loads((bundle / 'evidence_record.json').read_text())
    root = ET.parse(bundle / 'junit.xml').getroot()
    props = {x.get('name'): x.get('value') for x in root.findall('./properties/property')}
    assert set(props) == {'trace_id','gate_id','evidence_id','head_sha','image_digest'}
    assert props['trace_id'] == record['trace_id'] and props['evidence_id'] == record['evidence_id']
    assert record['verdict'] == 'UNVERIFIED' and record['attestation']['status'] == 'NOT_ATTESTED'
    assert verify_record_integrity(bundle, record)['canonical_sha256'] == record['canonicalization']['canonical_sha256']

def test_rejects_wrong_expected_count(tmp_path):
    source = tmp_path / 'source.xml'
    _junit(source, 4)
    provenance = tmp_path / 'image-provenance.json'
    provenance.write_text(json.dumps(PROVENANCE))
    run = subprocess.run([sys.executable, str(SCRIPT), '--gate-id', 'EV-M1-01', '--junit', str(source), '--image-provenance', str(provenance), '--output-root', str(tmp_path / 'out'), '--head-sha', HEAD], capture_output=True, text=True)
    assert run.returncode != 0
