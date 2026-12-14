from __future__ import annotations
import ctypes, io, math, os, sys, tempfile
from functools import lru_cache
from datetime import datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo
import cairosvg
from PIL import Image
from .common import ROOT, RUNTIME
from .data import forecast_hours, number

# Square dots with double-dot strokes, as approved on the physical device.
GLYPHS={
'0':['01111110','11111111']+['11000011']*8+['11111111','01111110'],
'1':['00001100','00011100','00111100','00001100','00001100','00001100','00001100','00001100','00001100','00001100','00111111','00111111'],
'2':['01111110','11111111','11000011','00000011','00000011','00001111','00111110','01111000','11100000','11000000','11111111','11111111'],
'3':['01111110','11111111','00000011','00000011','00000111','00111110','00111110','00000111','00000011','00000011','11111111','01111110'],
'4':['11000011']*5+['11111111']*2+['00000011']*5,
'5':['11111111','11111111','11000000','11000000','11111110','11111111','00000011','00000011','00000011','11000011','11111111','01111110'],
'6':['01111110','11111111','11000000','11000000','11111110','11111111','11000011','11000011','11000011','11000011','11111111','01111110'],
'7':['11111111','11111111','00000011','00000110','00000110','00001100','00001100','00011000','00011000','00110000','00110000','00110000'],
'8':['01111110','11111111','11000011','11000011','11000011','01111110','01111110','11000011','11000011','11000011','11111111','01111110'],
'9':['01111110','11111111','11000011','11000011','11000011','11111111','01111111','00000011','00000011','00000011','11111111','01111110'],
':':['00','00','11','11','00','00','00','00','11','11','00','00']}

DASHBOARD_FONT = 'MiSans VF'

@lru_cache(maxsize=1)
def load_dashboard_font():
    """Register the private font for Quartz, including headless launchd processes."""
    if sys.platform != 'darwin':
        return 'sans-serif'
    candidates = (ROOT/'runtime/fonts/MiSansVF.ttf', Path.home()/'Library/Fonts/MiSansVF.ttf')
    path = next((p for p in candidates if p.is_file()), None)
    if path is None:
        return 'PingFang SC'
    cf = ctypes.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
    ct = ctypes.CDLL('/System/Library/Frameworks/CoreText.framework/CoreText')
    cf.CFURLCreateFromFileSystemRepresentation.argtypes = [
        ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_bool]
    cf.CFURLCreateFromFileSystemRepresentation.restype = ctypes.c_void_p
    cf.CFRelease.argtypes = [ctypes.c_void_p]
    cf.CFRelease.restype = None
    ct.CTFontManagerRegisterFontsForURL.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p]
    ct.CTFontManagerRegisterFontsForURL.restype = ctypes.c_bool
    filename = os.fsencode(path)
    url = cf.CFURLCreateFromFileSystemRepresentation(None, filename, len(filename), False)
    if url:
        try:
            ct.CTFontManagerRegisterFontsForURL(url, 1, None)
        finally:
            cf.CFRelease(url)
    return DASHBOARD_FONT


