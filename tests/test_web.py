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
        # 必須真的用 addEventListener 註冊 voiceschanged（不只是字串出現在註解裡）
        self.assertRegex(self.speech, r"""\.addEventListener\(\s*["']voiceschanged["']\s*,\s*pickVoice\s*\)""")
        self.assertRegex(self.speech, r"\.onvoiceschanged\s*=\s*pickVoice")  # 舊版後備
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


class MobileUiTest(unittest.TestCase):
    """AC3：狀態列固定底部、無法儲存提示保留、localStorage 防呆；AC2 F5：複習遮罩。"""

    @classmethod
    def setUpClass(cls):
        cls.css = read(os.path.join(ROOT, "css", "style.css"))
        cls.app = read(os.path.join(ROOT, "js", "app.js"))

    def rule(self, selector):
        m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", self.css)
        self.assertIsNotNone(m, selector)
        return m.group(1)

    def test_status_fixed_bottom(self):
        r = self.rule(".status")
        self.assertIn("position: fixed", r)
        self.assertIn("bottom: 0", r)
        self.assertIn("safe-area-inset-bottom", r)
        self.assertIn("display: none", self.rule(".status:empty"))
        # 頁面底部留白，最後的按鈕不被狀態列擋住
        self.assertRegex(self.rule(".wrap"), r"padding: 12px 12px (\d{3})px")
        for name in ("index.html", "lesson.html"):
            self.assertIn('id="status" class="status" role="status"', read(os.path.join(ROOT, name)))

    def test_save_warning_sticky(self):
        self.assertIn("saveFailed = true", self.app)
        m = re.search(r"function showStatus\(msg\) \{(.*?)\n  \}", self.app, re.S)
        self.assertIn("if (saveFailed) { parts.push(SAVE_WARN); }", m.group(1))
        self.assertIn('ok ? "做得好', self.app)

    def test_storage_guard(self):
        self.assertIn("function normalizeProgress(p)", self.app)
        self.assertIn("isPlainObject(p.done)", self.app)
        self.assertIn("isPlainObject(p.shadow)", self.app)
        load = self.app[self.app.index("function loadProgress()"):self.app.index("function saveProgress(")]
        self.assertEqual(load.count("try {"), 2, "取值與 JSON 解析都要包 try")

    def test_listen_mask_toggle(self):
        # F2：聽懂段也能遮住英文，按鈕文字與 Issue 做法一致
        self.assertIn('el("button", "mask-toggle", "遮住英文")', self.app)
        self.assertIn('"顯示英文" : "遮住英文"', self.app)
        self.assertIn("listenRows.push(r)", self.app)

    def seg_block(self, seg_type, next_type):
        start = self.app.index('if (seg.type === "%s") {' % seg_type)
        end = self.app.index('} else if (seg.type === "%s")' % next_type, start)
        return self.app[start:end]

    def test_listen_mask_button_appended(self):
        # T20261215-03 F1：聽懂段建立的 mask-toggle 按鈕要 appendChild 到該段（沒有 Node.js 也能抓到漏掉）
        block = self.seg_block("listen", "phonics")
        m = re.search(r'var (\w+) = el\("button", "mask-toggle"', block)
        self.assertIsNotNone(m, "聽懂段要建立 mask-toggle 按鈕")
        name = m.group(1)
        self.assertRegex(block, r"\bsec\.appendChild\(%s\)" % re.escape(name),
                         "聽懂段的 mask-toggle 按鈕沒有加到該段")
        self.assertLess(block.index("sec.appendChild(%s)" % name), block.index("seg.sentence_ids.forEach"),
                        "遮罩按鈕要放在句子前面")

    def test_finish_toggle_when_save_fails(self):
        # T20261215-03 F3：儲存失敗時以記憶體狀態切換，並說明這次沒有保存；儲存正常時仍以讀回的值為準
        start = self.app.index('fin.addEventListener("click"')
        h = self.app[start:self.app.index("main.appendChild(fin)", start)]
        self.assertIn("var base = saveFailed ? finDone : !!cur.done[String(no)];", h)
        self.assertIn("finDone = !base;", h)
        self.assertIn("cur.done[String(no)] = finDone;", h)
        self.assertIn("這課已完成（這次沒有保存，再按一次取消）", h)
        self.assertIn("完成本課（已取消，這次沒有保存）", h)
        self.assertIn("已取消完成，這次沒有保存。", h)
        self.assertIn("這次沒有保存，記得回管家", h)

    def test_review_masked(self):
        self.assertIn("itemRow(items[id], true)", self.app)
        self.assertIn('"顯示英文"', self.app)
        r = self.rule(".en.masked")
        self.assertIn("color: transparent", r)


class ReadmeTest(unittest.TestCase):
    """AC4：學習者使用說明，不含個資（個資另由 test_privacy 掃描）。"""

    def test_learner_guide(self):
        t = read(os.path.join(ROOT, "README.md"))
        self.assertIn("學習者使用說明", t)
        # F4：入口改成從每日任務 Issue 的課程連結進入，不放佔位網址
        self.assertIn("從管家每日任務 Issue 裡的「課程連結」進入", t)
        self.assertNotIn("github.io", t)
        self.assertNotIn("（GitHub 帳號）", t)
        self.assertNotIn("入口網址", t)
        guide = t[t.index("學習者使用說明"):t.index("給維護者")]
        self.assertNotRegex(guide, r"https?://")
        self.assertIn("課程連結進入，點「回課表」", guide)
        self.assertIn("靜音開關", t)
        self.assertIn("加入主畫面", t)
        self.assertIn("Close", t)
        self.assertIn("Issue", t)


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
