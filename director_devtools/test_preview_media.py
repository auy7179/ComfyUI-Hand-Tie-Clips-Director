"""Offline preview validation tests; no ComfyUI imports."""
import base64
import importlib.util
import pathlib
import tempfile
import unittest
P=pathlib.Path(__file__).resolve().parents[1]/"director_preview_media.py"
spec=importlib.util.spec_from_file_location("director_preview_media",P)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
enc=lambda b:base64.b64encode(b).decode()
MP4=b"\x00\x00\x00\x10ftypisom\x00\x00\x00\x00"
WEBM=b"\x1a\x45\xdf\xa3webm"
class Preview(unittest.TestCase):
    def test_mp4(self):self.assertEqual(m.decode_clip(enc(MP4),"mp4"),MP4)
    def test_webm(self):self.assertEqual(m.decode_clip(enc(WEBM),"webm"),WEBM)
    def test_wrong_format(self):
        for data,ext in [(MP4,"webm"),(WEBM,"mp4"),(b"<html>","mp4"),(MP4,"svg")]:
            with self.assertRaises(ValueError):m.decode_clip(enc(data),ext)
    def test_bad_base64(self):
        with self.assertRaises(ValueError):m.decode_clip("%%%","mp4")
    def test_limit(self):
        with self.assertRaises(ValueError):m.decode_clip("A"*((m.MAX_CLIP_BYTES+2)//3*4+4),"mp4")
    def test_names(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);name=m.clip_name(MP4,"mp4")
            self.assertEqual(m.clip_path(root,name),root/name)
            for v in ("../bad.mp4","x.mp4","a"*64+".html"):
                with self.assertRaises(ValueError):m.clip_path(root,v)
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td);outside=root/"outside";outside.write_bytes(MP4)
            name=m.clip_name(MP4,"mp4")
            try:(root/name).symlink_to(outside)
            except OSError:self.skipTest("symlink unavailable")
            with self.assertRaises(ValueError):m.clip_path(root,name)
if __name__=="__main__":unittest.main()
