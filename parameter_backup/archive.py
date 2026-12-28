"""Append a verified archive to the public distribution branch."""
from pathlib import Path
import json
import shutil
import sys
import hashlib

source, dest = map(Path,sys.argv[1:])
entry=json.loads((source/"index.json").read_text())
ledger=dest/"versions.json"
versions=json.loads(ledger.read_text()) if ledger.exists() else []
if versions and versions[-1]["id"]==entry["id"]:
    print("Unchanged parameter sources")
    sys.exit(0)
archive=source/"EMA-Parameters.zip"
if hashlib.sha256(archive.read_bytes()).hexdigest()!=entry["sha256"]:
    raise ValueError("Invalid archive")
target=dest/"versions"/(entry["commit"]+".zip")
target.parent.mkdir(exist_ok=True)
if target.exists():
    raise ValueError("Refusing to overwrite an existing backup")
shutil.copyfile(archive,target)
versions.append(entry)
ledger.write_text(json.dumps(versions,indent=2)+"\n")
print("New verified archive",entry["commit"])
