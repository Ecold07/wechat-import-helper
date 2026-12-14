import io
import base64
import itertools
import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/wechat-import-helper/scripts"))
import build  # noqa: E402


class BuildTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.output = self.folder / "import.html"

    def test_demo(self):
        source = ROOT / "examples/blue/article.json"
        data = build.build(source, self.output, parts=2)
        self.assertEqual(len(data["parts"]), 2)
        ids = [b["ids"] for p in data["parts"] for b in p["blocks"] if "ids" in b]
        self.assertEqual(ids, [[0], [1, 2, 3], [4, 5, 6]])
        self.assertNotIn(str(ROOT), self.output.read_text(encoding="utf8"))

    def test_balancing(self):
        for sizes in ([11, 12, 13, 14, 15], [99, 2, 5, 4, 3, 6]):
            blocks = [{"kind": "text", "text": "a" * (s * 400)} for s in sizes]
            weights = [build.partition([b], [])[0]["bytes"] for b in blocks]
            for k in range(1, len(blocks) + 1):
                parts = build.partition(blocks, [], k)
                self.assertEqual(len(parts), k)
                self.assertEqual([b for p in parts for b in p["blocks"]], blocks)
                options = itertools.combinations(range(1, len(blocks)), k - 1)
                best = min(max(sum(weights[a:b]) for a, b in zip((0,)+c, c+(len(blocks),)))
                           for c in options)
                self.assertEqual(max(p["bytes"] for p in parts), best)

    def test_automatic_never_strands_heading(self):
        data = build.build(ROOT / "examples/blue/article.json", self.output, target=500)
        self.assertGreater(len(data["parts"]), 1)
        for p in data["parts"]:
            self.assertNotEqual(p["blocks"][-1]["kind"], "heading")
        with self.assertRaises(ValueError):
            build.partition([{"kind": "text", "text": "one"}], [], 2)

    def test_script_text_round_trip(self):
        payload = '</script><script>alert("a")</script> & 你好'
        f = self.folder / "article.json"
        f.write_text(json.dumps({"title": payload, "blocks": [payload]}), encoding="utf8")
        build.build(f, self.output)
        page = self.output.read_text(encoding="utf8")
        self.assertNotIn(payload, page)
        data = json.loads(page.split("const data=", 1)[1].splitlines()[0])
        self.assertEqual(data["title"], payload)
        self.assertEqual(data["parts"][0]["blocks"][0]["text"], payload)

    def test_reject_invalid_content(self):
        for block in [{"image": "missing.png"}, {"gallery": ["one.jpg"]},
                      {"heading": "孤立标题"}, {"text": ""}, {"text": "x", "extra": 1}]:
            with self.subTest(block=block), self.assertRaises(ValueError):
                build.normalize({"title": "T", "blocks": [block]}, self.folder, 1080, 80)

    def test_image_boundaries(self):
        f = self.folder / "图.png"
        Image.new("RGBA", (800, 400), (0, 0, 0, 0)).save(f)
        before = f.read_bytes()
        item = build.encode_image(self.folder, f.name, 400, 90)
        self.assertEqual(f.read_bytes(), before)
        decoded = base64.b64decode(item["src"].split(",")[1])
        with Image.open(io.BytesIO(decoded)) as im:
            self.assertEqual(im.size, (400, 200))
            self.assertEqual(im.getpixel((1, 1)), (255, 255, 255))
        sub = self.folder / "sub"
        sub.mkdir()
        for name in ("../图.png", str(f)):
            with self.assertRaises(ValueError):
                build.encode_image(sub, name, 400, 90)


if __name__ == "__main__":
    unittest.main()
