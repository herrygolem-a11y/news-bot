import base64
import json
import os
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
CHANNEL_ID = os.environ.get("CHANNEL_ID", "").strip()
STATE_FILE = "posted_links_mm.json"

FEEDS = [
    ("🌍 နိုင်ငံတကာသတင်း", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("🎮 ဂိမ်းသတင်း", "https://www.ign.com/feeds/articles/games"),
    ("🎬 Movie သတင်း", "https://variety.com/v/film/feed/"),
    ("🚗 ကားသတင်း", "https://www.caranddriver.com/rss/all.xml/"),
    ("🏍️ ဆိုင်ကယ်သတင်း", "https://www.cycleworld.com/arc/outboundfeeds/rss/"),
]


def load_posted():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data
        except Exception:
            pass
    return []


def save_posted_local(links):
    trimmed = links[-400:]
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(trimmed, f, ensure_ascii=False, indent=2)
    return trimmed


def sync_state_to_github(links):
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    branch = os.environ.get("GITHUB_REF_NAME", "main").strip()
    if not repo or not token:
        return

    api_url = f"https://api.github.com/repos/{repo}/contents/{STATE_FILE}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "news-bot",
    }

    sha = None
    try:
        req = urllib.request.Request(f"{api_url}?ref={urllib.parse.quote(branch)}", headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            info = json.loads(resp.read().decode("utf-8"))
            sha = info.get("sha")
    except Exception:
        sha = None

    content_bytes = json.dumps(links, ensure_ascii=False, indent=2).encode("utf-8")
    payload = {
        "message": "Update posted_links_mm.json",
        "content": base64.b64encode(content_bytes).decode("ascii"),
        "branch": branch,
    }
    if sha:
        payload["sha"] = sha

    req = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={**headers, "Content-Type": "application/json"},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(req, timeout=20):
            pass
    except Exception as e:
        print(f"State sync skipped: {e}")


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


def fetch_feed_items(feed_url):
    req = urllib.request.Request(feed_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        xml_data = resp.read()
    root = ET.fromstring(xml_data)
    items = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        if link:
            items.append((title, link))
    return items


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

    posted_list = load_posted()
    posted_set = set(posted_list)
    total_posted = 0

    for label, feed_url in FEEDS:
        try:
            items = fetch_feed_items(feed_url)
        except Exception as e:
            print(f"Feed failed ({label}): {e}")
            continue

        new_items = [(t, l) for (t, l) in items if l not in posted_set]
        for title, link in reversed(new_items[:1]):  # 1 fresh item per category per run
            title_mm = translate_to_burmese(title)
            msg = f"{label}\n\n{title_mm}\n{link}"
            send_telegram(msg)
            posted_list.append(link)
            posted_set.add(link)
            total_posted += 1

    posted_list = save_posted_local(posted_list)
    sync_state_to_github(posted_list)
    print(f"Posted {total_posted} news item(s) across categories.")


if __name__ == "__main__":
    main()
    
