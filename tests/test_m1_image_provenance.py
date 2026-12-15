import json
import subprocess
import pytest
from scripts.capture_m1_image_provenance import capture

IMAGE_REF="registry.example/aras-runtime@sha256:"+"a"*64
CONTAINER_ID="container-id"

def test_capture_requires_pinned_image_and_matches_running_container(monkeypatch):
    responses=[
        [{"Image":"sha256:"+"b"*64}],
        [{"RepoDigests":[IMAGE_REF]}],
    ]
    def fake_run(args,check,capture_output,text):
        data=responses.pop(0)
        class Result: stdout=json.dumps(data)
        return Result()
    monkeypatch.setattr(subprocess,"run",fake_run)
    result=capture(IMAGE_REF,CONTAINER_ID)
    assert result["image_digest"]=="sha256:"+"a"*64
    assert result["image_id"]=="sha256:"+"b"*64

def test_capture_rejects_mutable_tag():
    with pytest.raises(ValueError,match="IMAGE_REFERENCE_NOT_DIGEST_PINNED"):
        capture("registry.example/aras-runtime:latest",CONTAINER_ID)
