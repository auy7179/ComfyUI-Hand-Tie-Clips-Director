"""Pure Subject Guardian regression; no ComfyUI / Torch / GPU required."""
import importlib.util
import pathlib
import unittest

PATH = pathlib.Path(__file__).resolve().parents[1] / "director_subject_guardian.py"
SPEC = importlib.util.spec_from_file_location("director_subject_guardian", PATH)
g = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(g)
RET = {"fully_preserved": "face, bone structure, and hairstyle carry over exactly",
       "partially_copy": "the garment and its cut carry over, moving naturally with the body",
       "reference": "the layout, surfaces, and light carry over as the setting",
       "prop": "the object's shape, material, and colour carry over, wherever the action puts it"}


def row(tag, subject=None, retention="reference", desc=""):
    return dict(tag=tag, subject=subject, retention=retention, desc=desc)


class TestSubjectGuardian(unittest.TestCase):
    def test_actual_media_and_wardrobe(self):
        rows = [row("jay", 1, "fully_preserved"), row("coat", 1, "partially_copy"),
                row("room"), row("nont", 2, "fully_preserved")]
        block, lines, defined = g.build_start(rows,
            {1: {"name": "JAY", "locked": "ผมดำ", "context": "เสื้อสีฟ้า"}},
            {"coat": 1, "room": 2, "nont": [3, 4]}, {"jay": 2}, RET)
        self.assertEqual(defined, {1, 2})
        self.assertIn("<Subject 1> is JAY, the person in <Video 2>.", block)
        self.assertIn("<Subject 2> is the person in <Picture 3>, <Picture 4>.", block)
        self.assertNotIn("<Picture 1>", block.split("\n\n")[0])
        self.assertIn("<Subject 1>: ผมดำ\n<Subject 1>: เสื้อสีฟ้า", block)
        self.assertIn("For <Subject 1>.", block.split("retention_analysis:")[1])

    def test_missing_and_mixed_members(self):
        block, lines, defined = g.build_start(
            [row("jay", 1, "fully_preserved"), row("missing", 2, "fully_preserved")],
            {}, {"jay": [1, 3]}, {"jay": 1}, RET)
        self.assertIn("<Picture 1>, <Picture 3>, <Video 1>", block)
        self.assertEqual(defined, {1})
        self.assertNotIn("<Subject 2>", block)

    def test_product_only_restart(self):
        block, lines, defined = g.build_start([row("boot", None, "prop")],
            {1: {"name": "JAY"}}, {"boot": 1}, {}, RET)
        self.assertNotIn("subject_definitions:", block)
        self.assertIn("retention_analysis:", block)
        self.assertFalse(defined)

    def test_outfit_only_does_not_define_actor(self):
        block, lines, defined = g.build_start([row("coat", 1, "partially_copy")],
            {1: {"name": "JAY"}}, {"coat": 1}, {}, RET)
        self.assertNotIn("<Subject 1>", block)
        self.assertFalse(lines)

    def test_active_asset_tag_is_media(self):
        original = {"jay": 1, "coat": 1, "old_coat": 1}
        result = g.subject_tag_map(original, [row("coat", 1, "partially_copy")],
            {"coat": 2}, {})
        self.assertEqual(result, {"jay": 1, "old_coat": 1})
        self.assertIn("coat", original)

    def test_voice_after_soundtrack(self):
        block, lines, defined = g.build_start([row("jay", 1, "fully_preserved")],
            {}, {}, {"jay": 1}, RET)
        block = block.replace("\n\nretention_analysis:", "\n<Audio 2> is the voice-timbre reference for <Subject 1> (S1).\n\nretention_analysis:")
        self.assertEqual(g.audit_generated(block, lines, defined, [(2, 1)],
            {"Picture": 0, "Video": 1, "Audio": 2}, True), [])
        warnings = g.audit_generated(block, lines, defined, [(1, 1)],
            {"Picture": 0, "Video": 1, "Audio": 1}, True)
        self.assertTrue(any("outside" in w for w in warnings))
        self.assertTrue(any("canonical timbre" in w for w in warnings))

    def test_dialogue_not_modified_or_audited(self):
        line = "<d>[Thai] คิดถึงนะ <Picture 99></d>"
        self.assertEqual(g.audit_generated(line, (), set(), [], {}, False), [])

    def test_integrity_failure(self):
        with self.assertRaises(RuntimeError):
            g.audit_generated("wrong", ("<Subject 1> is a person.",),
                              {1}, [], {}, True)

    def test_continuation_no_false_missing_subject(self):
        self.assertEqual(g.audit_generated("<Subject 1> continues.", (), set(),
                                         [], {}, False), [])

    def test_scope(self):
        self.assertTrue(g.enabled("motion_context", "next", False, "", [1]))
        for args in [("hand_tie", "next", False, "", [1]),
                     ("sand_tie", "next", False, "", [1]),
                     ("motion_context", "verbatim", False, "", [1]),
                     ("motion_context", "next", True, "", [1]),
                     ("motion_context", "next", False, "song.wav", [1]),
                     ("motion_context", "next", False, "", [])]:
            self.assertFalse(g.enabled(*args))
        self.assertFalse(g.enabled("motion_context", "next", False, "", [1], True))


if __name__ == "__main__":
    unittest.main()
