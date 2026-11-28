"""Sitemap XML parser."""
from __future__ import annotations
import re
import urllib.parse
import xml.etree.ElementTree as ET


def parse_sitemap_xml(xml_text: str, base_url: str) -> tuple[list[str], list[str]]:
    """Parse sitemap XML and return (page_urls, sub_sitemap_urls).

    Handles both regular sitemaps and sitemap index files.
    """
    urls: list[str] = []
    sub_sitemaps: list[str] = []

    try:
        # Strip XML namespace for easier parsing
        xml_text = re.sub(r'\s+xmlns\s*=\s*"[^"]*"', '', xml_text, count=1)
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return urls, sub_sitemaps

    # Check if this is a sitemap index
    for sitemap_elem in root.iter("sitemap"):
        loc_elem = sitemap_elem.find("loc")
        if loc_elem is not None and loc_elem.text:
            raw = loc_elem.text.strip()
            sub_sitemaps.append(urllib.parse.urljoin(base_url, raw))

    # Regular sitemap URLs
    for url_elem in root.iter("url"):
        loc_elem = url_elem.find("loc")
        if loc_elem is not None and loc_elem.text:
            raw = loc_elem.text.strip()
            urls.append(urllib.parse.urljoin(base_url, raw))

    return urls, sub_sitemaps