class Canvas:
    def __init__(self, font=None):
        self.font=font
        self.parts=['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="480" viewBox="0 0 800 480"><rect width="800" height="480" fill="white"/>']
    def text(self,x,y,value,size=14,anchor='start',color='black'):
        font=self.font or ('PingFang SC' if any(ord(c)>0x4e00 for c in str(value)) else ('Helvetica' if size<=15 else 'Courier New'))
        self.parts.append(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="700" text-anchor="{anchor}" fill="{color}">{escape(str(value))}</text>')
    def rect(self,x,y,w,h,fill='black',stroke='none'):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{max(0,w)}" height="{max(0,h)}" fill="{fill}" stroke="{stroke}"/>')
    def line(self,x,y,x2,y2,width=1):self.parts.append(f'<path d="M{x} {y}L{x2} {y2}" stroke="black" stroke-width="{width}"/>')
    def icon(self,x,y,code,day=1,scale=1):
        self.parts.append(f'<g transform="translate({x} {y}) scale({scale})">')
        if code is None:self.text(15,28,'?',30)
        elif code==0:
            if day:
                self.parts.append('<circle cx="25" cy="23" r="12" fill="black"/>')
                for deg in range(0,360,45):
                    r=math.radians(deg);self.line(25+16*math.cos(r),23+16*math.sin(r),25+22*math.cos(r),23+22*math.sin(r),2)
            else:self.parts.append('<path d="M32 3A21 21 0 1 0 45 35A23 23 0 0 1 32 3Z" fill="black"/>')
        else:
            self.parts.append('<path d="M5 27C-3 26-1 14 7 13C7 1 24-3 31 8C43 3 52 12 49 20C58 28 50 35 43 35H10C1 35-3 29 5 27Z" fill="black"/>')
            if code in [45,48]:
                self.line(4,40,49,40,2);self.line(10,45,43,45,2)
            elif code>=95:self.parts.append('<path d="M25 30L17 43H26L21 54L38 37H28L32 30Z" fill="black"/>')
            elif 71<=code<=77 or code in (85,86):
                for dx in [10,26,42]:self.text(dx,49,'*',20)
            elif code>=51:
                for dx in [10,26,42]:self.line(dx,39,dx-4,48,2)
        self.parts.append('</g>')
    def svg(self):return ''.join(self.parts)+'</svg>'

def weather_label(code):
    if code==0:return '晴'
    if code in (1,2):return '多云'
    if code==3:return '阴'
    if code in (45,48):return '有雾'
    if code in (56,57,66,67):return '冻雨'
    if 51<=code<=65:return '有雨'
    if 71<=code<=77 or code in (85,86):return '有雪'
    if 80<=code<=82:return '阵雨'
    if code>=95:return '雷雨'
    return '暂无天气'

def reset_label(epoch,now):
    if not number(epoch):return '重置时间暂无'
    if epoch <= now.timestamp():return '重置待更新'
    try:
        reset = datetime.fromtimestamp(epoch, now.tzinfo)
    except (ValueError, OverflowError, OSError):
        return "重置时间暂无"
    fmt = '%H:%M' if reset.date() == now.date() else '%m/%d %H:%M'
    return reset.strftime(fmt) + ' 重置'

def dashboard_text(canvas, x, y, value, size, weight=500, anchor='start'):
    font = canvas.font or load_dashboard_font()
    canvas.parts.append(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>')


def widget(canvas, x, y, width, height):
    canvas.parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="18" fill="white" stroke="black" stroke-width="1.5"/>')


def draw_quota_panel(canvas, snapshot, now):
    codex = snapshot.get('usage') or {}
    google = snapshot.get('antigravity') or {}
    weekly = codex.get('data') or {}
    windows = google.get('data') or {}

    def percent(value):
        return f'{value:.0f}%' if number(value) else '--'

    used = weekly.get('used')
    groups = [
        ('Codex', codex, {'remaining': 100-used if number(used) else None,
                          'resets_at': weekly.get('resets_at')}, weekly.get('short') or {}),
        ('Antigravity', google, windows.get('gemini-weekly') or {}, windows.get('gemini-5h') or {}),
        ('Claude', google, windows.get('3p-weekly') or {}, windows.get('3p-5h') or {}),
    ]
    for y, (name, source, week, short) in zip((55, 190, 325), groups):
        left = week.get('remaining')
        dashboard_text(canvas, 552, y, name, 21, 700)
        if not number(left) and not number(short.get('remaining')):
            dashboard_text(canvas, 768, y, '暂无数据', 14, 400, 'end')
        elif not source.get('ok'):
            dashboard_text(canvas, 768, y, '缓存', 14, 400, 'end')
        for offset, label, window in ((29, '周剩余', week), (88, '5h 剩余', short)):
            remaining = window.get('remaining')
            dashboard_text(canvas, 552, y+offset, label, 15)
            dashboard_text(canvas, 660, y+offset, percent(remaining), 17, 600, 'end')
            reset = window.get('resets_at')
            if number(remaining) and number(reset):
                dashboard_text(canvas, 768, y+offset, reset_label(reset, now), 12, 400, 'end')
        bar_y = y+39
        canvas.parts.append(f'<rect x="552" y="{bar_y}" width="216" height="16" rx="4" fill="white" stroke="black" stroke-width="1.5"/>')
        if number(left) and left > 0:
            width = max(1, round(210*min(100,left)/100))
            canvas.parts.append(f'<rect x="555" y="{bar_y+3}" width="{width}" height="10" rx="2" fill="black"/>')


def clock_dots(time_text):
    dots = []
    column = 0
    for ch in time_text:
        glyph = GLYPHS[ch]
        for row, pattern in enumerate(glyph):
            for col, lit in enumerate(pattern):
                if lit == '1':
                    dots.append((((column+col)*558+50)//100, 82+(row*765+50)//100))
        column += len(glyph[0])+1
    xs = [x for x, y in dots]
    offset = (800-min(xs)-max(xs)-4)//2
    return [(x+offset,y) for x,y in dots]


def render_svg(snapshot,now):
    c=Canvas(load_dashboard_font());r=c.rect
    def t(x,y,value,size,weight=400,anchor='start'):
        dashboard_text(c,x,y,value,size,weight,anchor)

    c.parts.append('<defs><pattern id="paper-dots" width="7" height="7" patternUnits="userSpaceOnUse"><rect width="1" height="1"/></pattern></defs>')
    r(0,0,800,448,'url(#paper-dots)')
    for x in (16,276,536):
        widget(c,x,16,248,426)
    for y,market,currency in ((32,'HONG KONG','HKD'),(178,'UNITED STATES','USD')):
        c.parts.append(f'<rect x="30" y="{y}" width="220" height="23" rx="5"/>')
        c.text(38,y+16,market,13,color='white')
        c.text(242,y+16,currency,13,'end','white')
    rows=snapshot.get('quotes',[])
    fallback=[('小米集团','01810'),('美团','03690'),('QQQ','NASDAQ 100'),('特斯拉','TSLA'),('拼多多','PDD'),('BTC','USD / 24H')]
    for i in range(6):
        y = 82+58*i if i<2 else 228+58*(i-2)
        q=rows[i] if i<len(rows) else {};d=q.get('data') or {};price=d.get('price');change=d.get('change')
        t(32,y,q.get('name',fallback[i][0]),16,500)
        t(248,y,(f'{price:,.0f}' if i==5 else f'{price:,.2f}') if number(price) else '--',20,400,'end')
        ticker=q.get('ticker',fallback[i][1])
        if not q.get('ok'):ticker='缓存 · '+ticker if d else '暂无数据'
        t(32,y+20,ticker,15)
        t(248,y+20,f'{change:+.2f}%' if number(change) else '--',15,400,'end')
        if i in (0,2,3,4):
            r(32,y+29,216,2 if i==4 else 1)
    w=snapshot.get('weather') or {};wd=w.get('data') or {};cur=wd.get('current') or {}
    left,right=294,506
    t(left,55,now.strftime('%Y/%m/%d'),16,500)
    t(right,55,'周'+'一二三四五六日'[now.weekday()],16,500,'end')
    for x,y in clock_dots(now.strftime('%H:%M')):
        r(x,y,4,6)
    r(left,200,right-left,2)
    code=cur.get('weather_code')
    c.icon(left,233,code,cur.get('is_day',1),.82)
    label=weather_label(code) if number(code) else '暂无天气'
    t(348,262,label,20 if number(code) else 16,500)
    temp=cur.get('temperature_2m')
    t(right,272,f'{round(temp)}°' if number(temp) else '--',55,400,'end')
    humidity=cur.get('relative_humidity_2m');wind=cur.get('wind_speed_10m');direction=cur.get('wind_direction_10m')
    compass=['N','NE','E','SE','S','SW','W','NW'][int((direction+22.5)//45)%8] if number(direction) else '--'
    humidity_text=f'湿度 {round(humidity)}%' if number(humidity) else '湿度 --'
    t(left,312,humidity_text+(' · 缓存' if wd and not w.get('ok') else ''),14)
    t(right,312,f'{compass} {round(wind)} km/h' if number(wind) else '-- km/h',14,400,'end')
    hours=forecast_hours(wd,now) if wd.get('hourly') else []
    for i,cx in enumerate((311,370,430,489)):
        f=hours[i] if i<len(hours) else {}
        x,anchor = (left,'start') if i==0 else ((right,'end') if i==3 else (cx,'middle'))
        t(x,356,f.get('time','--:--'),13,400,anchor)
        c.icon(cx-14,367,f.get('code'),f.get('is_day',1),.55)
        t(cx,422,f"{round(f['temperature'])}°" if f else '--',16,400,'middle')
    draw_quota_panel(c,snapshot,now)
    failed=any(not q.get('ok') for q in rows) or not w.get('ok') or any(not (snapshot.get(k) or {}).get('ok') for k in ('usage','antigravity'))
    t(18,469,'更新 '+now.strftime('%H:%M')+(' · 部分数据离线' if failed else ' · 行情可能延迟'),13)
    # Expose quote date to distinguish closed-market data from a stalled refresh.
    hk=(rows[0].get('data') or {}).get('quote_at') if rows else None
    us=(rows[2].get('data') or {}).get('quote_at') if len(rows)>2 else None
    fmt=lambda v:datetime.fromtimestamp(v,ZoneInfo('Asia/Shanghai')).strftime('%m/%d') if v else '--'
    t(782,469,f'HK {fmt(hk)} / US {fmt(us)}',13,500,'end')
    return c.svg()

def write_frame(snapshot,now):
    svg=render_svg(snapshot,now);png=cairosvg.svg2png(bytestring=svg.encode())
    im=Image.open(io.BytesIO(png)).convert('L').point(lambda v:255 if v>=150 else 0).convert('1',dither=Image.Dither.NONE)
    out=io.BytesIO();im.save(out,format='PNG');blob=out.getvalue()
    RUNTIME.mkdir(parents=True,exist_ok=True)
    for name,data in [('dashboard.svg',svg.encode()),('dashboard.png',blob)]:
        fd,tmp=tempfile.mkstemp(dir=RUNTIME)
        with os.fdopen(fd,'wb') as f:f.write(data)
        os.replace(tmp,RUNTIME/name)
    return blob
