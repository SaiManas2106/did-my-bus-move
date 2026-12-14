"""Reproduce the December 13 baseline without disabling passenger safeguards."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).parent / "frozen"
INDEX = "b4386140c1d8e41fbc07443fab139804abd1657f7ee61cdb396c66523e1a38a2"


def check(path, expected):
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f"Original checker changed: {path.name}")
    return content


def run(batches):
    manifest = json.loads(check(ROOT / "sha256.json", INDEX))
    for name, digest in manifest.items():
        check(ROOT / name, digest)
    return json.loads(subprocess.check_output(
        ["node", "--experimental-strip-types", str(ROOT / "validation/boarding/run.mjs")],
        input=json.dumps(batches).encode(), timeout=100))
