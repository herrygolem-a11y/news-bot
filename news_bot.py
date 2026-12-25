import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
CHANNEL_ID = os.environ.get("CHANNEL_ID", "").strip()
FEED_URL = "https://feeds.bbci.co.uk/news/world/rss.xml"
STATE_FILE = "posted_links_mm.json"


def load_posted():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def save_posted(links):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(list(links)[-200:], f, ensure_ascii=False, indent=2)


def translate_to_burmese(text):
    if not text:
        return ""
    query = urllib.parse.urlencode({
        "client": "gtx",
        "sl": "en",
        "tl": "my",
        "dt": "t",
        "q": text,
    })
    url = f"https://translate.googleapis.com/translate_a/single?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            translated = "".join(part[0] for part in data[0] if part and part[0])
            return translated.strip() or text
    except Exception:
        return text


def send_telegram(text):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = urllib.parse.urlencode({
        "chat_id": CHANNEL_ID,
        "text": text,
        "disable_web_page_preview": "false",
    }).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8")


def main():
    if not BOT_TOKEN or not CHANNEL_ID:
        raise RuntimeError("Missing BOT_TOKEN or CHANNEL_ID")

    req = urllib.request.Request(FEED_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_data = resp.read()

    root = ET.fromstring(xml_data)
    posted = load_posted()
    new_items = []

    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if link and link not in posted:
            new_items.append((title, link))

    for title, link in reversed(new_items[:3]):
        title_mm = translate_to_burmese(title)
        msg = f"🌍 ကမ္ဘာ့သတင်း\n\n{title_mm}\n{link}"
        send_telegram(msg)
        posted.add(link)

    save_posted(posted)
    print(f"Posted {min(len(new_items), 3)} Burmese news item(s).")


if __name__ == "__main__":
    main()
    
