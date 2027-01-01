"""Export only tracked parameter sources from a committed revision."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile


def git(*args):
    return subprocess.check_output(["git", *args])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sources():
    names = git("ls-tree", "-r", "--name-only", "-z", "HEAD").decode().split("\0")
    selected = {}
    for name in sorted(names):
        p = Path(name)
        if not name:
            continue
        if (len(p.parts)==1 and (p.suffix in (".md",".json",".py") or name=="requirements.txt")
                or p.parts[0]=="Emma Scanner" and p.suffix in (".md",".pdf")
                or name in ("releases/degree.md","releases/wave3-daily.md","releases/hook25.md")
                or name in ("research/roblox_rule.py","research/roblox_rsi.py")):
            selected[name] = git("show","HEAD:"+name)
    return selected


def pdf(text, path, version):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.utils import simpleSplit
    for face,extra in (("Regular",""),("Bold","-Bold")):
        pdfmetrics.registerFont(TTFont(face,"/usr/share/fonts/truetype/dejavu/DejaVuSans"+extra+".ttf"))
    c=Canvas(str(path),pagesize=(595,842),invariant=True)
    c.setTitle("EMA Scanner • Αρχείο παραμέτρων")
    def page():
        c.setFillColorRGB(.05,.17,.29)
        c.rect(0,778,595,64,fill=1,stroke=0)
        c.setFillColorRGB(1,1,1)
        c.setFont("Bold",15)
        c.drawString(40,803,"EMA Scanner   /   Αρχείο παραμέτρων")
        c.setFont("Regular",10)
        c.drawRightString(554,803,version)
        c.setFillColorRGB(.2,.35,.4)
        c.drawString(40,24,"EMA   •   panopoulosg123-lab/ema-scanner")
        c.drawRightString(554,24,str(c.getPageNumber()))
        return 749
    y=page()
    import re
    for line in text.splitlines():
        if not line.strip() or line.startswith(("---","|---","```")):
            continue
        title=line.startswith("#")
        line=re.sub(r"\[([^]]+)\]\([^)]+\)",r"\1",line)
        line=line.lstrip("# ").replace("**","").replace("`","").replace("⚠️","(!)").strip("|").replace("|","    ")
        for icon,label in (("🟢","[OK]"),("🟡","[...]"),("🔴","[!]")):
            line=line.replace(icon,label)
        font,size=("Bold",12) if title else ("Regular",9)
        words=[]
        for word in line.split():
            while pdfmetrics.stringWidth(word,font,size)>490:
                words.append(word[:50])
                word=word[50:]
            words.append(word)
        lines=simpleSplit(" ".join(words),font,size,510)
        if y-len(lines)*(size+4)<(90 if title else 43):
            c.showPage()
            y=page()
        if title: y-=7
        c.setFont(font,size)
        c.setFillColorRGB(*((.015,.38,.38) if title else (.07,.15,.23)))
        for row in lines:
            c.drawString(40,y,row)
            y-=size+4
        y-=4
    c.save()


def build(out):
    out.mkdir(parents=True,exist_ok=True)
    files=sources()
    def read(name):
        return files[name].decode().strip()
    fingerprint=sha(json.dumps({k:sha(v) for k,v in files.items()},sort_keys=True).encode())
    revision=git("rev-parse","HEAD").decode().strip()
    date=git("show","-s","--format=%cI","HEAD").decode().strip()
    version=next(ast.literal_eval(n.value) for n in ast.parse(read("scanner_version.py")).body
                 if isinstance(n,ast.Assign) and getattr(n.targets[0],"id","")=="RELEASE")
    config=json.loads(read("strategies.json"))
    blocks=[f"# EMA Scanner {version} • Αρχείο παραμέτρων",f"{date} · commit {revision}",
            "Το αρχείο αποτυπώνει το συγκεκριμένο commit. Οι ρητές διευκρινίσεις υπερισχύουν παλαιότερων προτάσεων. Η κατάσταση υλοποίησης καταγράφεται χωριστά.",
            "## Κατάσταση υλοποίησης",read("SYSTEM_STATUS.md"),
            "## Συμφωνημένες προδιαγραφές και αποφάσεις",read("SYSTEM_SPECIFICATIONS.md"),
            f"## Ρυθμίσεις strategies.json • {len(config)} εγγραφές",
            "\n".join(f"- {k} = {json.dumps(v,ensure_ascii=False)}" for k,v in config.items()),
            "## Προφίλ Elliott ανά αγορά"]
    for source in ("champion_macd_policy.json","elliott_opposite.json"):
        policies=json.loads(read(source))
        blocks.append("### "+source)
        for market,profile in policies.get("markets",policies).items():
            blocks.append(f"- {market} · {profile['gate']} · "+json.dumps(profile["rule"],ensure_ascii=False))
    for name in ("WORK_LOG.md","README.md","Emma Scanner/Roblox-26-GR.md","releases/degree.md","releases/wave3-daily.md","releases/hook25.md","AGENTS.md"):
        blocks.extend(["## Πηγή • "+name,read(name)])
    text="\n\n".join(blocks)+"\n"
    (out/"Parameters.md").write_text(text,encoding="utf-8")
    pdf(text,out/"Parameters.pdf",version)
    entries={"sources/"+name:v for name,v in files.items()}
    for name in ("Parameters.md","Parameters.pdf"):
        entries[name]=(out/name).read_bytes()
    checks={k:sha(v) for k,v in entries.items()}
    manifest=dict(version=version,commit=revision,date=date,id=fingerprint,files=checks)
    entries["manifest.json"]=json.dumps(manifest,indent=2,ensure_ascii=False).encode()
    archive=out/"EMA-Parameters.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for name,value in entries.items():
            z.writestr(name,value)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() or any(sha(z.read(k))!=v for k,v in checks.items()):
            raise ValueError("Restore verification failed")
    (out/"index.json").write_text(json.dumps(dict(id=fingerprint,commit=revision,date=date,
        sha256=sha(archive.read_bytes())),indent=2)+"\n")
    print(version,len(config),len(entries),revision,fingerprint)


if __name__=="__main__":
    build(Path(sys.argv[1]))
