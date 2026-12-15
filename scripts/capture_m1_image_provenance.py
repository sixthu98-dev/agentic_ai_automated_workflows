#!/usr/bin/env python3
"""Capture immutable image digest from the image actually used by a Docker container."""
from __future__ import annotations
import argparse,json,re,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
import sys
SHA=re.compile(r'^sha256:[0-9a-f]{64}$')
def inspect(kind,ref):
    r=subprocess.run(['docker','inspect','--type',kind,ref],check=True,capture_output=True,text=True)
    data=json.loads(r.stdout)
    if not isinstance(data,list) or len(data)!=1: raise ValueError('DOCKER_INSPECT_AMBIGUOUS')
    return data[0]
def capture(image_ref,container_id):
    if '@sha256:' not in image_ref: raise ValueError('IMAGE_REFERENCE_NOT_DIGEST_PINNED')
    container=inspect('container',container_id)
    image_id=container.get('Image')
    if not isinstance(image_id,str) or not image_id.startswith('sha256:'): raise ValueError('CONTAINER_IMAGE_ID_MISSING')
    image=inspect('image',image_id)
    repo_digests=image.get('RepoDigests') or []
    matching=[x for x in repo_digests if x==image_ref]
    digest=image_ref.rsplit('@',1)[1]
    if not matching or not SHA.fullmatch(digest): raise ValueError('RUNNING_IMAGE_DIGEST_MISMATCH')
    return {'schema_version':'aras-image-provenance.v1','image_ref':image_ref,'container_id':container_id,'image_id':image_id,'image_digest':digest,'captured_at_utc':datetime.now(timezone.utc).isoformat().replace('+00:00','Z')}
def main():
    p=argparse.ArgumentParser(); p.add_argument('--image-ref',required=True); p.add_argument('--container-id',required=True); p.add_argument('--output',required=True); a=p.parse_args()
    try:
        result=capture(a.image_ref,a.container_id); Path(a.output).write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8'); print(json.dumps(result)); return 0
    except Exception as exc: print(json.dumps({'status':'BLOCKED','reason_code':str(exc).split(':')[0]})); return 1
if __name__=='__main__': raise SystemExit(main())
