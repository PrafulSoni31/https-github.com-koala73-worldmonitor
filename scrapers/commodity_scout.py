#!/usr/bin/env python3
"""
Shiva's Commodity Scraper
Targets: Gold, Oil, Natural Gas
Sources: OilPrice RSS
"""

import os
import json
import time
import urllib.request
import xml.etree.ElementTree as ET

SOURCES = {
    "oilprice": "https://oilprice.com/rss/main",
    # kitco: no public RSS — HTML parsing would be required
}

LOG_FILE = "logs/raw_feeds.jsonl"

# Ensure logs directory exists before any writes
os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)


def scrape_oilprice() -> list:
    """Scrape OilPrice RSS for the latest 10 headlines."""
    print("Shiva Scraper: Accessing OilPrice RSS...")
    req = urllib.request.Request(
        'https://oilprice.com/rss/main',
        headers={'User-Agent': 'Mozilla/5.0'}
    )
    with urllib.request.urlopen(req, timeout=10) as response:
        content = response.read().decode('utf-8')

    root = ET.fromstring(content)
    headlines = []
    for item in root.findall('.//item')[:10]:
        title = item.find('title')
        if title is not None and title.text:
            headlines.append(title.text.strip())

    return headlines


def extract_asset_keywords(headlines: list) -> dict:
    """Extract relevant asset keywords from a list of headlines."""
    keywords = {
        "Oil":     ["oil", "crude", "wti", "brent", "opec", "inventory", "production"],
        "Gold":    ["gold", "xau", "precious", "silver", "bullion"],
        "Gas":     ["natural gas", "lng", "turbine", "electricity"],
        "Coal":    ["coal", "power plant"],
        "Nuclear": ["nuclear", "uranium", "centrus"],
        "Trade":   ["tariff", "trade", "china", "india", "iran", "sanctions"],
    }

    found = {}
    headlines_text = " ".join(headlines).lower()
    for asset, words in keywords.items():
        matches = [w for w in words if w in headlines_text]
        if matches:
            found[asset] = matches
    return found


def log_headlines(headlines: list, source: str) -> bool:
    """Append a headline batch to logs/raw_feeds.jsonl."""
    entry = {
        "timestamp": time.time(),
        "source": source,
        "headlines": headlines,
        "asset_keywords": extract_asset_keywords(headlines),
        "status": "Active",
    }
    try:
        with open(LOG_FILE, "a") as f:
            f.write(json.dumps(entry) + "\n")
        return True
    except IOError as e:
        print(f"  ERROR Failed to write to {LOG_FILE}: {e}")
        return False


def main():
    print("Shiva Scraper: Starting commodity data collection...")
    print("=" * 50)

    all_headlines: dict = {}

    try:
        headlines = scrape_oilprice()
        if headlines:
            all_headlines['oilprice'] = headlines
            print(f"  OK OilPrice: {len(headlines)} headlines")
    except Exception as e:
        print(f"  WARN OilPrice scrape failed: {e}")

    for source, headlines in all_headlines.items():
        if log_headlines(headlines, source):
            print(f"  OK Logged {len(headlines)} headlines from {source}")

    print(f"Raw feeds flowing to {LOG_FILE}")
    print("=" * 50)

    if all_headlines:
        print("\nLatest Headlines:")
        for source, headlines in all_headlines.items():
            print(f"\n  [{source.upper()}]")
            for h in headlines[:5]:
                print(f"    - {h[:80]}")


if __name__ == "__main__":
    main()
