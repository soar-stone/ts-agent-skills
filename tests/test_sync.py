import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SRC = Path(__file__).resolve().parents[1]
for path in (SRC/'skills').glob('*/scripts'):
    sys.path.insert(0,str(path))
with tempfile.TemporaryDirectory() as tmp:
    cwd = Path.cwd()
    try:
        os.chdir(tmp)
        for name in ['figma','feishu']:
            shutil.copyfile(SRC/f'templates/{name}.example.json',name+'.json')
        import figma_design as design
        import feishu_group as group
    finally:
        os.chdir(cwd)

class ProjectTests(unittest.TestCase):
    def test_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/'scripts/figma_design.py'
            dest.parent.mkdir()
            dest.write_text('custom')
            result = subprocess.run([sys.executable,SRC/'scripts/install.py','--project',tmp],capture_output=True)
            self.assertIn(b'Conflict',result.stderr)
            self.assertEqual(dest.read_text(),'custom')
            self.assertFalse((Path(tmp)/'.local').exists())

    def test_group(self):
        link='https://example.feishu.cn/docx/abc'
        rows=[dict(chat_id='a',content=link+'?q=2 '+link)]
        self.assertEqual(group.collect(rows,'a'),{link})
        with self.assertRaises(SystemExit):
            group.collect(rows,'b')

    def test_incremental(self):
        link='https://example.feishu.cn/docx/a'
        groups=('first','second')
        def scan(name,pin):
            return name, {link,link+name}
        with tempfile.TemporaryDirectory() as tmp, patch.object(group,'INDEX',Path(tmp)/'index'), patch.object(group,'GROUPS',groups), patch.object(group,'scan',scan), patch.object(group,'titles_for',lambda links:{u:'title' for u in links}), patch.object(sys,'argv',['test']):
            group.main()
            first=group.INDEX.read_bytes()
            self.assertEqual(json.loads(first)['sources'][link],list(groups))
            group.main()
            self.assertEqual(group.INDEX.read_bytes(),first)
            with patch.object(group,'GROUPS',('other',)),self.assertRaises(SystemExit):
                group.main()
            self.assertEqual(group.INDEX.read_bytes(),first)
class DesignTest(unittest.TestCase):
    def test_scope(self):
        url = f"https://www.figma.com/design/{design.FILE}?node-id=12-34&t=x"
        self.assertEqual(design.node_id(url), "12:34")
        with self.assertRaises(ValueError):
            design.node_id(url.replace(design.FILE, "other"))
        with self.assertRaises(ValueError):
            design.parse('<frame id="2:2"/>', "1:1")

    def test_project_isolation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(design, "CACHE", Path(tmp)):
            design.verify_source()
            with patch.object(design, "FILE", "otherProject"):
                with self.assertRaises(ValueError):
                    design.verify_source()

    def test_refresh(self):
        xml = '<frame id="1:1" name="page"><text id="1:2" name="500"/></frame>'
        with tempfile.TemporaryDirectory() as tmp, patch.object(design, "fetch") as fetch:
            root = Path(tmp)
            with patch.object(design, "CACHE", root):
                fetch.return_value = [("1:1", xml, None)]
                design.sync(["1:1"])
                doc = root / "DESIGN.md"
                before = doc.stat().st_mtime_ns
                design.sync(["1:1"])
                self.assertEqual(before, doc.stat().st_mtime_ns)
                fetch.return_value = [("1:1", xml.replace("500", "200"), None)]
                design.sync(["1:1"])
                self.assertIn("200", (root / "1-1.md.diff").read_text())
                fetch.return_value = [("1:1", "incomplete", None)]
                with self.assertRaises(ValueError):
                    design.sync(["1:1"])
                self.assertIn("200", doc.read_text())


if __name__ == "__main__":
    unittest.main()
