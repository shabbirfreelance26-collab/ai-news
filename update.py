"""RSS/Atom feed থেকে গত ৭ দিনের AI আপডেট নিয়ে news.json বানায়।"""
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape

# নতুন সোর্স যোগ করতে এখানে আরেকটা লাইন লিখুন
FEEDS = {
    "OpenAI": "https://openai.com/news/rss.xml",
    "Google AI": "https://blog.google/technology/ai/rss/",
    "Google DeepMind": "https://blog.google/technology/google-deepmind/rss/",
    "Claude / Anthropic": "https://news.google.com/rss/search?q=Anthropic+Claude&hl=en-US&gl=US&ceid=US:en",
    "ChatGPT": "https://news.google.com/rss/search?q=ChatGPT&hl=en-US&gl=US&ceid=US:en",
    "Gemini": "https://news.google.com/rss/search?q=Google+Gemini+AI&hl=en-US&gl=US&ceid=US:en",
    "Antigravity": "https://news.google.com/rss/search?q=Google+Antigravity&hl=en-US&gl=US&ceid=US:en",
    "Hugging Face": "https://huggingface.co/blog/feed.xml",
    "TechCrunch AI": "https://techcrunch.com/category/artificial-intelligence/feed/",
}
DAYS = 7
PER_SOURCE = 15
ATOM = "{http://www.w3.org/2005/Atom}"


def parse_date(text):
    text = text.strip()
    try:
        date = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        date = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return date if date.tzinfo else date.replace(tzinfo=timezone.utc)


def clean(text):
    text = re.sub(r"<[^>]+>", " ", unescape(text or ""))
    return " ".join(text.split())


def parse_feed(xml_bytes, source):
    root = ET.fromstring(xml_bytes)
    items = []
    for node in root.findall(".//item") + root.findall(f".//{ATOM}entry"):
        title = node.findtext("title") or node.findtext(f"{ATOM}title")
        link = node.findtext("link")
        if not link:
            links = node.findall(f"{ATOM}link")
            alternate = [l for l in links if l.get("rel", "alternate") == "alternate"]
            link = alternate[0].get("href") if alternate else None
        date = (node.findtext("pubDate") or node.findtext(f"{ATOM}published")
                or node.findtext(f"{ATOM}updated"))
        summary = node.findtext("description") or node.findtext(f"{ATOM}summary")
        if not (title and link and date and link.strip().startswith("http")):
            continue
        try:
            when = parse_date(date)
        except ValueError:
            continue
        items.append({
            "source": source,
            "title": clean(title),
            "link": link.strip(),
            "date": when.astimezone(timezone.utc).isoformat(),
            "summary": clean(summary)[:220],
        })
    return items


def tidy(items):
    """একই খবর একবার রাখে; শিরোনামের পুনরাবৃত্তি হওয়া সারাংশ বাদ দেয়।"""
    seen, result = set(), []
    for item in items:
        # Google News শিরোনামের শেষে " - পত্রিকার নাম" যোগ করে
        title = item["title"]
        if "news.google.com" in item["link"]:
            title = title.rsplit(" - ", 1)[0]
            item["summary"] = ""
        key = re.sub(r"\W+", "", title.lower())
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def main():
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=DAYS)
    all_items, failed = [], []
    for source, url in FEEDS.items():
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 AI-News"})
            with urllib.request.urlopen(request, timeout=30) as response:
                items = parse_feed(response.read(), source)
            recent = [i for i in items if datetime.fromisoformat(i["date"]) >= cutoff]
            recent.sort(key=lambda i: i["date"], reverse=True)
            all_items += recent[:5 if "news.google.com" in url else PER_SOURCE]
            print(f"OK   {source}: {len(recent[:PER_SOURCE])}")
        except Exception as error:
            failed.append(source)
            print(f"FAIL {source}: {error}")

    if len(failed) == len(FEEDS):
        raise SystemExit("কোনো feed পড়া যায়নি")

    all_items.sort(key=lambda i: i["date"], reverse=True)
    all_items = tidy(all_items)
    with open("news.json", "w", encoding="utf-8") as file:
        json.dump({"updated": now.isoformat(), "failed": failed, "items": all_items},
                  file, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
