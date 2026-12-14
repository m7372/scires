import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from colorama import Fore, Style, init

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

init(autoreset=True)

AUTHOR_HANDLE = "@ASTAAKG"
AUTHOR_CHANNEL = "t.me/ASTA_DEV1"
DOWNLOAD_DIR = Path("downloads")

BASE_URL = "https://www.ysscores.com"
ENDPOINTS = {
    "home": f"{BASE_URL}/ar/home",
    "fixtures": f"{BASE_URL}/ar/fixtures",
    "news": f"{BASE_URL}/ar/news",
    "video": f"{BASE_URL}/ar/video",
    "transfer": f"{BASE_URL}/ar/transfer",
    "rank": f"{BASE_URL}/ar/rank",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
}

STATUS_PATTERNS = [
    ("second_half", "الشوط الثاني", f"{Fore.RED}{Style.BRIGHT}[الشوط الثاني - مباشر]{Style.RESET_ALL}"),
    ("first_half", "الشوط الأول", f"{Fore.GREEN}{Style.BRIGHT}[الشوط الأول - مباشر]{Style.RESET_ALL}"),
    ("finished", "انتهت المباراة", f"{Fore.BLUE}[انتهت]{Style.RESET_ALL}"),
]


def clear_screen() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def print_banner() -> None:
    border = f"{Fore.CYAN}{'=' * 70}{Style.RESET_ALL}"
    print(border)
    print(f"{Fore.GREEN}{Style.BRIGHT}   YSSCORES DIRECT LIVE CLIENT  |  جلب مباشر وقراءة وتنزيل كورة{Style.RESET_ALL}")
    print(f"{Fore.YELLOW}   Credits: {Fore.WHITE}{AUTHOR_HANDLE}  {Fore.MAGENTA}|  {Fore.WHITE}{AUTHOR_CHANNEL}{Style.RESET_ALL}")
    print(border)


def fetch_html(url: str) -> BeautifulSoup:
    resp = requests.get(url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"
    return BeautifulSoup(resp.text, "html.parser")


def infer_match_status(text: str) -> tuple[str, str]:
    for key, marker, badge in STATUS_PATTERNS:
        if marker in text:
            return key, badge
    return "upcoming", f"{Fore.YELLOW}[قادمة]{Style.RESET_ALL}"


def parse_match_text(raw_text: str) -> tuple[str, str, str]:
    clean = re.sub(r"\s+", " ", raw_text).strip()
    score_match = re.search(r"(\d+\s*-\s*\d+)", clean)
    score = score_match.group(1).replace(" ", "") if score_match else ""
    parts = re.split(r"(?:الشوط الأول|الشوط الثاني|نهاية الشوط الأول|انتهت المباراة|\d+\s*-\s*\d+|\d{1,2}:\d{2}\s*[صم])", clean, maxsplit=1)
    team1 = parts[0].strip() if parts and parts[0].strip() else clean
    team2 = parts[-1].strip() if len(parts) > 1 and parts[-1].strip() else ""
    return team1, team2, score


def live_fetch_feed() -> dict:
    matches = []
    news = []
    videos = []
    transfers = []
    rankings = []

    seen_match_urls = set()
    seen_news_urls = set()
    seen_video_urls = set()
    seen_transfer_urls = set()
    seen_rank_urls = set()

    for key in ("fixtures", "home", "news", "video", "transfer", "rank"):
        url = ENDPOINTS[key]
        try:
            soup = fetch_html(url)
        except Exception:
            continue

        for a in soup.find_all("a", href=True):
            href = urljoin(BASE_URL, a["href"].strip())
            txt = re.sub(r"\s+", " ", a.get_text(" ", strip=True)).strip()

            if "/ar/match/" in href and not href.endswith("-live"):
                if href not in seen_match_urls and txt:
                    seen_match_urls.add(href)
                    st_key, _ = infer_match_status(txt)
                    t1, t2, sc = parse_match_text(txt)
                    matches.append({
                        "url": href,
                        "text": txt,
                        "team1": t1,
                        "team2": t2,
                        "score": sc,
                        "status": st_key,
                    })

            elif "/ar/news/" in href and "Download-Yalla-Shoot-App" not in href:
                if href not in seen_news_urls and len(txt) > 10:
                    seen_news_urls.add(href)
                    news.append({"url": href, "title": txt, "raw": txt})

            elif "/ar/video/" in href or "youtube.com/watch" in href or "/status/" in href:
                if href not in seen_video_urls:
                    seen_video_urls.add(href)
                    videos.append({"url": href, "title": txt or href, "raw": txt})

            elif "/ar/player/" in href:
                if href not in seen_transfer_urls and txt:
                    seen_transfer_urls.add(href)
                    transfers.append({"url": href, "title": txt, "raw": txt})

            elif "/ar/rank/" in href or "/ar/championship/" in href:
                if href not in seen_rank_urls and txt:
                    seen_rank_urls.add(href)
                    rankings.append({"url": href, "name": txt})

    return {
        "matches": matches,
        "news": news,
        "videos": videos,
        "transfers": transfers,
        "rankings": rankings,
    }


def load_fallback_json(path: Path) -> dict | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, dict) else None


