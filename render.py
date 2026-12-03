"""從收藏裡挑出今天要顯示的那一則，排成 Kindle Paperwhite 3 用的 1072×1448 灰階 PNG。

每則收藏是 collection/ 底下的一個資料夾，例如 collection/001/：
  source.jpg   原始截圖
  meta.json    {"text": "句子（可省略，省略就只放照片）", "by": "出處（可省略）",
                "added": "2026-12-01T19:10:00+08:00",
                "crop": [左, 上, 右, 下]  照片要保留的範圍（原圖像素，可省略）}

挑選規則：
  最新一則加入未滿 24 小時 → 顯示最新那則
  其他時候 → 每天從全部收藏裡輪播一則（順序打亂、一輪內不重複）

環境變數：TZ_NAME（預設 Asia/Taipei）、NOW（測試用）
"""

import base64
import html
import io
import json
import os
import random
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageOps
from playwright.sync_api import sync_playwright

WIDTH, HEIGHT = 1072, 1448
MAX_PHOTO_H = 900
WEEKDAYS = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
TZ = ZoneInfo(os.environ.get("TZ_NAME", "Asia/Taipei"))
COLLECTION = Path("collection")
OUT = Path("site") / "today.png"


def load_items():
    items = []
    for d in sorted(p for p in COLLECTION.iterdir() if p.is_dir()) if COLLECTION.exists() else []:
        meta_path = d / "meta.json"
        if not meta_path.exists():
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["id"] = d.name
        meta["dir"] = d
        meta["added_dt"] = datetime.fromisoformat(meta["added"]).astimezone(TZ)
        items.append(meta)
    return items


