# -*- coding: utf-8 -*-
"""Data layer for Alameeere Scores: fast, parallel scraping of YSSCORES."""
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin

import gzip
import ssl
import json
from urllib.parse import quote
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup
BASE_URL = "https://www.ysscores.com"
ENDPOINTS = {
    "fixtures": f"{BASE_URL}/ar/fixtures",
    "home": f"{BASE_URL}/ar/home",
    "news": f"{BASE_URL}/ar/news",
    "video": f"{BASE_URL}/ar/video",
    "transfer": f"{BASE_URL}/ar/transfer",
    "rank": f"{BASE_URL}/ar/rank",
}
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
    ),
    "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
}
TIMEOUT = 12

# Standard library only: requests pulled in compiled helper libraries that
# were built for the wrong processor and broke every network call on Android.
try:
    import certifi
    _CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    _CTX = ssl.create_default_context()


def http_get(url: str, headers=None, timeout=TIMEOUT) -> bytes:
    h = dict(HEADERS)
    h["Accept-Encoding"] = "gzip"
    h.update(headers or {})
    url = quote(url, safe=":/?&=%#+,;@!$*'()~")  # Arabic paths in news links
    with urlopen(Request(url, headers=h), timeout=timeout, context=_CTX) as resp:
        data = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
        return data


def http_json(url: str, headers=None, timeout=15):
    return json.loads(http_get(url, headers, timeout).decode("utf-8"))


_WS = re.compile(r"\s+")


def _clean(text: str) -> str:
    return _WS.sub(" ", text or "").strip()


def fetch_html(url: str) -> BeautifulSoup:
    return BeautifulSoup(http_get(url).decode("utf-8", "replace"), "html.parser")


def infer_match_status(text: str) -> str:
    if "الشوط الثاني" in text:
        return "second_half"
    if "الشوط الأول" in text:
        return "first_half"
    if "انتهت المباراة" in text:
        return "finished"
    return "upcoming"


_TIME = re.compile(r"(\d{1,2}:\d{2})\s*([صم])")
_DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


def match_center(text: str, score: str) -> str:
    if score:
        return score
    m = _TIME.search(text)
    return f"{m.group(1)} {m.group(2)}" if m else "VS"


def split_news(text: str):
    """'Title 2026-12-14 summary...' -> (title, date, summary)."""
    m = _DATE.search(text)
    if not m:
        return text, "", ""
    return text[:m.start()].strip(), m.group(1), text[m.end():].strip()


_SPLIT = re.compile(r"(?:الشوط الأول|الشوط الثاني|نهاية الشوط الأول|انتهت المباراة|\d+\s*-\s*\d+|\d{1,2}:\d{2}\s*[صم])")
_SCORE = re.compile(r"(\d+\s*-\s*\d+)")


def parse_match_text(raw_text: str):
    clean = _clean(raw_text)
    m = _SCORE.search(clean)
    score = m.group(1).replace(" ", "") if m else ""
    parts = _SPLIT.split(clean, maxsplit=1)
    team1 = parts[0].strip() if parts and parts[0].strip() else clean
    team2 = parts[-1].strip() if len(parts) > 1 and parts[-1].strip() else ""
    return team1, team2, score


def _fetch_quiet(url):
    try:
        return fetch_html(url)
    except Exception:
        return None


def live_fetch_feed() -> dict:
    out = {k: [] for k in ("matches", "news", "videos", "transfers", "rankings")}
    seen = set()

    # All pages are downloaded in parallel instead of one after another.
    with ThreadPoolExecutor(max_workers=len(ENDPOINTS)) as pool:
        pages = list(pool.map(_fetch_quiet, ENDPOINTS.values()))

    for soup in pages:
        if soup is None:
            continue
        for a in soup.find_all("a", href=True):
            href = urljoin(BASE_URL, a["href"].strip())
            if href in seen:
                continue
            txt = _clean(a.get_text(" ", strip=True))

            if "/ar/match/" in href and not href.endswith("-live"):
                if txt:
                    seen.add(href)
                    t1, t2, sc = parse_match_text(txt)
                    out["matches"].append({"url": href, "text": txt, "team1": t1, "team2": t2,
                                           "score": sc, "center": match_center(txt, sc),
                                           "status": infer_match_status(txt)})
            elif "/ar/news/" in href and "Download-Yalla-Shoot-App" not in href:
                if len(txt) > 10:
                    seen.add(href)
                    title, date, summary = split_news(txt)
                    out["news"].append({"url": href, "title": title or txt, "date": date, "summary": summary})
            elif "/ar/video/" in href or "youtube.com/watch" in href or "/status/" in href:
                seen.add(href)
                out["videos"].append({"url": href, "title": txt or href})
            elif "/ar/player/" in href:
                if txt:
                    seen.add(href)
                    m = _DATE.search(txt)
                    out["transfers"].append({"url": href, "title": _DATE.sub("", txt).strip(),
                                             "date": m.group(1) if m else ""})
            elif "/ar/rank/" in href or "/ar/championship/" in href:
                if txt:
                    seen.add(href)
                    out["rankings"].append({"url": href, "name": txt})
    return out


