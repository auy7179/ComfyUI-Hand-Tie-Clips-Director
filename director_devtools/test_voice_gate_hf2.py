"""Offline source-contract regression for scoped Native voice gate; not GPU."""
import ast
import pathlib
import unittest
SOURCE = pathlib.Path(__file__).resolve().parents[1] / "h3_ref_chain.py"
class VoiceGate(unittest.TestCase):
    def test_gate_matrix(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
        matches = [n for n in ast.walk(tree) if isinstance(n, ast.If)
                   and ast.unparse(n.test) == "_director_generated and str(voice_every_hop) == 'speaking'"]
        self.assertEqual(len(matches), 1)
        gate = compile(ast.fix_missing_locations(ast.Module(body=matches, type_ignores=[])), "<gate>", "exec")
        for scoped in (False, True):
            for mode in ("off", "on", "speaking"):
                for start in (False, True):
                    for lift in (False, True):
                        env = dict(_director_generated=scoped, voice_every_hop=mode,
                                   hop_is_start=start, _voice_lift=lift, _voice_start=start)
                        exec(gate, env)
                        expected = start and lift if scoped and mode == "speaking" else start
                        self.assertEqual(env["_voice_start"], expected)
if __name__ == "__main__": unittest.main()
