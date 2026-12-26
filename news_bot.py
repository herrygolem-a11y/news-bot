import html
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.environ["CHANNEL_ID"]
STATE_FILE = "posted_links_mm.json"
MAX_PER_FEED = 2  # တစ်ကြိမ် run ရင် ကဏ္ဍတစ်ခုကနေ အများဆုံး တင်မယ့် သတင်းအရေအတွက်

FEEDS = [
    ("🌍 International", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("🎮 Gaming", "https://feeds.feedburner.com/ign/all"),
    ("🤖 AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ("💰 Economy", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("🎬 Movies", "https://variety.com/v/film/feed/"),
    ("🚗 Cars", "https://www.caranddriver.com/rss/all.xml/"),
    ("🏍 Motorcycles", "https://www.rideapart.com/rss/articles/all/"),
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}


def load_posted() -> list[str]:
    if not os.path.exists(STATE_FILE):
        return []
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def save_posted(links: list[str]) -> None:
    # ဖိုင်အရမ်းမကြီးအောင် နောက်ဆုံး ၁၀၀၀ ခုပဲ ထိန်းထားမယ်
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(links[-1000:], f, ensure_ascii=False, indent=2)


def clean_text(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", text).strip()


def translate_to_mm(text: str) -> str:
    if not text:
        return ""
    try:
        q = urllib.parse.quote(text)
        url = (
            "https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl=auto&tl=my&dt=t&q={q}"
        )
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        translated = "".join(part[0] for part in data[0] if part and part[0])
        return translated.strip() or text
    except Exception:
        return text


def fetch_feed(category: str, url: str) -> list[dict]:
    items = []
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=20) as resp:
            xml_bytes = resp.read()
        root = ET.fromstring(xml_bytes)

        # RSS <item>
        for item in root.findall(".//item")[:10]:
            title = clean_text(item.findtext("title", ""))
            link = clean_text(item.findtext("link", ""))
            if title and link:
                items.append({"category": category, "title": title, "link": link})

        # Atom <entry> fallback
        if not items:
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            for entry in root.findall(".//atom:entry", ns)[:10]:
                title = clean_text(entry.findtext("atom:title", "", ns))
                link_el = entry.find("atom:link", ns)
                link = link_el.attrib.get("href", "").strip() if link_el is not None else ""
                if title and link:
                    items.append({"category": category, "title": title, "link": link})

    except Exception as e:
        print(f"[Feed failed] {category} ({url}): {e}")
    return items


def send_telegram(category: str, title_mm: str, title_en: str, link: str) -> bool:
    api_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    msg = (
        f"<b>{html.escape(category)}</b>\n\n"
        f"{html.escape(title_mm)}\n"
        f"<i>{html.escape(title_en)}</i>\n\n"
        f"🔗 {html.escape(link)}"
    )
    payload = urllib.parse.urlencode(
        {
            "chat_id": CHANNEL_ID,
            "text": msg,
            "parse_mode": "HTML",
            "disable_web_page_preview": "false",
        }
    ).encode("utf-8")

    try:
        req = urllib.request.Request
        
