from datetime import date, datetime, timedelta
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import subprocess
import zlib

import pytest
from PIL import Image

from paper import art_content
from paper.art_clocks import bitmap, render_book, render_flip_clock
from paper.firmware_bridge import HEADER, make_handler

ROOT = Path(__file__).resolve().parents[1]
ATLAS = ROOT / "firmware/assets/art_clock.bin"


@pytest.fixture(scope="module")
def atlas(tmp_path_factory):
    if ATLAS.exists():
        return ATLAS
    from firmware.tools.build_art_clocks import build
    path = tmp_path_factory.mktemp("art") / "art_clock.bin"
    build(path)
    return path


def test_device_windows_for_every_minute(tmp_path, atlas):
    exe = tmp_path / "art-clock-test"
    subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-I", str(ROOT / "firmware/include"), str(ROOT / "tests/art_clock_test.cpp"),
                    "-o", str(exe)], check=True)
    subprocess.run([exe, atlas], check=True)


@pytest.mark.parametrize("page", ["book", "flip"])
def test_clock_patches_match_full_design(page, atlas):
    when = datetime(2026, 12, 11)
    weather = ("北京海淀 · 晴", "-6°")
    def frame(t, clock):
        if page == "book":
            return bitmap(render_book(t, weather, {}, clock=clock))
        return bitmap(render_flip_clock(t, weather, clock=clock))
    base = frame(when, False)
    atlas = atlas.read_bytes()
    # Exercise each emitted hour and minute patch against independent SVG rasterization.
    for n in range(60):
        dt = when.replace(hour=n%24, minute=n)
        pixels = base.copy()
        offset = 96000
        for kind, count, box in [
            ("flip",24,(80,128,352,352)), ("flip",60,(448,128,720,352)),
            ("book",24,(48,416,80,448)), ("book",60,(80,416,120,448)),
        ]:
            x,y,r,b = box
            size = (r-x)*(b-y)//8
            if page == kind:
                start = offset + size*(dt.hour if count==24 else dt.minute)
                pixels.paste(Image.frombytes("1",(r-x,b-y),atlas[start:start+size]), (x,y))
            offset += size*count
        assert pixels.tobytes() == frame(dt, True).tobytes()


def test_daily_cache_independent_failures_and_rollover(tmp_path, monkeypatch):
    path = tmp_path / "daily.json"
    today = date(2026,12,11)
    calls = []
    def poem(day):
        calls.append(day)
        if day != today:
            raise ValueError()
        return {"content":"春眠不觉晓，处处闻啼鸟。","author":"孟浩然","origin":"春晓"}
    monkeypatch.setattr(art_content, "fetch_poem", poem)
    monkeypatch.setattr(art_content, "fetch_almanac", lambda day: {"yi":"安床"})
    assert art_content.daily_content(today,path) == art_content.daily_content(today,path)
    assert calls == [today]
    tomorrow = today+timedelta(days=1)
    result = art_content.daily_content(tomorrow,path)
    assert "poem" not in result and result["almanac"]
    assert art_content.daily_content(tomorrow,path) == result
    assert calls == [today,tomorrow]


def test_book_typesetting_and_complete_credit():
    text = "山"*9 + "，春眠不觉晓。"
    cols = art_content.quote_columns(text)
    assert "".join(cols)==text and all(len(col)<=9 and col[0]!="，" for col in cols)
    with pytest.raises(ValueError):
        art_content.quote_columns("春"*37)
    svg = render_book(datetime(2026,12,11), ("",""), {"poem":{"content":"春眠不觉晓。",
                      "origin":"春晓","author":"孟浩然"}})
    for ch in "孟浩然︽春晓︾":
        assert f">{ch}</text>" in svg
    assert "加缪" not in svg


def test_authenticated_art_endpoints(tmp_path, monkeypatch):
    monkeypatch.setattr(art_content, "daily_content", lambda day: {})
    server = ThreadingHTTPServer(("127.0.0.1",0), make_handler("t"*40,tmp_path/"missing"))
    thread = Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        for route,magic in [("/book",b"BOK1"),("/flip",b"FLP1")]:
            for authorized in (False, True):
                client = HTTPConnection(*server.server_address)
                headers = {"Accept-Encoding":"deflate"}
                if authorized:
                    headers["Authorization"] = "Bearer " + "t"*40
                client.request("GET",route,headers=headers)
                res = client.getresponse()
                payload = res.read()
                client.close()
                assert res.status == (200 if authorized else 401)
                if authorized:
                    packet = zlib.decompress(payload)
                    assert HEADER.unpack_from(packet)[:3] == (magic,800,480)
                    assert len(packet)==48024
                    assert HEADER.unpack_from(packet)[-1]==zlib.crc32(packet[24:],zlib.crc32(packet[:20]))
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_weather_remains_current_through_normal_poll_interval():
    from paper.art_clocks import weather_fields
    sample = {"weather": {"ok": True, "fetched_at": 1000, "data": {
        "current": {"temperature_2m": 0, "weather_code": 0}}}}
    assert weather_fields(sample, 1900) == ("当地 · 晴", "0°")
    assert "缓存" in weather_fields(sample, 1901)[0]
    sample["weather"]["ok"] = False
    assert "缓存" in weather_fields(sample, 1000)[0]