def pick(items, now):
    newest = max(items, key=lambda m: m["added_dt"])
    if now - newest["added_dt"] < timedelta(hours=24):
        return newest
    n = len(items)
    day = (now.date() - date(2026, 1, 1)).days
    order = random.Random(day // n).sample(range(n), n)
    return items[order[day % n]]


def photo_data_uri(item, max_h):
    src = next(p for p in item["dir"].iterdir() if p.stem == "source")
    img = ImageOps.exif_transpose(Image.open(src)).convert("L")
    if item.get("crop"):
        img = img.crop(tuple(item["crop"]))
    img = ImageOps.autocontrast(img, cutoff=1)
    h = min(round(img.height * WIDTH / img.width), max_h)
    img = ImageOps.fit(img, (WIDTH, h), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), h


def build_html(item, now):
    has_text = bool(item.get("text", "").strip())
    uri, ph = photo_data_uri(item, MAX_PHOTO_H if has_text else HEIGHT - 110)
    by = f'<div class="by">— {html.escape(item["by"])}</div>' if item.get("by") else ""
    text = html.escape(item.get("text", "")).replace("\n", "<br>")
    d = now.date()
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ margin:0; padding:0; box-sizing:border-box; }}
    body {{ width:{WIDTH}px; height:{HEIGHT}px; background:#fff; color:#000; overflow:hidden;
      font-family:"Noto Serif CJK TC","Noto Serif TC",serif; }}
    img {{ display:block; width:{WIDTH}px; height:{ph}px; }}
    .txt {{ height:{HEIGHT - ph}px; padding:{"56px 90px 48px" if has_text else "0 90px 40px"}; display:flex; flex-direction:column; justify-content:flex-end; }}
    .box {{ flex:1; overflow:hidden; display:flex; flex-direction:column; justify-content:center; }}
    .q {{ font-size:72px; line-height:1.32; font-weight:600; font-feature-settings:"pwid" 1; }}
    .by {{ font-family:"Noto Sans CJK TC",sans-serif; font-size:32px; color:#555; margin-top:24px; }}
    .foot {{ display:flex; justify-content:space-between; font-family:"Noto Sans CJK TC",sans-serif;
      font-size:28px; color:#666; border-top:3px solid #000; padding-top:22px; margin-top:24px; }}
    </style></head><body>
    <img src="{uri}">
    <div class="txt">
      <div class="box" id="box"><div class="q" id="q">{text}</div>{by}</div>
      <div class="foot"><span>收藏 #{item["id"]}</span>
        <span>{d.month} 月 {d.day} 日 {WEEKDAYS[d.weekday()]}</span></div>
    </div>
    <script>
      // 字太多就自動縮小，直到放得下
      const box = document.getElementById('box'), q = document.getElementById('q');
      let s = 72;
      while (box.scrollHeight > box.clientHeight && s > 30) {{ s -= 2; q.style.fontSize = s + 'px'; }}
    </script>
    </body></html>"""


def render(html_text):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".rgb.png")
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.set_content(html_text, wait_until="load")
        page.screenshot(path=str(tmp))
        browser.close()
    Image.open(tmp).convert("L").save(OUT, optimize=True)
    tmp.unlink()


# ---------- 感恩日記 ----------
# gratitude/2026-12-03.json  {"text": "一句話", "written": "2026-12-03T23:10:00+08:00"}
# 晚上寫的那則，從隔天早上 6 點顯示到再隔天早上 6 點，期間優先於收藏。
GRATITUDE = Path("gratitude")
DAY_START_HOUR = 6


def todays_gratitude(now):
    if not GRATITUDE.exists():
        return None
    effective_day = (now - timedelta(hours=DAY_START_HOUR)).date()
    for f in sorted(GRATITUDE.glob("*.json"), reverse=True):
        g = json.loads(f.read_text(encoding="utf-8"))
        written = datetime.fromisoformat(g["written"]).astimezone(TZ)
        show_day = (written - timedelta(hours=DAY_START_HOUR)).date() + timedelta(days=1)
        if show_day == effective_day:
            g["written_dt"] = written
            return g
    return None


def written_tonight(now):
    """今晚（早上 6 點之後）是否已經寫了感恩日記。"""
    if not GRATITUDE.exists():
        return False
    effective_day = (now - timedelta(hours=DAY_START_HOUR)).date()
    for f in GRATITUDE.glob("*.json"):
        g = json.loads(f.read_text(encoding="utf-8"))
        written = datetime.fromisoformat(g["written"]).astimezone(TZ)
        if (written - timedelta(hours=DAY_START_HOUR)).date() == effective_day:
            return True
    return False


# ---------- 一天的作息 ----------
# 06–10 昨晚的感恩日記（沒寫就顯示收藏）
# 10–12 拉筋提醒
# 12–23 收藏輪播
# 23–06 寫感恩日記的提醒；寫了就換成鼓勵的話
STRETCH_START, COLLECTION_START, JOURNAL_START = 10, 12, 23


def build_text_page(label, big, small, now, big_size=110):
    big = html.escape(big).replace("\n", "<br>")
    d = now.date()
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ margin:0; padding:0; box-sizing:border-box; }}
    body {{ width:{WIDTH}px; height:{HEIGHT}px; background:#fff; color:#000; overflow:hidden;
      font-family:"Noto Serif CJK TC","Noto Serif TC",serif; }}
    .page {{ height:100%; padding:120px 110px 48px; display:flex; flex-direction:column; }}
    .label {{ font-family:"Noto Sans CJK TC",sans-serif; font-size:34px; letter-spacing:8px; color:#555;
      border-bottom:3px solid #000; padding-bottom:22px; }}
    .box {{ flex:1; display:flex; flex-direction:column; justify-content:center; }}
    .big {{ font-size:{big_size}px; line-height:1.35; font-weight:700; }}
    .small {{ font-family:"Noto Sans CJK TC",sans-serif; font-size:38px; color:#555; margin-top:48px; }}
    .foot {{ display:flex; justify-content:flex-end; font-family:"Noto Sans CJK TC",sans-serif;
      font-size:28px; color:#666; border-top:3px solid #000; padding-top:22px; }}
    </style></head><body><div class="page">
      <div class="label">{html.escape(label)}</div>
      <div class="box"><div class="big">{big}</div><div class="small">{html.escape(small)}</div></div>
      <div class="foot"><span>{d.month} 月 {d.day} 日 {WEEKDAYS[d.weekday()]}</span></div>
    </div></body></html>"""


def build_gratitude_html(g, now):
    text = html.escape(g["text"]).replace("\n", "<br>")
    d = now.date()
    w = g["written_dt"]
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ margin:0; padding:0; box-sizing:border-box; }}
    body {{ width:{WIDTH}px; height:{HEIGHT}px; background:#fff; color:#000; overflow:hidden;
      font-family:"Noto Serif CJK TC","Noto Serif TC",serif; }}
    .page {{ height:100%; padding:120px 110px 48px; display:flex; flex-direction:column; }}
    .label {{ font-family:"Noto Sans CJK TC",sans-serif; font-size:34px; letter-spacing:8px; color:#555;
      border-bottom:3px solid #000; padding-bottom:22px; }}
    .box {{ flex:1; overflow:hidden; display:flex; align-items:center; }}
    .q {{ font-size:84px; line-height:1.45; font-weight:600; font-feature-settings:"pwid" 1; }}
    .foot {{ display:flex; justify-content:space-between; font-family:"Noto Sans CJK TC",sans-serif;
      font-size:28px; color:#666; border-top:3px solid #000; padding-top:22px; }}
    </style></head><body><div class="page">
      <div class="label">昨晚的感謝</div>
      <div class="box" id="box"><div class="q" id="q">{text}</div></div>
      <div class="foot"><span>寫於 {w.month} 月 {w.day} 日晚上</span>
        <span>{d.month} 月 {d.day} 日 {WEEKDAYS[d.weekday()]}</span></div>
    </div>
    <script>
      const box = document.getElementById('box'), q = document.getElementById('q');
      let s = 84;
      while (q.scrollHeight > box.clientHeight && s > 36) {{ s -= 2; q.style.fontSize = s + 'px'; }}
    </script>
    </body></html>"""


def main():
    now = datetime.fromisoformat(os.environ["NOW"]).replace(tzinfo=TZ) if os.environ.get("NOW") else datetime.now(TZ)
    h = now.hour
    items = load_items()

    if h >= JOURNAL_START or h < DAY_START_HOUR:
        if written_tonight(now):
            render(build_text_page("今天的感恩日記", "今天已經寫了，\n你很棒。", "好好睡，明天早上見。", now))
            print("今天顯示：已寫感恩日記")
        else:
            render(build_text_page("晚上十一點", "睡前，\n想想今天\n想感謝的事。", "跟 Claude 說說看。", now))
            print("今天顯示：感恩日記提醒")
    elif STRETCH_START <= h < COLLECTION_START:
        render(build_text_page("早上十點", "起來\n拉筋吧。", "站起來，伸展一下身體。", now, big_size=140))
        print("今天顯示：拉筋提醒")
    elif h < STRETCH_START and (g := todays_gratitude(now)):
        render(build_gratitude_html(g, now))
        print("今天顯示：感恩日記")
    elif items:
        item = pick(items, now)
        render(build_html(item, now))
        print(f"今天顯示：#{item['id']}（共 {len(items)} 則）")
    else:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        Image.new("L", (WIDTH, HEIGHT), 255).save(OUT)
        print("收藏是空的")
    (OUT.parent / "index.html").write_text("", encoding="utf-8")


if __name__ == "__main__":
    main()