def get_feed_data(optional_json: Path | None = None) -> dict:
    print(f"{Fore.CYAN}[*] جاري الاتصال المباشر بالمصدر وجلب أحدث البيانات...{Style.RESET_ALL}")
    live = live_fetch_feed()
    has_any = any(len(live.get(k, [])) > 0 for k in ("matches", "news", "videos", "transfers", "rankings"))
    if has_any:
        return live

    if optional_json:
        fb = load_fallback_json(optional_json)
        if fb:
            print(f"{Fore.YELLOW}[!] تعذر الجلب المباشر حالياً؛ تم الاعتماد على النسخة الاحتياطية: {optional_json}{Style.RESET_ALL}")
            return fb

    raise RuntimeError("تعذر جلب البيانات من الشبكة ولا يوجد ملف احتياطي صالح.")


def extract_article_content(url: str) -> tuple[str, str]:
    soup = fetch_html(url)
    title_el = soup.find("h1")
    title = title_el.get_text(" ", strip=True) if title_el else ""

    for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
        tag.decompose()

    article = soup.find("article") or soup.find(
        "div", class_=re.compile(r"(news|article|content|body|details)", re.I)
    )
    container = article if article else soup.body
    paragraphs = []
    if container:
        for p in container.find_all(["p", "h2", "h3"]):
            txt = re.sub(r"\s+", " ", p.get_text(" ", strip=True)).strip()
            if len(txt) > 25 and txt not in paragraphs:
                paragraphs.append(txt)

    body = "\n\n".join(paragraphs) if paragraphs else "تعذر استخراج نص المقال من بنية الصفحة الحالية."
    return title, body


def extract_match_details(url: str) -> dict:
    soup = fetch_html(url)
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()

    title_el = soup.find("h1")
    title = title_el.get_text(" ", strip=True) if title_el else ""

    lines = []
    seen = set()
    for el in soup.find_all(["h1", "h2", "h3", "span", "div", "p", "li"]):
        if el.find(["div", "p", "ul", "table"]):
            continue
        txt = re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()
        if 2 <= len(txt) <= 140 and txt not in seen:
            seen.add(txt)
            lines.append(txt)

    video_targets = []
    for iframe in soup.find_all("iframe", src=True):
        video_targets.append(urljoin(url, iframe["src"]))
    for video in soup.find_all("video"):
        if video.get("src"):
            video_targets.append(urljoin(url, video["src"]))
        for src in video.find_all("source", src=True):
            video_targets.append(urljoin(url, src["src"]))

    return {
        "title": title,
        "lines": lines[:35],
        "video_targets": list(dict.fromkeys(video_targets)),
    }


