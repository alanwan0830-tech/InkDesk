"""Render the two 800 × 480 art clock masters and their device layers."""
from datetime import datetime
from html import escape
import io

import cairosvg
from PIL import Image

from .art_content import quote_columns
from .render import weather_label


def bitmap(svg):
    png = cairosvg.svg2png(bytestring=svg.encode())
    return Image.open(io.BytesIO(png)).convert("L").point(lambda v: 255 if v >= 150 else 0).convert("1")


def weather_fields(snapshot, epoch):
    weather = snapshot.get("weather") or {}
    data = weather.get("data") or {}
    cur = data.get("current") or {}
    temp = cur.get("temperature_2m")
    if not isinstance(temp, (float, int)) or not isinstance(cur.get("weather_code"), int):
        return "天气待更新", ""
    cached = not weather.get("ok") or abs(epoch - (weather.get("fetched_at") or 0)) > 900
    name = data.get("name") or "当地"
    return f"{name} · {weather_label(cur['weather_code'])}" + ("（缓存）" if cached else ""), f"{temp:.0f}°"


def txt(parts, x, y, val, size, weight=500, anchor="start", fill="black", family=None, ls=None):
    s = str(val)
    if family is None:
        family = "PingFang SC" if any("\u3400" <= ch <= "\u9fff" for ch in s) else "Helvetica Neue"
    ls_attr = f' letter-spacing="{ls}"' if ls is not None else ""
    parts.append(
        f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}" text-anchor="{anchor}" fill="{fill}"{ls_attr}>{escape(s)}</text>'
    )


def vtxt(parts, x, y, text, size, step, weight=600, fill="black", family="Songti SC"):
    """Draw crisp vertical Chinese column top-to-bottom."""
    for idx, ch in enumerate(text.translate(str.maketrans({"《": "︽", "》": "︾", "（": "︵", "）": "︶"}))):
        txt(parts, x, y + idx * step, ch, size, weight, "middle", fill=fill, family=family)


def render_flip_clock(now: datetime, weather, *, clock=True, dated=True) -> str:
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="480" viewBox="0 0 800 480"><rect width="800" height="480" fill="white"/>']

    # Whisper-light 7x7 dot wallpaper
    parts.append(
        '<defs><pattern id="dotbg" width="7" height="7" patternUnits="userSpaceOnUse">'
        '<rect x="0" y="0" width="1.1" height="1.1" fill="black"/></pattern></defs>'
    )
    parts.append('<rect width="800" height="480" fill="url(#dotbg)"/>')

    # Two monumental black split-flap mechanical cards
    def flip_card(x, y, w, h, val):
        # Subtle physical drop-frame offset
        parts.append(f'<rect x="{x+5}" y="{y+6}" width="{w}" height="{h}" rx="26" fill="white" stroke="black" stroke-width="1.5"/>')
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="26" fill="black"/>')

        # Monumental white numeral
        txt(parts, x + w / 2, y + h / 2 + 86, val, 245, 700, "middle", fill="white", family="DIN Condensed", ls="4")

        # Iconic mechanical split-flap horizontal gap across the exact middle
        mid_y = y + h / 2
        parts.append(f'<rect x="{x}" y="{mid_y-3}" width="{w}" height="6" fill="white"/>')

        # Mechanical hinge pins on left & right edges
        parts.append(f'<rect x="{x+14}" y="{mid_y-14}" width="8" height="28" rx="3" fill="white"/>')
        parts.append(f'<rect x="{x+w-22}" y="{mid_y-14}" width="8" height="28" rx="3" fill="white"/>')
        parts.append(f'<rect x="{x+16}" y="{mid_y-11}" width="4" height="22" rx="1.5" fill="black"/>')
        parts.append(f'<rect x="{x+w-20}" y="{mid_y-11}" width="4" height="22" rx="1.5" fill="black"/>')

    flip_card(44, 66, 342, 336, f"{now.hour:02d}" if clock else "")
    flip_card(414, 66, 342, 336, f"{now.minute:02d}" if clock else "")

    # Minimal clean top & bottom floating pill strips
    parts.append('<rect x="44" y="18" width="712" height="32" rx="16" fill="white" stroke="black" stroke-width="1.4"/>')
    weekdays_cn = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    txt(parts, 64, 39, now.strftime("%Y / %m / %d") if dated else "", 14, 700, family="DIN Alternate", ls="0.8")
    txt(parts, 176, 39, weekdays_cn[now.weekday()] if dated else "", 14, 700)
    txt(parts, 696, 39, weather[0], 14, 600, "end")
    txt(parts, 736, 39, weather[1], 15, 700, "end", family="DIN Alternate")

    # Minimal bottom caption
    txt(parts, 400, 446, "INKDESK  /  SPLIT-FLAP EDITION", 11.5, 700, "middle", family="DIN Alternate", ls="3.5")

    parts.append("</svg>")
    return "".join(parts)


