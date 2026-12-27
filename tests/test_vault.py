import os
import tempfile
import threading
import unittest
from pathlib import Path

from vault import Vault

OLD = "# 标题\n旧内容\n"
NEW = "# 标题\n新内容\n"
LEGAL = "Notes/a.md"


class VaultTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.root = self.tmp / "vault"
        self.backup = self.tmp / "backup"
        (self.root / "Notes").mkdir(parents=True)
        self.backup.mkdir(parents=True)
        self.vault = Vault(self.root, self.backup, ("Notes","Alias"))
        self.target = self.root / "Notes" / "a.md"
        self.target.write_text(OLD, encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def test_read_and_normal_apply_with_backup(self):
        self.assertEqual(self.vault.read(LEGAL), OLD)

        self.vault.apply(LEGAL, OLD, NEW)

        self.assertEqual(self.target.read_text(encoding="utf-8"), NEW)
        self.assertEqual(self.vault.read(LEGAL), NEW)
        backups = [p for p in self.backup.rglob("*") if p.is_file()]
        self.assertTrue(
            any(p.read_text(encoding="utf-8", errors="ignore") == OLD for p in backups),
            "成功写入后应在备份目录保留旧内容",
        )

    def test_apply_rejects_stale_old_text(self):
        with self.assertRaises(Exception):
            self.vault.apply(LEGAL, "不是当前全文", NEW)
        self.assertEqual(self.target.read_text(encoding="utf-8"), OLD)

    def test_path_traversal_rejected(self):
        outside = self.tmp / "evil.md"
        cases = [
            "../evil.md",
            "Notes/../../evil.md",
            "Notes/sub/../../../evil.md",
            str(outside),
        ]
        for path in cases:
            with self.subTest(path=path):
                with self.assertRaises(Exception):
                    self.vault.apply(path, OLD, "hacked")
                with self.assertRaises(Exception):
                    self.vault.read(path)
        self.assertFalse(outside.exists())
        self.assertEqual(self.target.read_text(encoding="utf-8"), OLD)

    def test_non_markdown_rejected(self):
        for path in ["Notes/a.txt", "Notes/plain", "Notes/a.md.bak"]:
            with self.subTest(path=path):
                with self.assertRaises(Exception):
                    self.vault.apply(path, OLD, "hacked")
                with self.assertRaises(Exception):
                    self.vault.read(path)
                self.assertFalse((self.root / path).exists())

    def test_symlink_rejected(self):
        outside = self.tmp / "outside.md"
        outside.write_text("outside", encoding="utf-8")
        link = self.root / "Notes" / "link.md"
        try:
            os.symlink(outside, link)
        except (OSError, NotImplementedError):
            self.skipTest("当前文件系统不支持创建符号链接")

        with self.assertRaises(Exception):
            self.vault.apply("Notes/link.md", "outside", "hacked")
        with self.assertRaises(Exception):
            self.vault.read("Notes/link.md")
        self.assertEqual(outside.read_text(encoding="utf-8"), "outside")

        outside_dir = self.tmp / "outside_dir"
        outside_dir.mkdir()
        (outside_dir / "x.md").write_text("outside", encoding="utf-8")
        dir_link = self.root / "Alias"
        try:
            os.symlink(outside_dir, dir_link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("当前文件系统不支持创建目录符号链接")

        with self.assertRaises(Exception):
            self.vault.apply("Alias/x.md", "outside", "hacked")
        self.assertEqual((outside_dir / "x.md").read_text(encoding="utf-8"), "outside")

    def test_hardlink_rejected(self):
        outside = self.tmp / "outside.md"
        outside.write_text("shared", encoding="utf-8")
        link = self.root / "Notes" / "hard.md"
        try:
            os.link(outside, link)
        except (OSError, NotImplementedError):
            self.skipTest("当前文件系统不支持创建硬链接")
        self.assertGreater(os.stat(link).st_nlink, 1)

        with self.assertRaises(Exception):
            self.vault.apply("Notes/hard.md", "shared", "hacked")
        self.assertEqual(outside.read_text(encoding="utf-8"), "shared")
        self.assertEqual(link.read_text(encoding="utf-8"), "shared")

    def test_concurrent_apply_only_one_wins(self):
        workers = 8
        barrier = threading.Barrier(workers)
        results = [None] * workers
        payloads = [f"{NEW}\n# writer-{i}\n" for i in range(workers)]

        def run(i):
            vault = Vault(self.root, self.backup, ("Notes","Alias"))
            barrier.wait()
            try:
                vault.apply(LEGAL, OLD, payloads[i])
                results[i] = True
            except Exception:
                results[i] = False

        threads = [threading.Thread(target=run, args=(i,)) for i in range(workers)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        self.assertFalse(any(t.is_alive() for t in threads))
        self.assertEqual(results.count(True), 1, "并发 CAS 应恰好一个成功")
        final = self.target.read_text(encoding="utf-8")
        self.assertIn(final, payloads)
        self.assertEqual(self.vault.read(LEGAL), final)


if __name__ == "__main__":
    unittest.main()
