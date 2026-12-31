import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from render import build


def example():
    fmt = (ROOT / "references/format.md").read_text(encoding="utf-8")
    return json.loads(fmt.split("```json")[1].split("```")[0])


class RenderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

    def test_examples(self):
        for name in ["example", "parallel"]:
            spec = json.loads((ROOT / f"references/{name}.json").read_text(encoding="utf-8"))
            files = build(spec, self.out)
            self.assertEqual(len(spec["charts"]), len(files))
            for file, chart in zip(files, spec["charts"]):
                svg = ET.parse(self.out / file)
                self.assertEqual(len(svg.findall('.//*[@data-node]')), len(chart["nodes"]))
                self.assertTrue(svg.findall('.//*[@stroke-dasharray="7 6"]'))
            if name == "parallel":
                self.assertEqual((self.out / files[0]).read_bytes(),
                                 (ROOT / "assets/parallel.svg").read_bytes())

    def test_literal_text(self):
        data = example()
        message = '</article><script>alert("demo")</script>'
        data["charts"][0]["nodes"][1]["detail"]["来源"] = message
        data["sections"][0]["text"] = message
        build(data, self.out)
        html = (self.out / "report.html").read_text(encoding="utf-8")
        self.assertNotIn(message, html)
        self.assertEqual(html.count("&lt;script&gt;"), 2)

    def test_decision(self):
        data = example()
        data["charts"][0]["edges"][3].pop("label")
        with self.assertRaisesRegex(ValueError, "decision outcomes"):
            build(data, self.out)

    def test_no_exit(self):
        data = example()
        data["charts"][0]["edges"].append(["end", "gate"])
        with self.assertRaisesRegex(ValueError, "No path"):
            build(data, self.out)

    def test_overlap(self):
        data = example()
        data["charts"][0]["nodes"][1]["x"] = 320
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            build(data, self.out)

    def test_wire_crossing(self):
        data = example()
        data["charts"][0]["edges"].append(["start", "gate"])
        with self.assertRaisesRegex(ValueError, "passes through"):
            build(data, self.out)

    def test_bad_comparison_table(self):
        data = example()
        data["sections"][0].update(columns=["a","b"], rows=[["a"]])
        with self.assertRaisesRegex(ValueError, "column count"):
            build(data, self.out)


if __name__ == "__main__":
    unittest.main()
