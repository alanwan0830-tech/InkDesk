"""Date-scoped, independently retryable network content for the book clock."""
from __future__ import annotations

from datetime import date
import re
from threading import Lock
import time

import requests

from .common import RUNTIME, atomic_json, read_json

POEM_URL = "https://v1.jinrishici.com/all.json"
_lock = Lock()
_CLOSING = "，。！？；：、）》」』”’"


def quote_columns(text):
    """Prefer complete clauses and keep closing punctuation with its text."""
    clauses = re.findall(r"[^，。！？；：、]+[，。！？；：、]*", text)
    columns = []
    for clause in clauses:
        while len(clause) > 9:
            cut = 9
            while cut > 1 and (clause[cut] in _CLOSING or clause[cut-1] in "（《「『“‘"):
                cut -= 1
            columns.append(clause[:cut])
            clause = clause[cut:]
        if clause:
            columns.append(clause)
    if len(columns) > 4 or "".join(columns) != text:
        raise ValueError("Quote exceeds book area")
    return columns


def fetch_poem(day):
    response = requests.get(POEM_URL, params={"date": day.isoformat()}, timeout=4)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict):
        raise ValueError("Invalid poem")
    fields = {}
    for key in ("content", "author", "origin"):
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or len(value) > 80:
            raise ValueError("Incomplete poem credit")
        fields[key] = value.strip()
    if len(fields["author"]) + len(fields["origin"]) > 26:
        raise ValueError("Credit exceeds book area")
    quote_columns(fields["content"])
    return {**fields, "source": POEM_URL}


def fetch_almanac(day):
    url = day.strftime("https://www.huangli.com/huangli/%Y/%m_%d.html")
    response = requests.get(url, timeout=4)
    response.raise_for_status()
    page = response.content.decode("utf-8")
    stamp = re.search(r"<h3>公历\s+(\d+)年(\d+)月(\d+)日", page)
    if not stamp or date(*map(int, stamp.groups())) != day:
        raise ValueError("Almanac date mismatch")
    def field(pattern):
        match = re.search(pattern, page)
        if not match:
            raise ValueError("Missing almanac field")
        return match[1]
    lunar = "".join(field(fr'<h2 class="lunar-{key}">([\u3400-\u9fff]{{1,4}})</h2>') for key in ("month", "day"))
    result = {"lunar": lunar, "source": url}
    for key, label in (("yi", "宜"), ("ji", "忌")):
        result[key] = field(fr'<h3[^>]*>{label}</h3>\s*<div class="day-yi">\s*<span>([\u3400-\u9fff]{{1,6}})</span>')
    return result


def daily_content(day, path=RUNTIME / "cache" / "book-clock.json"):
    with _lock:
        cache = read_json(path, {})
        if not isinstance(cache, dict) or cache.get("date") != day.isoformat():
            cache = {"date": day.isoformat()}
        for key, fetch in (("poem", fetch_poem), ("almanac", fetch_almanac)):
            if key in cache or time.time() < cache.get(key + "_retry", 0):
                continue
            try:
                cache[key] = fetch(day)
            except (requests.RequestException, ValueError):
                cache[key + "_retry"] = time.time() + 180
            atomic_json(path, cache)
        return cache
