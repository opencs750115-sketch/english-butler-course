# -*- coding: utf-8 -*-
"""AC3、AC4、AC6：純 HTML/CSS/JS、無外部載入、手機版面、iPhone Safari 發音規則。"""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def web_files():
    out = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "tests", "__pycache__")]
        for f in files:
            if f.endswith((".html", ".css", ".js", ".json")):
                out.append(os.path.join(base, f))
    return out


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class NoExternalTest(unittest.TestCase):
    def test_no_external_urls_in_web_files(self):
        files = web_files()
        self.assertGreaterEqual(len(files), 5)
        bad = re.compile(r"(https?:)?//[a-z0-9.-]+\.[a-z]{2,}", re.I)
        for p in files:
            text = read(p)
            self.assertIsNone(bad.search(text), "外部網址：%s" % p)
            self.assertNotIn("@import", text, p)

    def test_no_tracking_or_cdn_keywords(self):
        words = ("googletagmanager", "google-analytics", "gtag(", "cdn.", "unpkg", "jsdelivr", "facebook", "hotjar")
        for p in web_files():
            text = read(p).lower()
            for w in words:
                self.assertNotIn(w, text, "%s 有 %s" % (p, w))

    def test_scripts_and_links_are_local(self):
        for name in ("index.html", "lesson.html"):
            html = read(os.path.join(ROOT, name))
            for src in re.findall(r'<script[^>]*src="([^"]+)"', html):
                self.assertTrue(src.startswith("js/"), src)
                self.assertTrue(os.path.exists(os.path.join(ROOT, src)), src)
            for href in re.findall(r'<link[^>]*href="([^"]+)"', html):
                self.assertTrue(href.startswith("css/"), href)
            self.assertNotIn("<img", html, "不用外部圖片")
            self.assertNotIn("<iframe", html)

    def test_no_build_files(self):
        names = ("package.json", "package-lock.json", "webpack.config.js", "vite.config.js",
                 "tsconfig.json", "node_modules", "dist", "build", "Gemfile", "_config.yml")
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d != ".git"]
            for n in names:
                self.assertNotIn(n, files + dirs, "建置檔：%s" % os.path.join(base, n))
            for f in files:
                self.assertFalse(f.endswith((".ts", ".scss", ".min.js", ".map", ".png", ".jpg", ".jpeg", ".gif", ".webp")), f)


class MobileTest(unittest.TestCase):
    def test_viewport(self):
        for name in ("index.html", "lesson.html"):
            html = read(os.path.join(ROOT, name))
            self.assertRegex(html, r'<meta name="viewport" content="width=device-width, initial-scale=1">')

    def test_no_fixed_width_over_375(self):
        css = read(os.path.join(ROOT, "css", "style.css"))
        for prop, val in re.findall(r"(?<![-\w])(width|min-width)\s*:\s*(\d+)px", css):
            self.assertLessEqual(int(val), 375, "%s: %spx 會超出 375px 螢幕" % (prop, val))
        self.assertIn("box-sizing: border-box", css)
        self.assertIn("max-width: 640px", css)


class SpeechTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.speech = read(os.path.join(ROOT, "js", "speech.js"))
        cls.app = read(os.path.join(ROOT, "js", "app.js"))

    def test_waits_voiceschanged_and_prefers_en_us(self):
        self.assertIn("voiceschanged", self.speech)
        self.assertIn('"en-us"', self.speech)
        self.assertIn('u.lang = "en-US"', self.speech)
        self.assertIn('indexOf("en") === 0', self.speech)

    def test_cancel_before_speak_and_keep_reference(self):
        body = self.speech[self.speech.index("function say("):]
        self.assertLess(body.index("synth.cancel()"), body.index("synth.speak(u)"))
        self.assertIn("current = u", body)

    def test_speak_only_in_say(self):
        self.assertEqual(self.speech.count(".speak("), 1)
        for p in web_files():
            if not p.endswith("speech.js"):
                self.assertNotIn(".speak(", read(p), p)

    def test_say_only_from_click_handler(self):
        self.assertEqual(self.app.count("Speech.say("), 1)
        m = re.search(r"function onClick\(ev\) \{(.*?)\n  \}", self.app, re.S)
        self.assertIsNotNone(m)
        self.assertIn("Speech.say(", m.group(1))
        self.assertIn('document.addEventListener("click", onClick)', self.app)
        self.assertNotIn("setTimeout", m.group(1))
        self.assertNotIn("await", m.group(1))

    def test_unsupported_or_no_voice_shows_text(self):
        self.assertIn("不支援發音", self.speech)
        self.assertIn("沒有英文語音", self.speech)
        self.assertIn("catch (e)", self.speech)

    def test_no_speech_recognition(self):
        for p in web_files():
            self.assertNotIn("SpeechRecognition", read(p), p)

    def test_shadow_is_self_check(self):
        self.assertIn('cb.type = "checkbox"', self.app)

    def test_progress_only_localstorage_no_upload(self):
        self.assertIn("localStorage", self.app)
        all_js = self.app + self.speech
        for w in ("XMLHttpRequest", "sendBeacon", "WebSocket", "method:", "POST", "document.cookie", "indexedDB"):
            self.assertNotIn(w, all_js, w)
        self.assertEqual(re.findall(r"fetch\(([^)]*)\)", all_js), ['"data/lessons.json"'])


class SelfAuthoredTest(unittest.TestCase):
    def test_statement_present(self):
        src = read(os.path.join(ROOT, "SOURCES.md"))
        self.assertIn("自編聲明", src)
        self.assertIn("全部由本專案自行編寫", src)
        for n in ("L1", "L2", "L3", "L4", "L5"):
            self.assertIn(n, src)
        self.assertIn("有爭議", src)
        self.assertIn("母語兒童", src)


if __name__ == "__main__":
    unittest.main()
