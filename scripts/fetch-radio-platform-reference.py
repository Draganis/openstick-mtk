#!/usr/bin/env python3
"""Fetch only pinned MT6735 platform source references, verify Git blob IDs."""
import concurrent.futures, hashlib, json, pathlib, urllib.request
root = pathlib.Path('build/radio-bringup/vendor')
rev = 'fd56f2dfa7b44175599189a56b057a51cfebcc1d'
base = 'https://raw.githubusercontent.com/orangepi-xunlong/OrangePi4G-iot_kernel/' + rev + '/'
manifest = pathlib.Path('manifests/radio-platform-reference.json')
entries = json.loads(manifest.read_text())
assert entries['revision'] == rev

def fetch(item):
    p = root / item['path']
    p.parent.mkdir(parents=True, exist_ok=True)
    b = p.read_bytes() if p.exists() else urllib.request.urlopen(base + item['path'], timeout=15).read()
    assert hashlib.sha1(f'blob {len(b)}\0'.encode() + b).hexdigest() == item['git_blob']
    assert hashlib.sha256(b).hexdigest() == item['sha256']
    p.write_bytes(b)
    return item['path']

with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    for p in pool.map(fetch, entries['files']):
        print('GIT_BLOB_AND_SHA256_VERIFIED', p)
