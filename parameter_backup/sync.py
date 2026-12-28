"""Install once with Python 3.9+ or run manually. No GitHub credentials required."""
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from urllib.request import Request, urlopen
import zipfile

ROOT = Path.home() / "EMA-Backups"
BASE = "https://raw.githubusercontent.com/panopoulosg123-lab/ema-scanner/parameter-archives/"
NAME = "EMA-Parameters"
LABEL = "org.ema.scanner.parameters"


def fetch(name):
    with urlopen(Request(BASE+name,headers={"Cache-Control":"no-cache"}),timeout=90) as response:
        return response.read()


def sync(root=ROOT,download=fetch):
    root.mkdir(exist_ok=True,parents=True)
    records=json.loads(download("versions.json"))
    if not records:
        raise ValueError("No backup records")
    for record in records:
        revision=record["commit"]
        if not re.fullmatch("[0-9a-f]{40}",revision):
            raise ValueError("Bad revision")
        target=root/revision
        if target.exists():
            blob=(target/"EMA-Parameters.zip").read_bytes()
        else:
            blob=download("versions/"+revision+".zip")
        if hashlib.sha256(blob).hexdigest()!=record["sha256"]:
            raise ValueError("ZIP checksum mismatch: "+revision)
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            manifest=json.loads(archive.read("manifest.json"))
            if manifest["commit"]!=revision or archive.testzip():
                raise ValueError("Bad archive: "+revision)
            docs={n:archive.read(n) for n in ("Parameters.md","Parameters.pdf")}
            for n,data in docs.items():
                if hashlib.sha256(data).hexdigest()!=manifest["files"][n]:
                    raise ValueError("Bad document: "+n)
        if target.exists():
            if any((target/n).read_bytes()!=d for n,d in docs.items()):
                raise ValueError("Local copy changed; preserve and move aside: "+str(target))
            continue
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            stage=Path(tmp)/"new"
            stage.mkdir()
            for n,data in docs.items():
                (stage/n).write_bytes(data)
            (stage/"EMA-Parameters.zip").write_bytes(blob)
            (stage/"index.json").write_text(json.dumps(record,indent=2))
            stage.rename(target)
    (root/"LATEST.txt").write_text(revision+"\n"+records[-1]["date"]+"\n")
    return revision


def install():
    script=ROOT/"sync.py"
    if Path(__file__).resolve()!=script.resolve():
        shutil.copyfile(__file__,script)
    exe=sys.executable
    system=platform.system()
    if system=="Windows":
        command=subprocess.list2cmdline([exe,str(script),"--sync"])
        subprocess.run(["schtasks","/Create","/SC","DAILY","/ST","19:00","/TN",NAME,"/TR",command,"/F"],check=True)
    elif system=="Darwin":
        folder=Path.home()/"Library/LaunchAgents"
        folder.mkdir(exist_ok=True,parents=True)
        path=folder/(LABEL+".plist")
        path.write_bytes(plistlib.dumps(dict(Label=LABEL,ProgramArguments=[exe,str(script),"--sync"],
            StartCalendarInterval=dict(Hour=19,Minute=0),RunAtLoad=True)))
        domain="gui/"+str(os.getuid())
        subprocess.run(["launchctl","bootout",domain+"/"+LABEL],capture_output=True)
        subprocess.run(["launchctl","bootstrap",domain,str(path)],check=True)
    elif system=="Linux":
        folder=Path.home()/".config/systemd/user"
        folder.mkdir(exist_ok=True,parents=True)
        def quoted(x):
            return '"'+str(x).replace('\\','\\\\').replace('"','\\"').replace('%','%%').replace('$','$$')+'"'
        (folder/(LABEL+".service")).write_text("[Service]\nType=oneshot\nExecStart="+quoted(exe)+" "+quoted(script)+" --sync\n")
        (folder/(LABEL+".timer")).write_text("[Timer]\nOnCalendar=*-*-* 19:00:00\nPersistent=true\n[Install]\nWantedBy=timers.target\n")
        subprocess.run(["systemctl","--user","daemon-reload"],check=True)
        subprocess.run(["systemctl","--user","enable","--now",LABEL+".timer"],check=True)
    else:
        raise RuntimeError(system)


if __name__=="__main__":
    ROOT.mkdir(exist_ok=True)
    try:
        version=sync()
        if "--install" in sys.argv:
            install()
        result="OK "+version
        print(result, ROOT)
    except Exception as exc:
        result="ERROR "+str(exc)
        raise
    finally:
        with (ROOT/"sync.log").open("a",encoding="utf-8") as log:
            log.write(datetime.now(timezone.utc).isoformat()+" "+result+"\n")