def resolve_video_targets(page_url: str) -> list[str]:
    targets = [page_url]
    if any(host in page_url for host in ("youtube.com", "youtu.be", "x.com", "twitter.com")):
        return targets

    try:
        soup = fetch_html(page_url)
        for iframe in soup.find_all("iframe", src=True):
            full = urljoin(page_url, iframe["src"])
            if full not in targets:
                targets.insert(0, full)
        for video in soup.find_all("video"):
            if video.get("src"):
                full = urljoin(page_url, video["src"])
                if full not in targets:
                    targets.insert(0, full)
            for src in video.find_all("source", src=True):
                full = urljoin(page_url, src["src"])
                if full not in targets:
                    targets.insert(0, full)
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if any(h in href for h in ("youtube.com/watch", "youtu.be/", "x.com/", "twitter.com/", ".mp4", ".m3u8")):
                full = urljoin(page_url, href)
                if full not in targets:
                    targets.insert(0, full)
    except Exception:
        pass

    return targets


def download_video_from_url(page_url: str, label: str = "video", output_dir: Path | None = None) -> Path:
    if yt_dlp is None:
        raise RuntimeError("ميزة التنزيل تحتاج مكتبة yt-dlp، وهي غير متاحة في هذه النسخة من التطبيق.")

    target_dir = Path(output_dir) if output_dir else DOWNLOAD_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r'[\\/*?:"<>|]+', "_", label).strip()[:60] or "match_video"
    out_tmpl = str(target_dir / f"{safe_name}_%(id)s.%(ext)s")

    print(f"{Fore.CYAN}[*] جاري فحص رابط الفيديو وتنزيله إلى: {target_dir.resolve()}{Style.RESET_ALL}")
    candidates = resolve_video_targets(page_url)

    ydl_opts = {
        "outtmpl": out_tmpl,
        "format": "bestvideo+bestaudio/best",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "http_headers": HEADERS,
        "quiet": False,
    }

    for target in candidates:
        print(f"{Fore.YELLOW}[>] محاولة التحميل من: {target}{Style.RESET_ALL}")
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([target])
            print(f"{Fore.GREEN}{Style.BRIGHT}[+] اكتمل التنزيل داخل: {target_dir.resolve()}{Style.RESET_ALL}")
            return target_dir
        except Exception as exc:
            print(f"{Fore.RED}[!] فشلت المحاولة: {exc}{Style.RESET_ALL}")

    raise RuntimeError("تعذر تنزيل الفيديو تلقائياً من هذا الرابط أو أن المصدر لا يدعم yt-dlp.")


def handle_news(news: list) -> None:
    print(f"\n{Fore.MAGENTA}{Style.BRIGHT}--- الأخبار المباشرة ({len(news)}) ---{Style.RESET_ALL}")
    if not news:
        print(f"{Fore.RED}لا توجد أخبار متاحة حالياً.{Style.RESET_ALL}")
        return

    for idx, item in enumerate(news[:40], start=1):
        title = item.get("title") or item.get("raw") or "(بدون عنوان)"
        print(f"{Fore.WHITE}{idx:02d}. {Fore.MAGENTA}{title[:95]}{Style.RESET_ALL}")

    raw_idx = input(f"\n{Fore.CYAN}أدخل رقم الخبر لقراءة نصه الكامل (أو Enter للرجوع): {Style.RESET_ALL}").strip()
    if not raw_idx.isdigit():
        return
    choice = int(raw_idx)
    shown = news[:40]
    if not (1 <= choice <= len(shown)):
        print(f"{Fore.RED}رقم خارج النطاق.{Style.RESET_ALL}")
        return

    selected = shown[choice - 1]
    url = selected.get("url", "")
    print(f"\n{Fore.YELLOW}[*] جاري جلب محتوى الخبر...{Style.RESET_ALL}")
    try:
        page_title, body = extract_article_content(url)
        print(f"\n{Fore.CYAN}{'=' * 70}{Style.RESET_ALL}")
        print(f"{Fore.GREEN}{Style.BRIGHT}{page_title or selected.get('title', '')}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}{'-' * 70}{Style.RESET_ALL}")
        print(f"{Fore.WHITE}{body}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}{'=' * 70}{Style.RESET_ALL}")
    except Exception as exc:
        print(f"{Fore.RED}[خطأ] {exc}{Style.RESET_ALL}")


