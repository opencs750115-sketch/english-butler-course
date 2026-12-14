# 零基礎旅遊英文 24 課（公開課程）

純 HTML、CSS、JS 的課程網頁，用 GitHub Pages 發布，沒有建置步驟、沒有外部套件。

- `index.html`：課表。`lesson.html?no=1` 到 `?no=24`：單課頁。
- `data/lessons.json`：課程唯一資料來源（schema_version 1），管家庫存有一份索引副本。
- `js/speech.js`：發音（瀏覽器內建語音，en-US）。`js/app.js`：畫面與本機進度。
- 進度只存在瀏覽器的 localStorage，不會上傳；本庫不放任何個人資料。
- 教學依據與自編聲明：`SOURCES.md`。

## 本機預覽
直接開檔案時瀏覽器不允許讀取 JSON，請在本資料夾執行 `python -m http.server 8000`，再開 http://localhost:8000/ 。

## 測試
`python -m unittest discover -s tests`
