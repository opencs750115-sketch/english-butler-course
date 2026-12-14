// 網頁行為測試用：以假 DOM 執行 js/speech.js 與 js/app.js，結果以 JSON 印出，由 test_js_behavior.py 檢查。
// 只用 Node 內建模組；不連網路。
"use strict";
const fs = require("fs");
const path = require("path");

const root = process.argv[2];
const data = fs.readFileSync(path.join(root, "data", "lessons.json"), "utf8");
const sources = ["js/speech.js", "js/app.js"].map((f) => fs.readFileSync(path.join(root, f), "utf8"));

function makeEl(tag) {
  return {
    tag, children: [], attrs: {}, listeners: {}, className: "", textContent: "", parentNode: null,
    disabled: false, type: "", checked: false,
    appendChild(c) { c.parentNode = this; this.children.push(c); return c; },
    setAttribute(k, v) { this.attrs[k] = String(v); },
    getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; },
    removeAttribute(k) { delete this.attrs[k]; },
    addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); },
  };
}
function walk(el, out) { out.push(el); for (const c of el.children || []) walk(c, out); return out; }
function all(el, pred) { return walk(el, []).filter(pred); }

async function run(opts) {
  const els = { status: makeEl("p"), lessons: makeEl("div"), lesson: makeEl("div") };
  if (opts.page === "index") delete els.lesson; else delete els.lessons;
  const docListeners = {};
  const spoken = [];
  const synthListeners = {};
  let voices = opts.voices || [];
  const store = Object.assign({}, opts.store || {});
  const document = {
    readyState: "complete", title: "",
    getElementById: (i) => els[i] || null,
    createElement: makeEl,
    createTextNode: (t) => ({ textContent: t, children: [] }),
    addEventListener: (t, f) => { (docListeners[t] = docListeners[t] || []).push(f); },
  };
  const window = {
    location: { search: opts.page === "index" ? "" : "?no=" + (opts.no || 1) },
    setTimeout: () => 0,
  };
  Object.defineProperty(window, "localStorage", {
    get() {
      if (opts.storageThrows) throw new Error("SecurityError");
      return {
        getItem: (k) => (k in store ? store[k] : null),
        setItem: (k, v) => { if (opts.setFails) throw new Error("QuotaExceededError"); store[k] = v; },
      };
    },
  });
  if (opts.speech !== false) {
    window.speechSynthesis = {
      getVoices: () => voices,
      cancel() {},
      speak: (u) => spoken.push({ text: u.text, lang: u.lang, voice: u.voice ? u.voice.lang : null }),
    };
    if (opts.listenerApi !== false) {
      window.speechSynthesis.addEventListener = (t, f) => { (synthListeners[t] = synthListeners[t] || []).push(f); };
    }
    window.SpeechSynthesisUtterance = function (t) { this.text = t; };
  }
  const fetch = () => Promise.resolve({ json: () => JSON.parse(data) });
  for (const src of sources) new Function("window", "document", "fetch", src)(window, document, fetch);
  await new Promise((r) => setImmediate(r));
  await new Promise((r) => setImmediate(r));
  const click = (target) => {
    for (const f of (target.listeners.click || [])) f({ target });
    for (const f of (docListeners.click || [])) f({ target });
  };
  return {
    els, store, spoken, synthListeners, docListeners, click,
    setVoices(v) { voices = v; (synthListeners.voiceschanged || []).forEach((f) => f()); },
    root: els.lesson || els.lessons,
  };
}

