import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from parameter_backup.telegram_zip import BASELINE, deliver


class Delivery(unittest.TestCase):
    def test_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rev = "a"*40
            (root/"versions").mkdir()
            archive = root/"versions"/(rev+".zip")
            (root/"versions.json").write_text(json.dumps([{"commit": BASELINE},
                {"commit": rev, "sha256": hashlib.sha256(b"good").hexdigest()}]))
            post = Mock(side_effect=RuntimeError)
            archive.write_bytes(b"bad")
            with self.assertRaises(ValueError):
                deliver(root, post)
            post.assert_not_called()
            archive.write_bytes(b"good")
            with self.assertRaises(RuntimeError):
                deliver(root, post)
            post = Mock()
            deliver(root, post)
            deliver(root, post)
            post.assert_called_once_with(rev, b"good")