def render_book(now: datetime, weather, content, *, clock=True, dated=True) -> str:
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="480" viewBox="0 0 800 480"><rect width="800" height="480" fill="white"/>']

    # Double-line traditional book frame (外粗内细 线装书栏)
    parts.append('<rect x="20" y="20" width="760" height="440" fill="none" stroke="black" stroke-width="2.5"/>')
    parts.append('<rect x="26" y="26" width="748" height="428" fill="none" stroke="black" stroke-width="1"/>')

    # Right column (x=548..774): Date + Seal + Lunar spine
    parts.append('<line x1="534" y1="26" x2="534" y2="454" stroke="black" stroke-width="1.4"/>')

    almanac = content.get("almanac", {})
    poem = content.get("poem", {})
    months = "一 二 三 四 五 六 七 八 九 十 十一 十二".split()
    # Far-right vertical date spine
    vtxt(parts, 738, 68, str(now.year).translate(str.maketrans("0123456789", "零一二三四五六七八九")) + "年" if dated else "", 15, 22, weight=600)
    vtxt(parts, 738, 214, months[now.month - 1] + "月" if dated else "", 15, 22, weight=600)
    vtxt(parts, 738, 314, almanac.get("lunar", "农历待更新"), 15, 22, weight=600)

    # Big refined serif Date "11" in the right panel
    txt(parts, 624, 214, f"{now.day:02d}" if dated else "", 164, 700, "middle", family="Bodoni 72", ls="-4")
    txt(parts, 624, 248, now.strftime("%b  /  %a").upper() if dated else "", 12, 700, "middle", family="DIN Alternate", ls="3")

    # Red/Black traditional seal "宜" + vertical "独处"
    parts.append('<line x1="564" y1="274" x2="684" y2="274" stroke="black" stroke-width="1"/>')
    parts.append('<rect x="572" y="302" width="42" height="42" rx="4" fill="black"/>')
    txt(parts, 593, 333, "宜", 25, 700, "middle", fill="white", family="Songti SC")
    activity = almanac.get("yi", "待更")
    step = min(42, 115 // len(activity))
    vtxt(parts, 646, 326, activity, min(32, step), step, weight=700)
    txt(parts, 593, 376, "忌", 15, 600, "middle", family="Songti SC")
    txt(parts, 593, 398, almanac.get("ji", "待更"), 13, 500, "middle", family="Songti SC")

    # Left/Center (x=26..534): Vertical Chinese Quote reading Right-to-Left with delicate 乌丝栏 lines!
    cols = zip(quote_columns(poem.get("content", "今日诗句待更新")), (458, 386, 314, 242))
    # Delicate vertical book column rules
    for gx in (494, 422, 350, 278, 206):
        parts.append(f'<line x1="{gx}" y1="54" x2="{gx}" y2="394" stroke="black" stroke-width="0.9" stroke-dasharray="2 4"/>')

    for text_col, cx in cols:
        vtxt(parts, cx, 94, text_col, 27, 36, weight=700, family="Songti SC")

    # Author column on far left of quote (tucked lower, authentic book convention!)
    if poem:
        credit = f"{poem['author']}《{poem['origin']}》"
        step = min(22, 320 // len(credit))
        y = min(214, 390 - (len(credit) - 1) * step)
        vtxt(parts, 154, y, credit, min(15, step), step)

    # Quiet time & weather colophon in bottom-left corner
    parts.append('<line x1="52" y1="406" x2="508" y2="406" stroke="black" stroke-width="1"/>')
    txt(parts, 54, 438, now.strftime("%H:%M") if clock else "", 22, 700, family="DIN Alternate", ls="1.5")
    txt(parts, 456, 436, weather[0], 14, 600, "end", family="Songti SC")
    txt(parts, 506, 436, weather[1] + "C" if weather[1] else "", 15, 700, "end", family="DIN Alternate")

    parts.append("</svg>")
    return "".join(parts)