def get_feed_data() -> dict:
    live = live_fetch_feed()
    if any(live.values()):
        return live
    raise RuntimeError("تعذر جلب البيانات من الشبكة.")


def extract_article_content(url: str):
    soup = fetch_html(url)
    title_el = soup.find("h1")
    title = title_el.get_text(" ", strip=True) if title_el else ""
    for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
        tag.decompose()
    container = soup.find("article") or soup.find(
        "div", class_=re.compile(r"(news|article|content|body|details)", re.I)) or soup.body
    paragraphs = []
    if container:
        for p in container.find_all(["p", "h2", "h3"]):
            txt = _clean(p.get_text(" ", strip=True))
            if len(txt) > 25 and txt not in paragraphs:
                paragraphs.append(txt)
    body = "\n\n".join(paragraphs[:40]) if paragraphs else "تعذر استخراج نص الخبر من الصفحة."
    return title, body


def extract_match_details(url: str) -> dict:
    soup = fetch_html(url)
    for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
        tag.decompose()
    title_el = soup.find("h1")
    title = title_el.get_text(" ", strip=True) if title_el else ""
    lines, seen = [], set()
    for el in soup.find_all(["h1", "h2", "h3", "span", "div", "p", "li"]):
        if el.find(["div", "p", "ul", "table"]):
            continue
        txt = _clean(el.get_text(" ", strip=True))
        if 2 <= len(txt) <= 140 and txt not in seen:
            seen.add(txt)
            lines.append(txt)
            if len(lines) >= 35:
                break
    targets = [urljoin(url, f["src"]) for f in soup.find_all("iframe", src=True)]
    for video in soup.find_all("video"):
        if video.get("src"):
            targets.append(urljoin(url, video["src"]))
        targets += [urljoin(url, s["src"]) for s in video.find_all("source", src=True)]
    return {"title": title, "lines": lines, "video_targets": list(dict.fromkeys(targets))}


_YT_EMBED = re.compile(r"youtube(?:-nocookie)?\.com/embed/([\w-]{6,})")


def _watchable(url: str) -> bool:
    u = url.lower()
    return ("youtube.com/watch" in u or "youtu.be/" in u or "/embed/" in u
            or ("x.com/" in u or "twitter.com/" in u) and "/status/" in u
            or u.split("?")[0].endswith((".mp4", ".m3u8", ".webm")))


def resolve_video_targets(page_url: str) -> list:
    """Real video links behind a YSSCORES video page, best first."""
    if _watchable(page_url):
        return [page_url]
    soup = _fetch_quiet(page_url)
    found = []
    if soup is not None:
        found = [f["src"] for f in soup.find_all("iframe", src=True)]
        for video in soup.find_all("video"):
            if video.get("src"):
                found.append(video["src"])
            found += [s["src"] for s in video.find_all("source", src=True)]
        found += [a["href"] for a in soup.find_all("a", href=True)]
    out = []
    for src in found:
        full = urljoin(page_url, src)
        m = _YT_EMBED.search(full)
        if m:
            full = f"https://www.youtube.com/watch?v={m.group(1)}"
        if _watchable(full) and full not in out:
            out.append(full)
    return out + [page_url]


def resolve_direct_video(page_url: str, label: str = "video"):
    """Returns (url, is_file). is_file=True means it can be downloaded directly."""
    url = resolve_video_targets(page_url)[0]
    is_file = url.lower().split("?")[0].endswith((".mp4", ".webm"))
    return url, is_file