def handle_matches(matches: list, query: str = "") -> None:
    q = query.strip().lower()
    filtered = [
        m for m in matches
        if isinstance(m, dict)
        and (not q or q in f"{m.get('team1', '')} {m.get('team2', '')} {m.get('text', '')}".lower())
    ]

    print(f"\n{Fore.GREEN}{Style.BRIGHT}--- المباريات ({len(filtered)}) ---{Style.RESET_ALL}")
    if not filtered:
        print(f"{Fore.RED}لا توجد مباريات مطابقة.{Style.RESET_ALL}")
        return

    shown = filtered[:50]
    for idx, m in enumerate(shown, start=1):
        _, badge = infer_match_status(f"{m.get('status', '')} {m.get('text', '')}")
        t1 = m.get("team1") or "فريق 1"
        t2 = m.get("team2") or "فريق 2"
        score = f" {Fore.MAGENTA}({m['score']}){Style.RESET_ALL}" if m.get("score") else ""
        print(f"{Fore.WHITE}{idx:02d}. {badge} {Fore.GREEN}{t1}{Style.RESET_ALL} vs {Fore.GREEN}{t2}{Style.RESET_ALL}{score} {Fore.LIGHTBLACK_EX}| {m.get('text', '')}{Style.RESET_ALL}")

    raw_idx = input(f"\n{Fore.CYAN}أدخل رقم المباراة لعرض تفاصيلها الكاملة (أو Enter للرجوع): {Style.RESET_ALL}").strip()
    if not raw_idx.isdigit():
        return
    choice = int(raw_idx)
    if not (1 <= choice <= len(shown)):
        print(f"{Fore.RED}رقم خارج النطاق.{Style.RESET_ALL}")
        return

    selected = shown[choice - 1]
    url = selected.get("url", "")
    print(f"\n{Fore.YELLOW}[*] جاري جلب تفاصيل المباراة...{Style.RESET_ALL}")
    try:
        details = extract_match_details(url)
        print(f"\n{Fore.CYAN}{'=' * 70}{Style.RESET_ALL}")
        print(f"{Fore.GREEN}{Style.BRIGHT}{details['title'] or selected.get('text', '')}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}{'-' * 70}{Style.RESET_ALL}")
        for line in details["lines"]:
            print(f"{Fore.WHITE}• {line}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}{'=' * 70}{Style.RESET_ALL}")

        if details["video_targets"]:
            print(f"{Fore.YELLOW}تم العثور على {len(details['video_targets'])} فيديو/مشغل داخل صفحة المباراة.{Style.RESET_ALL}")
            dl = input(f"{Fore.CYAN}هل تريد تنزيل الفيديو على جهازك؟ (y/n): {Style.RESET_ALL}").strip().lower()
            if dl == "y":
                label = f"{selected.get('team1', 'team1')}_vs_{selected.get('team2', 'team2')}"
                download_video_from_url(url, label=label)
    except Exception as exc:
        print(f"{Fore.RED}[خطأ] {exc}{Style.RESET_ALL}")


