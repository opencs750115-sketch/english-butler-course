# -*- coding: utf-8 -*-
"""AC5：公開課程庫零個資。

禁用的姓名與帳號以 SHA-256 雜湊比對，測試檔本身不寫出原字。
"""
import hashlib
import os
import re
import shutil
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FORBIDDEN_HASHES = {
    "73ecb4b9d82c620a68d517119881d21eaaf808307da44ea47836893e551f9d51",
    "32faf69054ab8903e1e177302991a13f1942e60a7679086549ea73bc26fdafcd",
    "fec63fc39c6b6ba5e32d833a789148d1d303f7aae391fc380873a9737b0819d6",
}

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
TOKEN = re.compile(r"(ghp_|gho_|ghu_|ghs_|ghr_|github_pat_)[A-Za-z0-9_]{10,}|AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,}")


def text_files():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for f in files:
            p = os.path.join(base, f)
            if os.path.abspath(p) == os.path.abspath(__file__):
                continue
            yield p


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


class PrivacyTest(unittest.TestCase):
    def test_no_email_token_or_private_url(self):
        for p in text_files():
            t = read(p)
            self.assertIsNone(EMAIL.search(t), "Email：%s" % p)
            self.assertIsNone(TOKEN.search(t), "權杖格式：%s" % p)
            self.assertNotIn("github.com", t.lower(), "不可放版本庫網址：%s" % p)

    def test_no_forbidden_names(self):
        for p in text_files():
            words = set(re.findall(r"[A-Za-z0-9_-]+", read(p).lower()))
            for w in words:
                h = hashlib.sha256(w.encode("utf-8")).hexdigest()
                self.assertNotIn(h, FORBIDDEN_HASHES, "個人姓名或帳號出現在 %s" % p)

    def test_no_progress_or_checkin_files(self):
        for p in text_files():
            name = os.path.basename(p).lower()
            for w in ("progress", "checkin", "streak", ".env", ".token", "secret"):
                self.assertNotIn(w, name, "課程庫不可放進度或打卡檔：%s" % p)

    def test_commit_author_noreply(self):
        git = shutil.which("git")
        if not git or not os.path.isdir(os.path.join(ROOT, ".git")):
            self.skipTest("沒有 git")
        r = subprocess.run([git, "-C", ROOT, "log", "--format=%ae%n%ce"],
                           capture_output=True, text=True)
        if r.returncode != 0:
            self.skipTest("尚無 commit")
        for mail in filter(None, r.stdout.split()):
            self.assertTrue(mail.endswith("@users.noreply.github.com"), "commit email 必須是 noreply")


if __name__ == "__main__":
    unittest.main()
