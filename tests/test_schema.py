# -*- coding: utf-8 -*-
"""AC1、AC2：課程 JSON 結構測試。"""
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data", "lessons.json")

SEG_ORDER = ["listen", "phonics", "review", "shadow"]
SEG_L = {"listen": "L1", "phonics": "L2", "review": "L3", "shadow": "L5"}
ALLOWED_L = {"L1", "L2", "L3", "L4", "L5"}


def load():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


class SchemaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load()
        cls.lessons = cls.data["lessons"]

    def test_top_level(self):
        for k in ("schema_version", "sources", "scenarios", "lessons", "self_authored"):
            self.assertIn(k, self.data)
        self.assertEqual(self.data["schema_version"], 1)
        self.assertEqual(set(self.data["sources"]), ALLOWED_L)

    def test_24_lessons_4_weeks_6_days(self):
        self.assertEqual(len(self.lessons), 24)
        self.assertEqual([l["no"] for l in self.lessons], list(range(1, 25)))
        for l in self.lessons:
            self.assertEqual(l["week"], (l["no"] - 1) // 6 + 1)
            self.assertEqual(l["day"], (l["no"] - 1) % 6 + 1)
            self.assertEqual(l["id"], "W%dD%d" % (l["week"], l["day"]))

    def test_fields(self):
        need = ("no", "id", "week", "day", "scenario", "title_zh", "minutes", "words", "sentences", "segments")
        for l in self.lessons:
            for k in need:
                self.assertIn(k, l, "第 %s 課缺 %s" % (l.get("no"), k))
            self.assertTrue(l["title_zh"])
            self.assertGreaterEqual(len(l["words"]), 4)
            self.assertGreaterEqual(len(l["sentences"]), 3)
            for it in l["words"] + l["sentences"]:
                for k in ("id", "en", "zh"):
                    self.assertTrue(it.get(k), "第 %d 課項目缺 %s" % (l["no"], k))

    def test_segments_order_and_minutes(self):
        for l in self.lessons:
            segs = l["segments"]
            self.assertEqual([s["type"] for s in segs], SEG_ORDER, "第 %d 課四段順序" % l["no"])
            total = sum(s["minutes"] for s in segs)
            self.assertEqual(total, l["minutes"])
            self.assertTrue(13 <= total <= 17, "約 15 分鐘")
            for s in segs:
                self.assertEqual(s["L"], SEG_L[s["type"]])
                self.assertIn(s["L"], ALLOWED_L)
                self.assertTrue(s.get("how_zh"))

    def phonics(self, no):
        return [s for s in self.lessons[no - 1]["segments"] if s["type"] == "phonics"][0]

    def test_american_pronunciation_hints(self):
        # F3：short o 美式是不圓唇的 /ɑ/；tube 美式唸 /tuːb/（沒有 y 音）
        o = self.phonics(4)
        self.assertEqual(o["pattern"], "short o /ɑ/")
        self.assertIn("不要圓", o["hint_zh"])
        self.assertNotIn("成圓", o["hint_zh"])
        u = self.phonics(16)
        self.assertIn("/uː/", u["pattern"])
        self.assertIn("tube /tuːb/", u["hint_zh"])
        self.assertIn("美式", u["hint_zh"])
        for s in self.lessons:
            ph = [x for x in s["segments"] if x["type"] == "phonics"][0]
            self.assertNotIn("/tjuːb/", ph["hint_zh"])

    def test_listen_how_mentions_mask(self):
        for l in self.lessons:
            ls = [s for s in l["segments"] if s["type"] == "listen"][0]
            self.assertIn("「遮住英文」", ls["how_zh"], l["no"])
            self.assertIn("「顯示英文」", ls["how_zh"], l["no"])

    def test_review_direction_consistent(self):
        # F5：所有課（含第 1 課）都是「看中文、說英文」，英文先遮住
        for l in self.lessons:
            rv = [s for s in l["segments"] if s["type"] == "review"][0]
            self.assertIn("看中文試著說出英文", rv["how_zh"], l["no"])
            self.assertIn("顯示英文", rv["how_zh"], l["no"])
            self.assertNotIn("蓋住中文", rv["how_zh"], l["no"])

    def test_l1_l2_notes(self):
        self.assertIn("有爭議", self.data["sources"]["L1"]["note"])
        self.assertIn("母語兒童", self.data["sources"]["L2"]["note"])
        for l in self.lessons:
            seg = {s["type"]: s for s in l["segments"]}
            self.assertIn("有爭議", seg["listen"]["note"])
            self.assertIn("母語兒童", seg["phonics"]["note"])

    def test_only_l1_to_l5_anywhere(self):
        import re
        text = json.dumps(self.data, ensure_ascii=False)
        found = set(re.findall(r'"L": "([^"]+)"', text))
        self.assertTrue(found)
        self.assertTrue(found <= ALLOWED_L, found)

    def test_ids_unique_and_refs_exist(self):
        ids = []
        for l in self.lessons:
            ids += [w["id"] for w in l["words"]] + [s["id"] for s in l["sentences"]]
        self.assertEqual(len(ids), len(set(ids)), "單字與句子 id 不可重複")
        known = set(ids)
        no_of = {}
        for l in self.lessons:
            for it in l["words"] + l["sentences"]:
                no_of[it["id"]] = l["no"]
        for l in self.lessons:
            seg = {s["type"]: s for s in l["segments"]}
            for key in ("sentence_ids", "word_ids"):
                for i in seg["listen"].get(key, []):
                    self.assertIn(i, known)
            for i in seg["shadow"]["sentence_ids"]:
                self.assertEqual(no_of[i], l["no"], "跟讀用本課句子")
            rv = seg["review"]
            self.assertTrue(rv["item_ids"])
            for i in rv["item_ids"]:
                self.assertIn(i, known)
                self.assertIn(no_of[i], rv["from_lessons"])
                self.assertLessEqual(no_of[i], l["no"], "複習只能來自已學過的課")
            if l["no"] > 1:
                self.assertTrue(all(p < l["no"] for p in rv["from_lessons"]))

    def test_scenarios_10_7_7_mixed_weekly(self):
        count = {}
        for l in self.lessons:
            count[l["scenario"]] = count.get(l["scenario"], 0) + 1
        self.assertEqual(count, {"travel": 10, "emergency": 7, "social": 7})
        for w in range(1, 5):
            scen = {l["scenario"] for l in self.lessons if l["week"] == w}
            self.assertEqual(scen, {"travel", "emergency", "social"}, "第 %d 週三情境混合" % w)

    def test_no_duplicate_sentence_text(self):
        texts = [s["en"].lower() for l in self.lessons for s in l["sentences"]]
        self.assertEqual(len(texts), len(set(texts)))


if __name__ == "__main__":
    unittest.main()