def handle_videos(videos: list) -> None:
    print(f"\n{Fore.BLUE}{Style.BRIGHT}--- الفيديوهات ({len(videos)}) ---{Style.RESET_ALL}")
    if not videos:
        print(f"{Fore.RED}لا توجد فيديوهات متاحة حالياً.{Style.RESET_ALL}")
        return

    shown = videos[:40]
    for idx, v in enumerate(shown, start=1):
        title = v.get("title") or v.get("raw") or v.get("url") or "(فيديو)"
        print(f"{Fore.WHITE}{idx:02d}. {Fore.BLUE}{title[:95]}{Style.RESET_ALL}")

    raw_idx = input(f"\n{Fore.CYAN}أدخل رقم الفيديو لتنزيله على جهازك (أو Enter للرجوع): {Style.RESET_ALL}").strip()
    if not raw_idx.isdigit():
        return
    choice = int(raw_idx)
    if not (1 <= choice <= len(shown)):
        print(f"{Fore.RED}رقم خارج النطاق.{Style.RESET_ALL}")
        return

    selected = shown[choice - 1]
    url = selected.get("url", "")
    title = selected.get("title") or f"video_{choice}"
    download_video_from_url(url, label=title)


def main() -> None:
    optional_json = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    try:
        data = get_feed_data(optional_json)
    except Exception as exc:
        print(f"{Fore.RED}[خطأ] {exc}{Style.RESET_ALL}")
        sys.exit(1)

    matches = data.get("matches") if isinstance(data.get("matches"), list) else []
    news = data.get("news") if isinstance(data.get("news"), list) else []
    videos = data.get("videos") if isinstance(data.get("videos"), list) else []

    while True:
        clear_screen()
        print_banner()
        print(f"{Fore.LIGHTBLACK_EX}الوضع: اتصال مباشر عبر الشبكة | مجلد التحميلات: {DOWNLOAD_DIR.resolve()}{Style.RESET_ALL}\n")
        print(f"{Fore.WHITE}[1]{Fore.GREEN} المباريات (عرض + تفاصيل كاملة + تنزيل فيديو) [{len(matches)}]")
        print(f"{Fore.WHITE}[2]{Fore.CYAN} بحث عن مباراة / فريق")
        print(f"{Fore.WHITE}[3]{Fore.MAGENTA} الأخبار (عرض + قراءة نص الخبر الكامل) [{len(news)}]")
        print(f"{Fore.WHITE}[4]{Fore.BLUE} الفيديوهات (عرض + تنزيل على الجهاز) [{len(videos)}]")
        print(f"{Fore.WHITE}[5]{Fore.YELLOW} تحديث البيانات الآن")
        print(f"{Fore.WHITE}[6]{Fore.WHITE} تنزيل فيديو عبر إدخال رابط مباشر")
        print(f"{Fore.WHITE}[0]{Fore.RED} خروج")

        choice = input(f"\n{Fore.CYAN}اختر رقماً: {Style.RESET_ALL}").strip()

        if choice == "1":
            handle_matches(matches)
        elif choice == "2":
            term = input(f"{Fore.YELLOW}اسم الفريق: {Style.RESET_ALL}")
            handle_matches(matches, query=term)
        elif choice == "3":
            handle_news(news)
        elif choice == "4":
            handle_videos(videos)
        elif choice == "5":
            try:
                data = get_feed_data(optional_json)
                matches = data.get("matches", [])
                news = data.get("news", [])
                videos = data.get("videos", [])
                print(f"{Fore.GREEN}[+] تم التحديث بنجاح.{Style.RESET_ALL}")
            except Exception as exc:
                print(f"{Fore.RED}[خطأ أثناء التحديث] {exc}{Style.RESET_ALL}")
        elif choice == "6":
            direct_url = input(f"{Fore.YELLOW}الصق رابط الفيديو أو الصفحة: {Style.RESET_ALL}").strip()
            if direct_url:
                download_video_from_url(direct_url, label="custom_video")
        elif choice == "0":
            print(f"\n{Fore.GREEN}تم الإنهاء — {AUTHOR_HANDLE} | {AUTHOR_CHANNEL}{Style.RESET_ALL}")
            break
        else:
            print(f"{Fore.RED}اختيار غير صحيح.{Style.RESET_ALL}")

        input(f"\n{Fore.LIGHTBLACK_EX}اضغط Enter للمتابعة...{Style.RESET_ALL}")


if __name__ == "__main__":
    main()

