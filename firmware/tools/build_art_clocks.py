"""Bake design-faithful local clock patches. Run at the project root on macOS."""
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from paper.art_clocks import bitmap, render_book, render_flip_clock

def build(path=ROOT / "firmware/assets/art_clock.bin"):
    day = datetime(2026, 12, 11)
    weather = ("天气待更新", "")
    data = bytearray()
    data.extend(bitmap(render_flip_clock(day, weather, clock=False, dated=False)).tobytes())
    data.extend(bitmap(render_book(day, weather, {}, clock=False, dated=False)).tobytes())
    # Each row is byte aligned. Coordinates also define the firmware blit windows.
    for render, box, count, hour in [
        (render_flip_clock, (80,128,352,352), 24, True),
        (render_flip_clock, (448,128,720,352), 60, False),
        (render_book, (48,416,80,448), 24, True),
        (render_book, (80,416,120,448), 60, False),
    ]:
        for n in range(count):
            t = day.replace(hour=n if hour else 0, minute=0 if hour else n)
            svg = render(t, weather) if render is render_flip_clock else render(t, weather, {})
            data.extend(bitmap(svg).crop(box).tobytes())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

if __name__ == "__main__":
    build()
