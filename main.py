import html
import json
import os
import xml.etree.ElementTree as ET
import requests

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
CHANNEL_IDS = [
    c.strip()
    for c in os.environ.get("CHANNEL_IDS", "@idontthin,@tolymolych").split(",")
    if c.strip()
]

RSS_FEEDS = [
    "https://feeds.bbci.co.uk/news/world/rss.xml",
]

SEEN_FILE = "seen.json"


def load_seen():
    if os.path.exists(SEEN_FILE):
        try:
            with open(SEEN_FILE, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()


def save_seen(seen):
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(list(seen)[-200:], f, ensure_ascii=False, indent=2)


def fetch_rss(url):
    resp = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    items = []
    for item in root.findall(".//item")[:5]:
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if title and link:
            items.append((link, title))
    return items


def send_to_channels(title, link):
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN secret is missing or empty.")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    text = f"<b>{html.escape(title)}</b>\n\n{html.escape(link)}"

    for chat_id in CHANNEL_IDS:
        r = requests.post(
            url,
            data={
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
            timeout=20,
        )
        print(f"Sent to {chat_id}: {r.status_code} - {r.text}")
        r.raise_for_status()


def main():
    seen = load_seen()
    new_count = 0

    for feed in RSS_FEEDS:
        for link, title in reversed(fetch_rss(feed)):
            if link not in seen:
                send_to_channels(title, link)
                seen.add(link)
                new_count += 1

    save_seen(seen)
    print(f"Done. Posted {new_count} new item(s).")


if __name__ == "__main__":
    main()
    
