# -*- coding: utf-8 -*-
"""網頁行為測試：有 Node.js 時以假 DOM 實際執行 speech.js 與 app.js；沒有 Node.js 時略過。

涵蓋 AC2 F5（複習遮罩）、AC3（狀態不被蓋掉、localStorage 壞資料、voiceschanged）、AC4（iPhone 發音規則）。
"""
import json
import os
import shutil
import subprocess
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NODE = shutil.which("node")


@unittest.skipUnless(NODE, "沒有 Node.js，略過網頁行為測試（靜態測試仍會執行）")
class JsBehaviorTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        r = subprocess.run([NODE, os.path.join(HERE, "js_harness.js"), ROOT],
                           capture_output=True, text=True, encoding="utf-8", timeout=120)
        if r.returncode != 0:
            raise AssertionError("harness 失敗：%s" % r.stderr[-2000:])
        cls.out = json.loads(r.stdout)
        if "fatal" in cls.out:
            raise AssertionError(cls.out["fatal"])

    def test_index_lists_24(self):
        self.assertEqual(self.out["indexLinks"], 24)

    def test_every_lesson_renders_and_speaks_en_us(self):
        self.assertEqual(len(self.out["lessons"]), 24)
        for l in self.out["lessons"]:
            self.assertEqual(l["segs"], 4, l["no"])
            self.assertEqual(l["spoken"], [{"text": l["spoken"][0]["text"], "lang": "en-US", "voice": "en_US"}])
            self.assertGreater(l["masked"], 0, "第 %d 課複習段要遮英文" % l["no"])
            self.assertEqual(l["masked"], l["reveals"])

    def test_reveal_unmasks_without_speaking(self):
        r = self.out["reveal"]
        self.assertEqual(r["before"], "en masked")
        self.assertEqual(r["after"], "en")
        self.assertTrue(r["disabled"])
        self.assertEqual(r["spoken"], 0)

    def test_listen_mask_toggle(self):
        m = self.out["listenMask"]
        self.assertEqual(m["total"], 10)  # 4 句＋6 個單字
        self.assertEqual(m["before"], 0, "聽懂段預設不遮（先聽懂）")
        self.assertEqual(m["hidden"], 10)
        self.assertEqual(m["label1"], "顯示英文")
        self.assertEqual(m["after"], 0)
        self.assertEqual(m["label2"], "遮住英文")
        self.assertEqual(m["spoken"], 0)

    def test_voiceschanged_via_add_event_listener(self):
        self.assertEqual(self.out["voicesListenerCount"], 1)
        self.assertEqual(self.out["voicesAfterChange"][0]["voice"], "en-US")

    def test_no_english_voice_and_unsupported(self):
        self.assertIn("沒有英文語音", self.out["noEnglish"]["status"])
        self.assertEqual(self.out["noEnglish"]["spoken"], 0)
        self.assertIn("不支援發音", self.out["unsupported"])

    def test_corrupt_storage_does_not_crash(self):
        self.assertEqual(len(self.out["corrupt"]), 7)
        for c in self.out["corrupt"]:
            self.assertNotIn("error", c, c)
            self.assertEqual(c["segs"], 4, c)
            saved = json.loads(c["saved"])
            self.assertIsInstance(saved["done"], dict)
            self.assertIsInstance(saved["shadow"], dict)
            self.assertTrue(saved["done"]["2"])
        self.assertEqual(self.out["storageThrows"], {"segs": 4, "indexLinks": 24})

    def test_save_failure_warning_not_overwritten(self):
        s = self.out["saveFail"]
        self.assertIn("無法儲存進度", s["afterFinish"])
        self.assertNotIn("做得好", s["afterFinish"])
        self.assertIn("無法儲存進度", s["afterPlay"])

    def test_save_ok_shows_praise(self):
        self.assertIn("做得好", self.out["saveOk"])
        self.assertNotIn("無法儲存", self.out["saveOk"])

    def test_finish_toggles_twice_when_save_fails(self):
        # T20261215-03 F3：儲存失敗時按兩次，已完成 → 未完成，且按鈕與狀態列說明這次沒有保存
        for case in ("setFails", "storageThrows"):
            first, second = self.out["finishToggle"][case]
            self.assertEqual(first["label"], "這課已完成（這次沒有保存，再按一次取消）", case)
            self.assertIn("這次沒有保存", first["status"], case)
            self.assertIn("無法儲存進度", first["status"], case)
            self.assertNotIn("做得好", first["status"], case)
            self.assertEqual(second["label"], "完成本課（已取消，這次沒有保存）", case)
            self.assertIn("已取消完成，這次沒有保存。", second["status"], case)
            self.assertIn("無法儲存進度", second["status"], case)
            self.assertIsNone(first["saved"], case)
            self.assertIsNone(second["saved"], case)

    def test_finish_toggles_twice_when_save_ok(self):
        # 儲存正常時行為不變
        first, second = self.out["finishToggle"]["ok"]
        self.assertEqual(first["label"], "這課已完成（再按一次取消）")
        self.assertIn("做得好", first["status"])
        self.assertTrue(json.loads(first["saved"])["done"]["6"])
        self.assertEqual(second["label"], "完成本課")
        self.assertEqual(second["status"], "")
        self.assertFalse(json.loads(second["saved"])["done"]["6"])


if __name__ == "__main__":
    unittest.main()