(async () => {
  const out = {};
  // 1. 課表
  const idx = await run({ page: "index" });
  out.indexLinks = all(idx.root, (e) => e.className === "lesson-link").length;

  // 2. 每課：四段、遮罩數、點播放
  out.lessons = [];
  for (let no = 1; no <= 24; no++) {
    const r = await run({ no, voices: [{ lang: "en-GB" }, { lang: "en_US" }] });
    const segs = all(r.root, (e) => e.className === "seg").length;
    const masked = all(r.root, (e) => e.className === "en masked").length;
    const reveals = all(r.root, (e) => e.className === "reveal").length;
    const btn = all(r.root, (e) => e.getAttribute && e.getAttribute("data-say") !== null)[0];
    r.click(btn);
    out.lessons.push({ no, segs, masked, reveals, spoken: r.spoken });
  }

  // 3. 遮罩：按「顯示英文」後解除
  {
    const r = await run({ no: 3 });
    const rev = all(r.root, (e) => e.className === "reveal")[0];
    const row = rev.parentNode;
    const en = all(row, (e) => typeof e.className === "string" && e.className.indexOf("en") === 0)[0];
    const before = en.className;
    r.click(rev);
    out.reveal = { before, after: en.className, disabled: rev.disabled, spoken: r.spoken.length };
  }

  // 3b. 聽懂段「遮住英文」切換：遮住全部句子與單字，再按一次恢復
  {
    const r = await run({ no: 5 });
    const seg = all(r.root, (e) => e.className === "seg")[0];
    const btn = all(seg, (e) => e.className === "mask-toggle")[0];
    const ens = () => all(seg, (e) => typeof e.className === "string" && /^en( |$)/.test(e.className));
    const before = ens().filter((e) => e.className === "en masked").length;
    r.click(btn);
    const hidden = ens().filter((e) => e.className === "en masked").length;
    const label1 = btn.textContent;
    r.click(btn);
    const after = ens().filter((e) => e.className === "en masked").length;
    out.listenMask = { total: ens().length, before, hidden, after, label1, label2: btn.textContent, spoken: r.spoken.length };
  }

  // 4. voiceschanged：一開始沒有語音，之後才載入 → 用 addEventListener 註冊並選到 en-US
  {
    const r = await run({ no: 1, voices: [] });
    out.voicesListenerCount = (r.synthListeners.voiceschanged || []).length;
    r.setVoices([{ lang: "fr-FR" }, { lang: "en-US" }]);
    const btn = all(r.root, (e) => e.getAttribute && e.getAttribute("data-say") !== null)[0];
    r.click(btn);
    out.voicesAfterChange = r.spoken;
  }

  // 5. 沒有英文語音、不支援
  {
    const r = await run({ no: 1, voices: [{ lang: "zh-TW" }] });
    r.click(all(r.root, (e) => e.getAttribute && e.getAttribute("data-say") !== null)[0]);
    out.noEnglish = { status: r.els.status.textContent, spoken: r.spoken.length };
    const u = await run({ no: 1, speech: false });
    u.click(all(u.root, (e) => e.getAttribute && e.getAttribute("data-say") !== null)[0]);
    out.unsupported = u.els.status.textContent;
  }

  // 6. localStorage 壞資料：頁面不當掉
  out.corrupt = [];
  const bad = ["not json", "null", "\"text\"", "[1,2]", "{\"done\":[1]}", "{\"done\":null,\"shadow\":5}", "{}"];
  for (const v of bad) {
    try {
      const r = await run({ no: 2, store: { "eb.v1.progress": v } });
      const segs = all(r.root, (e) => e.className === "seg").length;
      const fin = all(r.root, (e) => e.className === "finish")[0];
      r.click(fin);
      out.corrupt.push({ v, segs, saved: r.store["eb.v1.progress"] || null });
    } catch (e) {
      out.corrupt.push({ v, error: String(e) });
    }
  }
  try {
    const r = await run({ no: 2, storageThrows: true });
    out.storageThrows = { segs: all(r.root, (e) => e.className === "seg").length };
    const idx2 = await run({ page: "index", storageThrows: true });
    out.storageThrows.indexLinks = all(idx2.root, (e) => e.className === "lesson-link").length;
  } catch (e) {
    out.storageThrows = { error: String(e) };
  }

  // 7. 無法儲存：提示不會被「做得好」蓋掉，之後點播放也保留
  {
    const r = await run({ no: 4, setFails: true, voices: [{ lang: "en-US" }] });
    const box = all(r.root, (e) => e.type === "checkbox")[0];
    box.checked = true;
    (box.listeners.change || []).forEach((f) => f());
    const fin = all(r.root, (e) => e.className === "finish")[0];
    r.click(fin);
    const afterFinish = r.els.status.textContent;
    r.click(all(r.root, (e) => e.getAttribute && e.getAttribute("data-say") !== null)[0]);
    out.saveFail = { afterFinish, afterPlay: r.els.status.textContent };
  }
  // 8. 正常儲存時顯示「做得好」
  {
    const r = await run({ no: 4 });
    r.click(all(r.root, (e) => e.className === "finish")[0]);
    out.saveOk = r.els.status.textContent;
  }
  // 9. T20261215-03 F3：完成本課切換兩次（儲存失敗、localStorage 整個不能用、儲存正常）
  {
    const toggle = async (opts) => {
      const r = await run(Object.assign({ no: 6 }, opts));
      const fin = all(r.root, (e) => e.className === "finish")[0];
      const steps = [];
      for (let i = 0; i < 2; i++) {
        r.click(fin);
        steps.push({ label: fin.textContent, status: r.els.status.textContent, saved: r.store["eb.v1.progress"] || null });
      }
      return steps;
    };
    out.finishToggle = {
      setFails: await toggle({ setFails: true }),
      storageThrows: await toggle({ storageThrows: true }),
      ok: await toggle({}),
    };
  }
  process.stdout.write(JSON.stringify(out));
})().catch((e) => { process.stdout.write(JSON.stringify({ fatal: String(e && e.stack || e) })); });
