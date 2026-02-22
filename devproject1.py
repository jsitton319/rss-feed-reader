from __future__ import annotations

import sys
import textwrap
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from typing import Optional, List, Tuple

USER_AGENT = "rss-feed-reader/1.0 (+https://github.com/YOUR_USERNAME/rss-feed-reader)"

def fetch_url(url: str, timeout: int = 15) -> bytes:
    req = urllib.request.Request(url, headers = {"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP error {e.code} for {url}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"Network error for {url}: {e.reason}") from e
    

def strip_tag(tag: str) -> str:
    """Turn '{namespace}name' into 'name'."""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag

def find_child_text(elem: ET.Element, names: List[str]) -> Optional[str]:

    for child in list(elem):
        if strip_tag(child.tag) in names:
            txt = child.text or ""
            return txt.strip() if txt else ""
    return None

def find_first(elem: ET.Element, names: List[str]) -> Optional[ET.Element]:
    for child in list(elem):
        if strip_tag(child.tag) in names:
            return child
    return None

def parse_rss(root: ET.Element) -> Tuple[str, List[dict]]:
    """
    Parse RSS 2.0 style:
    <rss>
        <channel>
        <title>...</title>
        <item>...</item>
        """
    
    channel = find_first(root, ["channel"])
    if channel is None:
        raise RuntimeError("RSS feed missing <channel>")
    
    feed_title = find_child_text(channel, ["title"]) or "Untitled RSS Feed"
    items: List[dict] = []

    for item in channel.findall("./item"):
        title = find_child_text(item, ["title"]) or "(no title)"
        desc = find_child_text(item, ["description", "summary"]) or ""
        link = find_child_text(item, ["link"]) or ""


        if not desc:
            for child in list(item):
                if strip_tag(child.tag) == "encoded":
                    desc = (child.text or "").strip()
                    break

        items.append({"title": title, "description": desc, "link": link})

    return feed_title, items


def parse_atom(root: ET.Element) -> Tuple[str, List[dict]]:
    """
    Parse Atom style:
        <feed>
            <title>...</title>
            <entry>...</entry>
            <title>...</title>
            <summary>...</summary> or <content>...</content>
            <link href="..."/>
    """
    feed_title = find_child_text(root, ["title"]) or "Untitled Atom Feed"
    items: List[dict] = []

    for entry in root.findall("./{*}entry"):
        title = find_child_text(entry, ["title"]) or "(no title)"

        summary = find_child_text(entry, ["summary"]) or ""
        if not summary:
            summary = find_child_text(entry, ["content"]) or""


        link = ""

        for child in list(entry):
            if strip_tag(child.tag) == "link":
                href = child.attrib.get("href", "").strip()
                rel = child.attrib.get("rel", "").strip()

                if href and (not link or rel == "alternate"):
                    link =href
        items.append({"title": title, "description": summary, "link": link})

    return feed_title, items


def parse_feed(xml_bytes: bytes) -> Tuple[str, List[dict]]:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as e:
        raise RuntimeError(f"XML parse rror: {e}") from e
    
    root_name = strip_tag(root.tag).lower()
    if root_name == "rss":
        return parse_rss(root)
    if root_name == "feed":
        return parse_atom(root)
    

    channel = find_first(root, ["channel"])
    if channel is not None:
        return parse_rss(root)
    
    raise RuntimeError(f"Unknown feed root element: <{strip_tag(root.tag)}>")


def wrap(text: str, width: int = 88) -> str:
    text = " ".join(text.split())
    return "\n".join(textwrap.wrap(text, width=width))

def print_feed(url: str, max_items: Optional[int] = 10) -> None:
    print("=" * 88)
    print(f"FEED: {url}")
    print("-" * 88)

    xml_bytes = fetch_url(url)
    feed_title, items = parse_feed(xml_bytes)

    print(f"Title: {feed_title}")
    print(f"Items: {len(items)}")
    print("-" * 88)

    shown = items if max_items is None else items[:max_items]
    for idx, it in enumerate(shown, start=1):
        print(f"[{idx}] {it['title']}")
        if it["link"]:
            print(f"Link: {it['link']}")
        if it["description"]:
            print("Description:")
            print(wrap(it["description"]))
        print("-" * 88)

def read_urls_from_user() -> List[str]:
    print("Paste one or more RSS/Atom feed URLs.")
    print("Enter a blank line when done.\n")
    urls: List[str] = []
    while True:
        line = input("Feed URL: ").strip()
        if not line:
            break
        urls.append(line)
    return urls

def main() -> int:
    max_items: Optional[int] = 10

    args = [a for a in sys.argv[1:] if a.strip()]
    urls: List[str] = []

    i = 0
    while i < len(args):
        if args[i] == "--all":
            max_items = None
            i += 1
        elif args[i] == "--max":
            if i + 1 >= len(args):
                print("Error: --max requires a number", file=sys.stderr)
                return 2
            try:
                max_items = int(args[i + 1])
            except ValueError:
                print("Error: --max requires an integer", file=sys.stderr)
                return 2
            i += 2
        else:
            urls.append(args[i])
            i += 1

    if not urls:
        urls = read_urls_from_user()

    if not urls:
        print("No URLS provided.")
        return 0
    
    for url in urls:
        try:
            print_feed(url, max_items=max_items)
        except Exception as e:
            print("=" * 88)
            print(f"FEED: {url}")
            print(f"Error: {e}")
            print("=" * 88)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())


    





