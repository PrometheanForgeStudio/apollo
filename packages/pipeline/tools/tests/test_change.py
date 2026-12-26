import tempfile
import unittest
from pathlib import Path

from tools.core import notes, pipelines
from tools.core.assets import Library
from tools.core.providers.blender import script_error


class NotesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.lib = Library(Path(tmp.name))
        self.id = self.lib.create("Barrel")["id"]
        self.lib.new_version(self.id, "prop-3d", {})

    def change(self, status, stage=None):
        record = self.lib.new_version(self.id, "change-3d", {"notes": "n1"})
        record["status"] = status
        if stage:
            record["stages"]["change"] = {"status": stage}
        self.lib.save_version(record)
        return record["version"]

    def note(self):
        return notes.listing(self.lib, self.id)[0]

    def test_state_follows_the_versions_made_for_a_note(self):
        notes.add(self.lib, self.id, "v0001", "Taller", "1,2,3", by="ana")
        self.assertEqual(("open", None, [1.0, -3.0, 2.0]),
                         (self.note()["state"], self.note()["changed_in"], self.note()["point_blender"]))
        waiting = self.change("awaiting-approval", "awaiting-approval")
        self.assertEqual(("waiting", waiting), (self.note()["state"], self.note()["changed_in"]))
        self.change("rejected")                       # the newest attempt is the one that counts
        self.assertEqual("open", self.note()["state"])
        made = self.change("awaiting-approval", "completed")
        self.assertEqual(("changed", made), (self.note()["state"], self.note()["changed_in"]))
        notes.update(self.lib, self.id, "n1", status="done", reply="Good", by="ana")
        self.assertEqual(("done", "Good"), (self.note()["state"], self.note()["replies"][0]["text"]))

    def test_a_failed_try_says_why(self):
        notes.add(self.lib, self.id, "v0001", "Taller")
        made = self.change("failed")
        self.assertEqual(("open", f"{made}: None"), (self.note()["state"], self.note()["last_error"]))

    def test_a_pin_keeps_what_it_hit(self):
        detail = ('{"normal": [0, 1, 0], "object": "Lid", "material": "Oak", "by": "someone",'
                  ' "camera": {"position": [1, 2, 3], "target": [0, 0, 0]}}')
        notes.add(self.lib, self.id, "v0001", "Lower", "0,1,0", detail=detail)
        note = self.note()
        self.assertEqual(("Lid", "Oak", [0.0, 1.0, 0.0]), (note["object"], note["material"], note["normal"]))
        self.assertEqual([1.0, 2.0, 3.0], note["camera"]["position"])
        self.assertEqual("", note["created_by"])
        with self.assertRaises(ValueError):
            notes.add(self.lib, self.id, "v0001", "x", detail="[1]")

    def test_refuses_bad_input(self):
        for call in (lambda: notes.add(self.lib, self.id, "v0001", " "),
                     lambda: notes.add(self.lib, self.id, "v0001", "x", "1,nan,3"),
                     lambda: notes.add(self.lib, self.id, "v0099", "x"),
                     lambda: notes.update(self.lib, self.id, "n9", status="done")):
            with self.assertRaises((ValueError, KeyError)):
                call()


class ChangePipelineTest(unittest.TestCase):
    def test_the_script_waits_for_a_person_before_it_runs(self):
        stages = pipelines.PIPELINES["change-3d"].build({"change_version": "v0001", "script": "pass"})
        change = next(s for s in stages if s.id == "change")
        self.assertEqual(("before", {"mesh": "base:mesh", "script": "script:script"}),
                         (change.approval, change.inputs))

    def test_a_new_model_has_no_base_and_still_waits(self):
        stages = pipelines.PIPELINES["create-3d"].build({"script": "pass"})
        self.assertEqual(["script", "change"], [s.id for s in stages][:2])
        self.assertEqual("before", stages[1].approval)

    def test_needs_a_version_and_a_script(self):
        for params in ({"script": "pass"}, {"change_version": "v0001", "script": "  "}):
            with self.assertRaises(ValueError):
                pipelines.PIPELINES["change-3d"].build(params)

class ScriptErrorTest(unittest.TestCase):
    def test_the_python_error_is_picked_out_of_blenders_output(self):
        log = ("Traceback (most recent call last):\n  File \"change.py\", line 2\n"
               "\x1b[1;35mKeyError\x1b[0m: \x1b[35m'no such object'\x1b[0m\nError: script failed, file: 'x', exiting.\n")
        self.assertEqual("KeyError: 'no such object'", script_error(log))
        self.assertEqual("", script_error("Blender quit"))
