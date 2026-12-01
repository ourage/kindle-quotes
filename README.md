# Kindle 每日收藏

把 IG 上收藏的截圖排成電子紙版面，顯示在越獄的 Kindle Paperwhite 3 上。

- 收藏放在 `collection/`，每則一個資料夾：原始截圖 `source.*` 和 `meta.json`（句子、出處、加入時間、照片裁切範圍）
- 新加入的那則會先顯示 24 小時，之後每天從全部收藏裡輪播一則
- GitHub Actions 每小時重新排版，發佈到 https://ourage.github.io/kindle-quotes/today.png
- Kindle 端腳本在 `kindle/`：把兩個 `.sh` 放進 Kindle 的 `documents`，點 `quotes-start` 開始、`quotes-stop` 停止（第一版需一直插電）
