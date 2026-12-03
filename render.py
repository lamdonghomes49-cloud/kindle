# Kindle Dashboard: lấy dữ liệu từ Google Apps Script, vẽ thành ảnh PNG cho Kindle Paperwhite 3
import os, json, html, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

W, H = 1072, 1448                      # độ phân giải Kindle Paperwhite 3 (đứng dọc)
TZ = ZoneInfo("Asia/Ho_Chi_Minh")
GAS_URL = os.environ.get("GAS_URL", "")
IMG_NAME = os.environ.get("IMG_NAME", "dash")
OUT = os.environ.get("OUT_DIR", "site")
DAYS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
DAY_FULL = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]


def load():
    if GAS_URL:
        with urllib.request.urlopen(GAS_URL, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    with open(os.path.join(os.path.dirname(__file__), "sample.json"), encoding="utf-8") as f:
        return json.load(f)


def parse_time(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(TZ)
    except Exception:
        return None


def left_text(delta):
    m = max(0, int(delta.total_seconds() // 60))
    d, h, mm = m // 1440, (m % 1440) // 60, m % 60
    if d:
        return f"{d} ngày {h} giờ"
    if h:
        return f"{h} giờ {mm} phút"
    return f"{mm} phút"


def reset_label(t, now):
    if not t:
        return ""
    if t.date() == now.date():
        return f"đặt lại {t:%H:%M}"
    return f"đặt lại {DAYS[t.weekday()]} {t:%H:%M}"


def esc(s):
    return html.escape(str(s or ""))


def claude_block(c, now):
    if not c or c.get("week") is None:
        return '<div class="claude"><div class="nodata">Chưa có số liệu Claude</div></div>'
    week = c["week"]
    pct = max(0, min(100, round(week.get("pct", 0))))
    reset = parse_time(week.get("resets_at"))
    if reset:
        start = reset - timedelta(days=7)
        elapsed = max(0.0, min(1.0, (now - start) / timedelta(days=7)))
        remain = reset - now
        days_left = max(remain.total_seconds() / 86400, 0.01)
        per_day = (100 - pct) / days_left
        day_labels = "".join(
            f'<span style="left:{(i + 0.5) / 7 * 100:.2f}%">{DAYS[(start + timedelta(days=i)).weekday()]}</span>'
            for i in range(7))
        pace = f"Còn {100 - pct}% · {left_text(remain)} · ~{per_day:.0f}%/ngày"
        reset_txt = f"{reset_label(reset, now)}<br>còn {left_text(remain)}"
    else:
        elapsed, day_labels, pace, reset_txt = 0, "", f"Còn {100 - pct}%", ""
    ahead = pct / 100 - elapsed
    if pct >= 90:
        pill = "Sắp chạm giới hạn"
    elif ahead > 0.10:
        pill = "Đang dùng nhanh"
    else:
        pill = "Ổn"
    ticks = "".join(f'<i style="left:{i / 7 * 100:.3f}%"></i>' for i in range(1, 7))

    def small(label, item):
        if not item:
            return ""
        p = max(0, min(100, round(item.get("pct", 0))))
        r = reset_label(parse_time(item.get("resets_at")), now)
        return f'''<div class="mini"><div class="mrow"><span>{label}</span><b>{p}%</b></div>
<div class="mbar"><div style="width:{p}%"></div></div><div class="msub">{r}</div></div>'''

    minis = small("Phiên 5 giờ", c.get("session")) + small("Fable", c.get("fable"))
    demo = '<span class="demo">SỐ LIỆU MẪU</span>' if c.get("demo") else ""
    return f'''<div class="claude">
<div class="top"><div class="big">{pct}<small>%</small></div>
<div class="side"><div class="lbl">TUẦN NÀY</div>{demo}<br><div class="pill">{pill}</div><div class="rs">{reset_txt}</div></div></div>
<div class="wbar"><div class="time" style="width:{elapsed * 100:.1f}%"></div><div class="used" style="width:{pct}%"></div>{ticks}</div>
<div class="days">{day_labels}</div>
<div class="pace">{pace}</div>
<div class="minis">{minis}</div></div>'''


def events_block(events):
    if not events:
        return '<div class="empty">Hôm nay không có lịch</div>'
    rows = []
    for e in events[:6]:
        t = "Cả ngày" if e.get("allDay") else f'{esc(e.get("start"))}<em>–{esc(e.get("end"))}</em>'
        rows.append(f'<div class="row"><span class="t">{t}</span><span class="x">{esc(e.get("title"))}</span></div>')
    more = len(events) - 6
    if more > 0:
        rows.append(f'<div class="more">+ {more} lịch nữa</div>')
    return "".join(rows)


def tasks_block(tasks, now):
    if not tasks:
        return '<div class="empty">Không còn việc nào</div>'
    rows = []
    for t in tasks[:7]:
        tag = ""
        if t.get("overdue"):
            tag = '<span class="tag dark">Quá hạn</span>'
        elif t.get("dueToday"):
            tag = '<span class="tag">Hôm nay</span>'
        elif t.get("due"):
            d = datetime.fromisoformat(t["due"])
            tag = f'<span class="tag light">{d.day}/{d.month}</span>'
        rows.append(f'<div class="row"><span class="box"></span><span class="x">{esc(t.get("title"))}</span>{tag}</div>')
    more = len(tasks) - 7
    if more > 0:
        rows.append(f'<div class="more">+ {more} việc nữa</div>')
    return "".join(rows)


CSS = """
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;600;800&display=block');
*{box-sizing:border-box;margin:0;padding:0}
body{width:1072px;height:1448px;background:#fff;color:#000;font-family:'Be Vietnam Pro','Noto Sans','DejaVu Sans',sans-serif;padding:44px 56px;overflow:hidden;position:relative}
.head{display:flex;justify-content:space-between;align-items:baseline;border-bottom:3px solid #000;padding-bottom:12px;font-size:30px;font-weight:600}
.head span{font-size:24px;font-weight:400;color:#444}
.stale{background:#000;color:#fff;padding:2px 10px;font-weight:600}
.claude{padding-top:6px}
.top{display:flex;align-items:center;gap:28px}
.big{font-size:300px;font-weight:800;line-height:.95;letter-spacing:-12px}
.big small{font-size:150px;letter-spacing:-4px;margin-left:6px}
.side{flex:1}
.lbl{font-size:38px;font-weight:800;letter-spacing:1px}
.demo{display:inline-block;white-space:nowrap;font-size:20px;border:2px solid #000;padding:2px 8px;margin-top:8px;letter-spacing:0}
.pill{display:inline-block;background:#000;color:#fff;font-size:30px;font-weight:600;padding:6px 20px;border-radius:30px;margin:12px 0}
.rs{font-size:28px;color:#333;line-height:1.35}
.wbar{position:relative;height:44px;border:3px solid #000;border-radius:22px;overflow:hidden;margin-top:18px}
.wbar .time{position:absolute;left:0;top:0;bottom:0;background:#bbb}
.wbar .used{position:absolute;left:0;top:10px;bottom:10px;background:#000;border-radius:0 10px 10px 0}
.wbar i{position:absolute;top:0;bottom:0;width:2px;background:#fff;opacity:.9}
.days{position:relative;height:30px;font-size:22px;color:#444}
.days span{position:absolute;transform:translateX(-50%);top:4px}
.pace{font-size:28px;font-weight:600;margin-top:6px}
.minis{display:flex;gap:40px;margin-top:22px}
.mini{flex:0 0 calc(50% - 20px)}
.mrow{display:flex;justify-content:space-between;align-items:baseline;font-size:30px}
.mrow b{font-size:52px;font-weight:800}
.mbar{height:20px;border:3px solid #000;border-radius:10px;overflow:hidden;margin-top:4px}
.mbar div{height:100%;background:#000}
.msub{font-size:22px;color:#444;margin-top:4px}
.nodata{font-size:40px;padding:60px 0;text-align:center;color:#444}
h2{font-size:30px;font-weight:800;letter-spacing:1px;border-bottom:3px solid #000;padding:30px 0 8px;display:flex;justify-content:space-between}
h2 span{font-weight:400;letter-spacing:0;font-size:26px}
.row{display:flex;align-items:center;gap:20px;padding:11px 0;border-bottom:1px solid #ccc;font-size:34px}
.row .t{width:190px;flex:none;font-weight:800}
.row .t em{font-style:normal;font-weight:400;font-size:24px;color:#555}
.row .x{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.box{width:30px;height:30px;border:3px solid #000;border-radius:6px;flex:none}
.tag{flex:none;font-size:22px;font-weight:600;border:2px solid #000;border-radius:16px;padding:2px 12px}
.tag.dark{background:#000;color:#fff}
.tag.light{border-color:#888;color:#444}
.empty{font-size:30px;color:#555;padding:16px 0}
.more{font-size:24px;color:#555;padding-top:8px}
.foot{position:absolute;left:56px;right:56px;bottom:28px;font-size:22px;color:#555;display:flex;justify-content:space-between}
"""


def build_html(data):
    now = datetime.now(TZ)
    c = data.get("claude")
    if not c:  # chưa có số liệu Claude thật -> hiện số mẫu để xem bố cục
        c = {"demo": True,
             "week": {"pct": 67, "resets_at": (now + timedelta(days=2, hours=5)).isoformat()},
             "session": {"pct": 24, "resets_at": (now + timedelta(hours=3, minutes=10)).isoformat()},
             "fable": {"pct": 40, "resets_at": (now + timedelta(days=2, hours=5)).isoformat()}}
    c_upd = parse_time(c.get("updated")) if c.get("updated") else None
    c_txt = f"số liệu lúc {c_upd:%H:%M}" if c_upd else ""
    if c_upd and now - c_upd > timedelta(minutes=40):
        c_txt = f"<b class='stale'>SỐ LIỆU CŨ · {c_upd:%H:%M} {c_upd.day}/{c_upd.month} · kiểm tra máy tính</b>"
    today = f"{DAY_FULL[now.weekday()]} {now.day}/{now.month}"
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<div class="head">Claude<span>{c_txt}</span></div>
{claude_block(c, now)}
<h2>LỊCH HÔM NAY<span>{today}</span></h2>
{events_block(data.get("events", []))}
<h2>VIỆC CẦN LÀM<span>{len(data.get("tasks", []))} việc</span></h2>
{tasks_block(data.get("tasks", []), now)}
<div class="foot"><span>Lâm Đồng Homes</span><span>cập nhật {now:%H:%M} · {now:%d/%m}</span></div>
</body></html>"""


def main():
    from playwright.sync_api import sync_playwright
    from PIL import Image
    os.makedirs(OUT, exist_ok=True)
    page_html = build_html(load())
    with open(os.path.join(OUT, f"{IMG_NAME}.source.html"), "w", encoding="utf-8") as f:
        f.write(page_html)
    tmp = os.path.join(OUT, "_shot.png")
    with sync_playwright() as p:
        kw = {"executable_path": os.environ["CHROME_PATH"]} if os.environ.get("CHROME_PATH") else {}
        b = p.chromium.launch(**kw)
        pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        pg.set_content(page_html, wait_until="networkidle", timeout=60000)
        pg.evaluate("document.fonts.ready")
        pg.screenshot(path=tmp, clip={"x": 0, "y": 0, "width": W, "height": H})
        b.close()
    Image.open(tmp).convert("L").save(os.path.join(OUT, f"{IMG_NAME}.png"), optimize=True)
    os.remove(tmp)
    os.remove(os.path.join(OUT, f"{IMG_NAME}.source.html"))
    # Trang xem thử trên trình duyệt Kindle (Cách A), tự tải lại mỗi 5 phút
    with open(os.path.join(OUT, f"{IMG_NAME}.html"), "w", encoding="utf-8") as f:
        f.write(f'<!DOCTYPE html><html><head><meta charset="utf-8"><meta http-equiv="refresh" content="300">'
                f'<style>body{{margin:0}}img{{width:100%}}</style></head><body>'
                f'<img src="{IMG_NAME}.png?t={int(datetime.now().timestamp())}"></body></html>')
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>OK</body></html>')
    print("Đã vẽ xong:", os.path.join(OUT, f"{IMG_NAME}.png"))


if __name__ == "__main__":
    main()
