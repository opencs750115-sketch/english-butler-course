/* 課程畫面。資料來源只有 data/lessons.json（同站相對路徑，只讀）。
 * 本機進度只存在這台裝置的 localStorage，不上傳任何地方。
 */
(function () {
  "use strict";

  var STORE_KEY = "eb.v1.progress";
  var SEG_NAME = { listen: "聽懂", phonics: "發音", review: "複習", shadow: "跟讀" };

  function $(id) { return document.getElementById(id); }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) { e.className = cls; }
    if (text !== undefined && text !== null) { e.textContent = text; }
    return e;
  }

  /* ---------- 本機進度（localStorage，失敗或資料壞掉時不當機） ---------- */
  var SAVE_WARN = "這個瀏覽器無法儲存進度（可能是私密瀏覽），練習不受影響，但重新整理後勾選會消失。";
  var saveFailed = false;

  function isPlainObject(v) {
    return !!v && typeof v === "object" && !Array.isArray(v);
  }

  /* 只接受 {done: {}, shadow: {}}；缺欄位、型別不對、JSON 壞掉都改用空的欄位 */
  function normalizeProgress(p) {
    var out = { done: {}, shadow: {} };
    if (isPlainObject(p)) {
      if (isPlainObject(p.done)) { out.done = p.done; }
      if (isPlainObject(p.shadow)) { out.shadow = p.shadow; }
    }
    return out;
  }

  function loadProgress() {
    var raw = null;
    try {
      raw = window.localStorage.getItem(STORE_KEY);
    } catch (e) { return normalizeProgress(null); }
    try {
      return normalizeProgress(raw ? JSON.parse(raw) : null);
    } catch (e2) {
      return normalizeProgress(null);
    }
  }

  function saveProgress(p) {
    try {
      window.localStorage.setItem(STORE_KEY, JSON.stringify(normalizeProgress(p)));
      return true;
    } catch (e) {
      saveFailed = true;
      showStatus("");
      return false;
    }
  }

  /* 狀態列固定在畫面底部；無法儲存的提示一旦出現就一直保留，不會被其他訊息蓋掉 */
  function showStatus(msg) {
    var s = $("status");
    if (!s) { return; }
    var parts = [];
    if (saveFailed) { parts.push(SAVE_WARN); }
    if (msg) { parts.push(msg); }
    s.textContent = parts.join("\n");
  }

  /* ---------- 點按事件：唯一呼叫發音的地方 ---------- */
  function onClick(ev) {
    var t = ev.target;
    while (t && t !== document && !(t.getAttribute && (t.getAttribute("data-say") !== null))) {
      t = t.parentNode;
    }
    if (!t || t === document) { return; }
    var r = window.Speech.say(t.getAttribute("data-say"));
    showStatus(r.msg);
  }

  function sayButton(text) {
    var b = el("button", "say", "播放");
    b.type = "button";
    b.setAttribute("data-say", text);
    b.setAttribute("aria-label", "播放：" + text);
    return b;
  }

  function itemRow(item, masked) {
    var row = el("div", "item");
    var txt = el("div", "txt");
    var en = el("div", masked ? "en masked" : "en", item.en);
    if (masked) { en.setAttribute("aria-hidden", "true"); }
    txt.appendChild(en);
    txt.appendChild(el("div", "zh", item.zh));
    row.appendChild(txt);
    row.enEl = en;
    if (masked) {
      var show = el("button", "reveal", "顯示英文");
      show.type = "button";
      show.addEventListener("click", function () {
        en.className = "en";
        en.removeAttribute("aria-hidden");
        show.disabled = true;
      });
      row.appendChild(show);
    }
    row.appendChild(sayButton(item.en));
    return row;
  }

  function indexItems(data) {
    var map = {};
    data.lessons.forEach(function (l) {
      l.words.forEach(function (w) { map[w.id] = w; });
      l.sentences.forEach(function (s) { map[s.id] = s; });
    });
    return map;
  }

  /* ---------- 課表頁 ---------- */
  function renderIndex(data) {
    var p = loadProgress();
    var box = $("lessons");
    box.textContent = "";
    var week = 0;
    data.lessons.forEach(function (l) {
      if (l.week !== week) {
        week = l.week;
        box.appendChild(el("h2", "week", "第 " + week + " 週"));
      }
      var a = el("a", "lesson-link");
      a.href = "lesson.html?no=" + l.no;
      var mark = p.done[String(l.no)] ? "已完成 " : "";
      a.appendChild(el("span", "no", "第 " + l.no + " 課"));
      a.appendChild(el("span", "title", l.title_zh));
      a.appendChild(el("span", "tag " + l.scenario, data.scenarios[l.scenario]));
      if (mark) { a.appendChild(el("span", "done", mark)); }
      box.appendChild(a);
    });
  }

  /* ---------- 單課頁 ---------- */
  function renderLesson(data, no) {
    var lesson = null;
    data.lessons.forEach(function (l) { if (l.no === no) { lesson = l; } });
    var main = $("lesson");
    main.textContent = "";
    if (!lesson) {
      main.appendChild(el("p", "warn", "找不到這一課，請回課表重新選擇。"));
      return;
    }
    var items = indexItems(data);
    var p = loadProgress();
    document.title = "第 " + lesson.no + " 課 " + lesson.title_zh;
    main.appendChild(el("h1", null, "第 " + lesson.no + " 課 " + lesson.title_zh));
    main.appendChild(el("p", "meta", data.scenarios[lesson.scenario] + "｜約 " + lesson.minutes + " 分鐘｜聽懂 → 發音 → 複習 → 跟讀"));

    lesson.segments.forEach(function (seg, i) {
      var sec = el("section", "seg");
      sec.appendChild(el("h2", null, (i + 1) + ". " + SEG_NAME[seg.type] + "（" + seg.L + "，約 " + seg.minutes + " 分鐘）"));
      if (seg.note) { sec.appendChild(el("p", "note", "教學依據 " + seg.L + "：" + seg.note)); }
      sec.appendChild(el("p", "how", seg.how_zh));
      if (seg.type === "listen") {
        sec.appendChild(el("p", "scene", "情境：" + seg.scene_zh));
        var listenRows = [];
        var maskBtn = el("button", "mask-toggle", "遮住英文");
        maskBtn.type = "button";
        maskBtn.setAttribute("aria-pressed", "false");
        maskBtn.addEventListener("click", function () {
          var hide = maskBtn.getAttribute("aria-pressed") !== "true";
          listenRows.forEach(function (r) {
            r.enEl.className = hide ? "en masked" : "en";
            if (hide) { r.enEl.setAttribute("aria-hidden", "true"); } else { r.enEl.removeAttribute("aria-hidden"); }
          });
          maskBtn.setAttribute("aria-pressed", hide ? "true" : "false");
          maskBtn.textContent = hide ? "顯示英文" : "遮住英文";
        });
        sec.appendChild(maskBtn);
        seg.sentence_ids.forEach(function (id) { var r = itemRow(items[id]); listenRows.push(r); sec.appendChild(r); });
        sec.appendChild(el("h3", null, "今天的單字"));
        seg.word_ids.forEach(function (id) { var r = itemRow(items[id]); listenRows.push(r); sec.appendChild(r); });
      } else if (seg.type === "phonics") {
        sec.appendChild(el("p", "pattern", seg.pattern + "：" + seg.hint_zh));
        seg.examples.forEach(function (w) { sec.appendChild(itemRow({ en: w, zh: "" })); });
      } else if (seg.type === "review") {
        sec.appendChild(el("p", "from", "來自第 " + seg.from_lessons.join("、") + " 課"));
        seg.item_ids.forEach(function (id) { sec.appendChild(itemRow(items[id], true)); });
      } else if (seg.type === "shadow") {
        seg.sentence_ids.forEach(function (id) {
          var key = lesson.no + ":" + id;
          var row = itemRow(items[id]);
          var lab = el("label", "check");
          var cb = document.createElement("input");
          cb.type = "checkbox";
          cb.checked = !!p.shadow[key];
          cb.addEventListener("change", function () {
            var cur = loadProgress();
            cur.shadow[key] = cb.checked;
            saveProgress(cur);
          });
          lab.appendChild(cb);
          lab.appendChild(document.createTextNode(" 我跟讀完了"));
          row.appendChild(lab);
          sec.appendChild(row);
        });
      }
      main.appendChild(sec);
    });

    /* 完成狀態另存在記憶體 finDone：儲存失敗時 loadProgress() 讀不回剛才的切換，
     * 若仍以讀回的值切換，會一直顯示「已完成」而無法取消。儲存正常時仍以讀回的值為準（行為不變）。 */
    var finDone = !!p.done[String(no)];
    var fin = el("button", "finish", finDone ? "這課已完成（再按一次取消）" : "完成本課");
    fin.type = "button";
    fin.addEventListener("click", function () {
      var cur = loadProgress();
      var base = saveFailed ? finDone : !!cur.done[String(no)];
      finDone = !base;
      cur.done[String(no)] = finDone;
      var ok = saveProgress(cur);
      if (ok) {
        fin.textContent = finDone ? "這課已完成（再按一次取消）" : "完成本課";
      } else {
        fin.textContent = finDone ? "這課已完成（這次沒有保存，再按一次取消）" : "完成本課（已取消，這次沒有保存）";
      }
      if (finDone) {
        showStatus(ok ? "做得好！記得回管家的今日任務按 Close。"
                      : "這課上完了！這次沒有保存，記得回管家的今日任務按 Close。");
      } else {
        showStatus(ok ? "" : "已取消完成，這次沒有保存。");
      }
    });
    main.appendChild(fin);

    var nav = el("p", "nav");
    if (no > 1) { var prev = el("a", null, "上一課"); prev.href = "lesson.html?no=" + (no - 1); nav.appendChild(prev); }
    var home = el("a", null, "回課表"); home.href = "index.html"; nav.appendChild(home);
    if (no < data.lessons.length) { var next = el("a", null, "下一課"); next.href = "lesson.html?no=" + (no + 1); nav.appendChild(next); }
    main.appendChild(nav);
  }

  function lessonNoFromUrl() {
    var m = /[?&]no=(\d+)/.exec(window.location.search);
    return m ? parseInt(m[1], 10) : 1;
  }

  function start() {
    window.Speech.init();
    document.addEventListener("click", onClick);
    if (!window.Speech.supported) {
      showStatus("這個瀏覽器不支援發音，請看文字練習。");
    }
    fetch("data/lessons.json")
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if ($("lessons")) { renderIndex(data); }
        if ($("lesson")) { renderLesson(data, lessonNoFromUrl()); }
      })
      .catch(function () {
        showStatus("課程資料載入失敗。若是在電腦直接開檔案，請改用本機網頁伺服器開啟。");
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
