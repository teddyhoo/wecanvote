"""HTML content extraction utilities.

Extracted from crawl-va-municipalities.py.
"""
from __future__ import annotations
import re
import urllib.parse


def extract_title(html: str) -> str:
    """Extract page title from HTML."""
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()[:300]
    return ""


def extract_headings(html: str, max_count: int = 50) -> list[dict]:
    """Extract h1-h6 headings from HTML.

    Returns list of {"level": int, "text": str}.
    """
    headings = []
    for m in re.finditer(r"<h([1-6])[^>]*>(.*?)</h\1>", html, re.IGNORECASE | re.DOTALL):
        level = int(m.group(1))
        text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        if text:
            headings.append({"level": level, "text": text[:200]})
    return headings[:max_count]


def extract_visible_text(html: str) -> str:
    """Extract visible text from HTML, stripping tags and scripts."""
    # Remove script and style blocks
    text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    # Remove tags
    text = re.sub(r"<[^>]+>", " ", text)
    # Decode common entities
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    text = text.replace("&nbsp;", " ").replace("&#39;", "'").replace("&quot;", '"')
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_links(html: str, base_url: str) -> list[str]:
    """Extract all href links from HTML, resolved against base_url."""
    links = []
    for m in re.finditer(r'<a\s[^>]*href="([^"]*)"', html, re.IGNORECASE):
        href = m.group(1)
        if href.startswith("#") or href.startswith("javascript:") or href.startswith("mailto:"):
            continue
        full_url = urllib.parse.urljoin(base_url, href)
        links.append(full_url)
    return links


def extract_pdf_links(html: str, base_url: str) -> list[dict]:
    """Extract PDF links from HTML.

    Returns list of {"url": str, "link_text": str}.
    """
    pdfs = []
    seen: set[str] = set()
    for m in re.finditer(r'<a\s[^>]*href="([^"]*\.pdf[^"]*)"', html, re.IGNORECASE):
        href = m.group(1)
        full_url = urllib.parse.urljoin(base_url, href)
        if full_url not in seen:
            seen.add(full_url)
            # Try to get link text
            start = m.end()
            end_tag = html.find("</a>", start)
            if end_tag != -1:
                link_text = re.sub(r"<[^>]+>", "", html[start:end_tag]).strip()
            else:
                link_text = ""
            pdfs.append({"url": full_url, "link_text": link_text})
    return pdfs


def extract_urls_by_pattern(html: str, patterns: list[str]) -> list[str]:
    """Find URLs matching patterns in href attributes.

    Args:
        html: HTML content to search.
        patterns: List of regex patterns to match within href values.

    Returns:
        Deduplicated list of matching URLs.
    """
    results = []
    for pattern in patterns:
        matches = re.findall(
            r'href=["\']([^"\']*' + pattern + r'[^"\']*)["\']', html, re.I
        )
        results.extend(matches)
    return list(set(results))
