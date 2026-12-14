/* 發音：只用瀏覽器內建 Web Speech API（speechSynthesis）。
 * iPhone Safari 注意：
 * 1. speak 只能在使用者點按的事件裡同步呼叫（不可放在 await 或計時器之後）。
 * 2. getVoices() 第一次常是空的，要等 voiceschanged 再取；另加一次延遲重取當後備（只取清單，不發音）。
 * 3. 優先 en-US；沒有就用其他 en-*；都沒有就回傳提示文字，不丟例外。
 * 4. 每次 speak 前先 cancel()；utterance 存在變數裡，避免被回收而中斷。
 */
(function () {
  "use strict";

  var supported = typeof window !== "undefined" &&
    "speechSynthesis" in window &&
    typeof window.SpeechSynthesisUtterance === "function";
  var chosen = null;
  var voicesLoaded = false;
  var current = null; // 保留目前的 utterance，避免被回收中斷

  function normLang(lang) {
    return String(lang || "").replace("_", "-").toLowerCase();
  }

  function pickVoice() {
    if (!supported) { return null; }
    var list = window.speechSynthesis.getVoices() || [];
    if (list.length > 0) { voicesLoaded = true; }
    var us = null;
    var en = null;
    for (var i = 0; i < list.length; i++) {
      var lang = normLang(list[i].lang);
      if (lang === "en-us" && !us) { us = list[i]; }
      if (lang.indexOf("en") === 0 && !en) { en = list[i]; }
    }
    chosen = us || en || null;
    return chosen;
  }

  function init() {
    if (!supported) { return; }
    pickVoice();
    var synth = window.speechSynthesis;
    if (typeof synth.addEventListener === "function") {
      synth.addEventListener("voiceschanged", pickVoice);
    } else {
      synth.onvoiceschanged = pickVoice;
    }
    window.setTimeout(pickVoice, 1500); // 後備：只重取語音清單
  }

  /* 回傳 {ok: 布林, msg: 要顯示給使用者的文字（可能是空字串）} */
  function say(text) {
    if (!supported) {
      return { ok: false, msg: "這個瀏覽器不支援發音，請看文字練習。" };
    }
    try {
      var synth = window.speechSynthesis;
      synth.cancel();
      if (!chosen) { pickVoice(); }
      if (voicesLoaded && !chosen) {
        return { ok: false, msg: "這台裝置沒有英文語音，請看文字練習。" };
      }
      var u = new window.SpeechSynthesisUtterance(text);
      u.lang = "en-US";
      u.rate = 0.85;
      if (chosen) { u.voice = chosen; }
      u.onend = function () { current = null; };
      u.onerror = function () { current = null; };
      current = u;
      synth.speak(u);
      return { ok: true, msg: "" };
    } catch (e) {
      return { ok: false, msg: "發音失敗，請看文字練習。" };
    }
  }

  window.Speech = { init: init, say: say, supported: supported };
})();
