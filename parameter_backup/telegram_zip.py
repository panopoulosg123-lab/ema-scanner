"""Deliver new published archives, recording only verified Telegram acceptance."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import urllib.request
import uuid

# Last archive predating consent. Never backfill earlier versions.
BASELINE = "44276a6c04e7f0559613d9224e8222327d28b254"


def send(revision, blob):
    token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    chat = os.environ["TELEGRAM_CHAT_ID"].strip()
    boundary = uuid.uuid4().hex
    filename = f"EMA-Parameters-{revision[:12]}.zip"
    body = bytearray()
    for name, value in (("chat_id", chat), ("caption", f"EMA • Αντίγραφο παραμέτρων και ημερολογίου • {revision[:12]}")):
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{filename}"\r\nContent-Type: application/zip\r\n\r\n'.encode())
    body.extend(blob)
    body.extend(f"\r\n--{boundary}--\r\n".encode())
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendDocument",
        data=bytes(body), headers={"Content-Type": "multipart/form-data; boundary="+boundary})
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            result = json.load(response)
        document = result["result"]["document"]
        if result["ok"] is not True or not document["file_id"] or document["file_size"] != len(blob):
            raise ValueError()
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Telegram HTTP {error.code}") from None
    except Exception as error:
        print("Telegram response check", type(error).__name__, flush=True)
        raise RuntimeError("Telegram document acceptance unconfirmed") from None


def deliver(folder, post=send):
    rows = json.loads((folder/"versions.json").read_text())
    start = [r["commit"] for r in rows].index(BASELINE)+1
    receipts = folder/"telegram-accepted"
    for row in rows[start:]:
        rev = row["commit"]
        if not re.fullmatch("[0-9a-f]{40}",rev):
            raise ValueError("Invalid archive ID")
        marker = receipts/rev
        if marker.exists():
            if marker.read_text().strip() != row["sha256"]:
                raise ValueError("Receipt mismatch")
            continue
        blob = (folder/"versions"/(rev+".zip")).read_bytes()
        if hashlib.sha256(blob).hexdigest() != row["sha256"]:
            raise ValueError("Corrupt archive")
        post(rev,blob)
        receipts.mkdir(exist_ok=True)
        marker.write_text(row["sha256"]+"\n")
        print("TELEGRAM_ZIP_ACCEPTED",rev,flush=True)


if __name__=="__main__":
    deliver(Path(sys.argv[1]))
