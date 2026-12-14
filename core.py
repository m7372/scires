# -*- coding: utf-8 -*-
"""Data layer for Alameeere Scores: fast, parallel scraping of YSSCORES."""
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin

import requests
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

_session = requests.Session()
_session.headers.update(HEADERS)
_adapter = requests.adapters.HTTPAdapter(pool_connections=8, pool_maxsize=8, max_retries=1)
_session.mount("https://", _adapter)
_session.mount("http://", _adapter)

_WS = re.compile(r"\s+")


def _clean(text: str) -> str:
    return _WS.sub(" ", text or "").strip()


def fetch_html(url: str) -> BeautifulSoup:
    resp = _session.get(url, timeout=TIMEOUT)
    resp.raise_for_status()
    if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
        resp.encoding = "utf-8"
    return BeautifulSoup(resp.text, "html.parser")


def infer_match_status(text: str) -> str:
    if "الشوط الثاني" in text:
        return "second_half"
    if "الشوط الأول" in text:
        return "first_half"
    if "انتهت المباراة" in text:
        return "finished"
    return "upcoming"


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
                                           "score": sc, "status": infer_match_status(txt)})
            elif "/ar/news/" in href and "Download-Yalla-Shoot-App" not in href:
                if len(txt) > 10:
                    seen.add(href)
                    out["news"].append({"url": href, "title": txt})
            elif "/ar/video/" in href or "youtube.com/watch" in href or "/status/" in href:
                seen.add(href)
                out["videos"].append({"url": href, "title": txt or href})
            elif "/ar/player/" in href:
                if txt:
                    seen.add(href)
                    out["transfers"].append({"url": href, "title": txt})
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


def resolve_video_targets(page_url: str) -> list:
    targets = [page_url]
    if any(h in page_url for h in ("youtube.com", "youtu.be", "x.com", "twitter.com")):
        return targets
    soup = _fetch_quiet(page_url)
    if soup is None:
        return targets
    found = [f["src"] for f in soup.find_all("iframe", src=True)]
    for video in soup.find_all("video"):
        if video.get("src"):
            found.append(video["src"])
        found += [s["src"] for s in video.find_all("source", src=True)]
    found += [a["href"] for a in soup.find_all("a", href=True)
              if any(h in a["href"] for h in ("youtube.com/watch", "youtu.be/", "x.com/", "twitter.com/", ".mp4", ".m3u8"))]
    for src in found:
        full = urljoin(page_url, src)
        if full not in targets:
            targets.insert(0, full)
    return targets


def download_video_from_url(page_url: str, label: str = "video", output_dir=None) -> Path:
    # Imported only when needed: yt-dlp is large and slowed down app start.
    try:
        import yt_dlp
    except ImportError:
        raise RuntimeError("ميزة التنزيل غير متاحة في هذه النسخة.")

    target_dir = Path(output_dir) if output_dir else Path("downloads")
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r'[\\/*?:"<>|]+', "_", label).strip()[:60] or "video"
    opts = {
        "outtmpl": str(target_dir / f"{safe_name}_%(id)s.%(ext)s"),
        # Single-file formats: Android has no ffmpeg to merge separate audio/video.
        "format": "best[ext=mp4][acodec!=none][vcodec!=none]/best[acodec!=none][vcodec!=none]/best",
        "noplaylist": True,
        "http_headers": HEADERS,
        "quiet": True,
        "no_warnings": True,
    }
    last = None
    for target in resolve_video_targets(page_url):
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([target])
            return target_dir
        except Exception as exc:
            last = exc
    raise RuntimeError("تعذر تنزيل الفيديو من هذا الرابط." + (f" ({str(last)[:60]})" if last else ""))
