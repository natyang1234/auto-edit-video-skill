import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from revision_history import update


class LocalVersions(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.history = root / "history.json"
        self.a, self.b, self.c = (root / f"{i}.mp4" for i in range(3))
        for i, file in enumerate((self.a, self.b, self.c)):
            file.write_bytes(bytes([i]))

    def test_undo_redo_without_recoding(self):
        update(self.history, "record", self.a, self.b)
        update(self.history, "record", self.b, self.c)
        for op, target in (("undo", self.b), ("undo", self.a), ("redo", self.b), ("status", self.b)):
            result = update(self.history, op)
            self.assertEqual(Path(result["active"]["path"]), target.resolve())
            self.assertEqual(result["approval"], "not_granted")
        self.assertEqual([p.read_bytes() for p in (self.a, self.b, self.c)], [b"\0", b"\1", b"\2"])

    def test_mismatch_and_branch_do_not_mutate(self):
        update(self.history, "record", self.a, self.b)
        update(self.history, "undo")
        snapshot = self.history.read_bytes()
        self.b.write_bytes(b"changed")
        for action in ("redo", "undo"):
            with self.assertRaises(ValueError):
                update(self.history, action)
        with self.assertRaises(ValueError):
            update(self.history, "record", self.a, self.c)
        self.assertEqual(self.history.read_bytes(), snapshot)

    def test_unrelated_file_protected(self):
        self.history.write_text("{}")
        with self.assertRaises(ValueError):
            update(self.history, "record", self.a, self.b)
        self.assertEqual(self.history.read_text(), "{}")

    def test_agent_dispatch(self):
        command = [sys.executable, str(SCRIPTS / "auto_edit.py")]
        for name in ("revision", "visual-review", "word-captions", "timeline-director"):
            help_result = subprocess.run(command + [name, "--help"], capture_output=True, text=True)
            self.assertEqual(help_result.returncode, 0, help_result.stderr)
            self.assertIn("usage:", help_result.stdout)
        result = subprocess.check_output(command + ["revision", "record", "--history",
            str(self.history), "--before", str(self.a), "--after", str(self.b)])
        self.assertEqual(json.loads(result)["index"], 1)
