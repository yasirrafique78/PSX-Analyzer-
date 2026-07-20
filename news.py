"""
news.py
Pulls real Pakistani business/financial news via RSS (Business Recorder, Dawn
Business) and does lightweight keyword-based sentiment/theme tagging for a
given company. This surfaces recent news - regulation, earnings, agreements,
debt, expansion, etc - it does NOT predict what will happen next; it tells you
what has already been reported so you're not missing it.
"""

import re
import feedparser
from datetime import datetime, timedelta

RSS_FEEDS = {
    "Business Recorder": "https://www.brecorder.com/feeds/latest-news",
    "Dawn Business": "https://www.dawn.com/feeds/home",
}

POSITIVE_WORDS = [
    "profit", "growth", "surge", "expansion", "record", "upgrade", "dividend",
    "acquisition", "agreement", "discovery", "award", "increase", "rally",
    "boost", "strong", "recovery", "signed", "approval", "investment",
]
NEGATIVE_WORDS = [
    "loss", "decline", "downgrade", "default", "lawsuit", "penalty", "strike",
    "shortage", "debt crisis", "crisis", "suspend", "fine", "investigation",
    "cut", "fall", "plunge", "warning", "delay", "protest", "shutdown",
]
THEME_KEYWORDS = {
    "regulation/legislation": ["sro", "regulat", "tax", "duty", "policy", "sbp", "secp", "budget", "ordinance", "tariff"],
    "earnings/dividend": ["profit", "earnings", "eps", "dividend", "payout", "quarterly result", "annual result"],
    "expansion/agreement": ["agreement", "mou", "expansion", "acquisition", "merger", "joint venture", "partnership"],
    "debt/finance": ["debt", "loan", "bond", "sukuk", "default", "credit rating"],
    "commodity/supply": ["oil price", "gas price", "steel", "cement", "cotton", "wheat", "sugar", "supply", "import", "export"],
    "discovery/new business": ["discover", "new plant", "new project", "launch", "commissioning"],
}


def _analyze_text(text: str) -> dict:
    t = text.lower()
    pos = sum(1 for w in POSITIVE_WORDS if w in t)
    neg = sum(1 for w in NEGATIVE_WORDS if w in t)
    sentiment = "Positive" if pos > neg else "Negative" if neg > pos else "Neutral"
    themes = [theme for theme, kws in THEME_KEYWORDS.items() if any(k in t for k in kws)]
    return {"sentiment": sentiment, "themes": themes, "pos_hits": pos, "neg_hits": neg}


def fetch_news(ticker: str, company_name: str = None, max_items: int = 15, days_back: int = 21) -> list:
    """
    Search recent RSS headlines for mentions of this company.
    Matches on the ticker (as a whole word) and/or the first word of the
    company name (e.g. 'Engro' from 'Engro Corporation Limited').
    Returns a list of dicts: title, link, published, source, sentiment, themes.
    """
    patterns = [re.compile(r"\b" + re.escape(ticker) + r"\b", re.IGNORECASE)]
    if company_name:
        first_word = company_name.split()[0]
        if len(first_word) > 3:
            patterns.append(re.compile(r"\b" + re.escape(first_word) + r"\b", re.IGNORECASE))

    results = []
    for source, url in RSS_FEEDS.items():
        try:
            feed = feedparser.parse(url)
        except Exception:
            continue
        for entry in feed.entries:
            title = getattr(entry, "title", "")
            summary = getattr(entry, "summary", "")
            combined = f"{title} {summary}"
            if not any(p.search(combined) for p in patterns):
                continue
            results.append({
                "title": title,
                "link": getattr(entry, "link", ""),
                "published": getattr(entry, "published", ""),
                "source": source,
                **_analyze_text(combined),
            })

    return results[:max_items]


def news_score(articles: list) -> dict:
    """Turn a list of tagged articles into a simple aggregate score (-N to +N)."""
    if not articles:
        return {"score": 0, "article_count": 0, "note": "No recent news found for this company in the last ~3 weeks."}
    score = sum(a["pos_hits"] - a["neg_hits"] for a in articles)
    return {
        "score": score,
        "article_count": len(articles),
        "note": f"Based on {len(articles)} recent article(s) matched by name/ticker.",
    }


def market_pulse(max_items: int = 12) -> list:
    """General Pakistan business headlines (not company-specific) - a quick
    'what's moving the market today' read."""
    results = []
    for source, url in RSS_FEEDS.items():
        try:
            feed = feedparser.parse(url)
        except Exception:
            continue
        for entry in feed.entries[: max_items // len(RSS_FEEDS) + 1]:
            results.append({
                "title": getattr(entry, "title", ""),
                "link": getattr(entry, "link", ""),
                "published": getattr(entry, "published", ""),
                "source": source,
            })
    return results[:max_items]
