import hashlib
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'scripts/lock-sec-e2e-evidence.sh'

def test_failure_evidence_is_copied_and_locked_without_mutating_source(tmp_path):
    source=tmp_path/'source'; source.mkdir(); (source/'junit.xml').write_text('<testsuite/>')
    lock_root=tmp_path/'locked'
    run=subprocess.run(['bash',str(SCRIPT),str(source),str(lock_root)],capture_output=True,text=True)
    assert run.returncode==0,run.stderr
    target=Path(run.stdout.strip())
    assert target.is_dir() and (target/'junit.xml').read_text()=='<testsuite/>'
    assert (target/'SHA256SUMS').is_file()
    expected=hashlib.sha256((target/'junit.xml').read_bytes()).hexdigest()
    assert expected in (target/'SHA256SUMS').read_text()
    assert (source/'junit.xml').exists()
    assert (target/'junit.xml').stat().st_mode & 0o222 == 0
