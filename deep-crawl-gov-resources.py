#!/usr/bin/env python3
"""Deep Government Resource Discovery Pipeline.

BFS-based deep crawling of Virginia municipality government websites.
Discovers documents, YouTube videos, and external government-related
links at each level, then assembles a structured resource catalog.

Five phases:
  A. Entry Point Discovery — find government directory page for each municipality
  B. BFS Deep Crawl        — traverse government hierarchy, collect links & docs
  C. External Domain Crawl  — shallow crawl of discovered external gov sites
  D. YouTube Discovery      — metadata + transcripts for discovered videos/channels
  E. Assembly               — compile virginia-gov-resources.json

Usage:
  python3 deep-crawl-gov-resources.py                              # all municipalities, all phases
  python3 deep-crawl-gov-resources.py --slug arlington             # single municipality
  python3 deep-crawl-gov-resources.py --phase bfs --max-depth 2    # single phase
  python3 deep-crawl-gov-resources.py --youtube-only               # just YouTube phase
  python3 deep-crawl-gov-resources.py --no-youtube --no-external   # BFS only, no extras
  python3 deep-crawl-gov-resources.py --resume                     # resume from state
  python3 deep-crawl-gov-resources.py --download-docs              # also download discovered docs
  python3 deep-crawl-gov-resources.py --max-tier 3                 # enable Playwright tier
  python3 deep-crawl-gov-resources.py --dry-run                    # preview without fetching
"""

import argparse
import hashlib
import heapq
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.parse
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List, Set, Tuple, Any

import requests
from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# Paths & Constants
# ---------------------------------------------------------------------------

SCRIPT_DIR = Path(__file__).resolve().parent
CACHE_DIR = SCRIPT_DIR / "municipality-cache"
SEED_FILE = SCRIPT_DIR / "virginia-municipalities.json"
SITES_FILE = SCRIPT_DIR / "virginia-municipality-sites.json"
OUTPUT_FILE = SCRIPT_DIR / "virginia-gov-resources.json"
STATE_FILE = CACHE_DIR / "_deep_crawl_state.json"

TODAY = datetime.now().strftime("%Y-%m-%d")

# Import shared infrastructure from crawl_meeting_minutes
sys.path.insert(0, str(CACHE_DIR))
from crawl_meeting_minutes import (
    RequestLogger,
    ChallengeDetector,
    HttpClient,
)

# ---------------------------------------------------------------------------
# Configuration: Government Path Candidates
# ---------------------------------------------------------------------------

GOVERNMENT_PATH_CANDIDATES = [
    "/Government",
    "/government",
    "/Departments",
    "/departments",
    "/City-Government",
    "/city-government",
    "/County-Government",
    "/county-government",
    "/Your-Government",
    "/your-government",
    "/Our-Government",
    "/our-government",
    "/Government/Departments",
    "/government/departments",
    "/Government/Boards-Commissions",
    "/City-Hall",
    "/city-hall",
    "/Town-Government",
    "/town-government",
    "/?q=government",          # Drupal
    "/category/government",    # WordPress
    "/index.aspx?page=1",     # CivicPlus
]

# Patterns that identify a government/directory page in existing page inventories.
# These match only as top-level path segments (immediately after the domain root)
# so "/Government/Budget" matches but "/analytics/department-report" does not.
GOVERNMENT_PAGE_PATTERNS = [
    re.compile(r"^/government(?:/|$)", re.IGNORECASE),
    re.compile(r"^/departments?(?:/|$)", re.IGNORECASE),
    re.compile(r"^/your-government(?:/|$)", re.IGNORECASE),
    re.compile(r"^/our-government(?:/|$)", re.IGNORECASE),
    re.compile(r"^/city-government(?:/|$)", re.IGNORECASE),
    re.compile(r"^/county-government(?:/|$)", re.IGNORECASE),
    re.compile(r"^/town-government(?:/|$)", re.IGNORECASE),
    re.compile(r"^/city-hall(?:/|$)", re.IGNORECASE),
    re.compile(r"^/boards?[-_](?:and[-_])?commissions?(?:/|$)", re.IGNORECASE),
    re.compile(r"^/city-council(?:/|$)", re.IGNORECASE),
    re.compile(r"^/council(?:/|$)", re.IGNORECASE),
    re.compile(r"^/county-board(?:/|$)", re.IGNORECASE),
    re.compile(r"^/elected-officials(?:/|$)", re.IGNORECASE),
]

# ---------------------------------------------------------------------------
# Skip Patterns (URLs NOT to enqueue in BFS)
# ---------------------------------------------------------------------------

SKIP_PATTERNS = [
    re.compile(r"/login", re.IGNORECASE),
    re.compile(r"/signin", re.IGNORECASE),
    re.compile(r"/sign-in", re.IGNORECASE),
    re.compile(r"/register\b", re.IGNORECASE),
    re.compile(r"/search[/?]", re.IGNORECASE),
    re.compile(r"\?s=", re.IGNORECASE),
    re.compile(r"/wp-admin", re.IGNORECASE),
    re.compile(r"/wp-login", re.IGNORECASE),
    re.compile(r"/wp-content/uploads", re.IGNORECASE),
    re.compile(r"/tag/", re.IGNORECASE),
    re.compile(r"/author/", re.IGNORECASE),
    re.compile(r"/page/\d+", re.IGNORECASE),
    re.compile(r"[?&]page=\d+", re.IGNORECASE),
    re.compile(r"/calendar/\d{4}/\d{2}/\d{2}", re.IGNORECASE),
    re.compile(r"/events?/\d{4}", re.IGNORECASE),
    re.compile(r"/feed/?$", re.IGNORECASE),
    re.compile(r"/rss/?$", re.IGNORECASE),
    re.compile(r"\.(jpg|jpeg|png|gif|svg|ico|css|js|woff|woff2|ttf|eot)(\?|$)", re.IGNORECASE),
    re.compile(r"/print/", re.IGNORECASE),
    re.compile(r"/share[/?]", re.IGNORECASE),
    re.compile(r"/mailto:", re.IGNORECASE),
    re.compile(r"^javascript:", re.IGNORECASE),
    re.compile(r"^tel:", re.IGNORECASE),
    re.compile(r"^#", re.IGNORECASE),
    re.compile(r"/cart\b", re.IGNORECASE),
    re.compile(r"/checkout\b", re.IGNORECASE),
    re.compile(r"/user/", re.IGNORECASE),
    re.compile(r"/users?/login", re.IGNORECASE),
    re.compile(r"/admin/", re.IGNORECASE),
    re.compile(r"\?.*replytocom=", re.IGNORECASE),
]

# Social media & non-government domains to never follow
NEVER_FOLLOW_DOMAINS = {
    "facebook.com", "www.facebook.com",
    "twitter.com", "www.twitter.com", "x.com",
    "instagram.com", "www.instagram.com",
    "linkedin.com", "www.linkedin.com",
    "tiktok.com", "www.tiktok.com",
    "nextdoor.com", "www.nextdoor.com",
    "google.com", "www.google.com",
    "bing.com", "www.bing.com",
    "wikipedia.org", "en.wikipedia.org",
    "amazon.com", "www.amazon.com",
    "apple.com", "www.apple.com",
    "play.google.com",
    "apps.apple.com",
    "pinterest.com", "www.pinterest.com",
    "reddit.com", "www.reddit.com",
    "flickr.com", "www.flickr.com",
    "vimeo.com", "www.vimeo.com",
    "soundcloud.com",
    "spotify.com",
    "maps.google.com",
    "goo.gl",
    "bit.ly",
    "t.co",
    "microsoft.com", "www.microsoft.com",
    "support.microsoft.com", "learn.microsoft.com",
    "adobe.com", "www.adobe.com", "get.adobe.com",
    "zoom.us", "us02web.zoom.us",
    "github.com", "www.github.com",
    "stackoverflow.com",
    "wordpress.com", "wordpress.org",
    "squarespace.com",
    "wix.com",
    "mailchimp.com",
    "constantcontact.com",
    "eventbrite.com", "www.eventbrite.com",
    "surveymonkey.com",
    "typeform.com",
    "paypal.com", "www.paypal.com",
    "stripe.com",
    "cloudflare.com",
    "amazonaws.com",
    "googlevideo.com",
    "doubleclick.net",
    "googletagmanager.com",
    "google-analytics.com",
    "hotjar.com",
    "maxcdn.com", "maxcdn.bootstrapcdn.com",
    "jsdelivr.net",
    "cdnjs.cloudflare.com",
    "unpkg.com",
    "fontawesome.com",
    "fonts.googleapis.com",
}

# ---------------------------------------------------------------------------
# Document Extensions
# ---------------------------------------------------------------------------

DOCUMENT_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx",
    ".ppt", ".pptx", ".csv", ".rtf", ".txt",
}

# ---------------------------------------------------------------------------
# YouTube Patterns
# ---------------------------------------------------------------------------

YOUTUBE_VIDEO_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)"
    r"([\w-]{11})",
    re.IGNORECASE,
)

YOUTUBE_CHANNEL_RE = re.compile(
    r"(?:https?://)?(?:www\.)?youtube\.com/"
    r"(?:channel/|c/|@|user/)([\w@-]+)",
    re.IGNORECASE,
)

YOUTUBE_PLAYLIST_RE = re.compile(
    r"(?:https?://)?(?:www\.)?youtube\.com/playlist\?list=([\w-]+)",
    re.IGNORECASE,
)

YOUTUBE_IFRAME_RE = re.compile(
    r'src=["\'](?:https?:)?//(?:www\.)?youtube\.com/embed/([\w-]{11})',
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Resource Classification Patterns (extended from crawl-va-municipalities.py)
# ---------------------------------------------------------------------------

RESOURCE_CLASSIFICATIONS = {
    "budget": re.compile(
        r"budget|fiscal\s*year|fy\s*20\d{2}|adopted\s*budget|proposed\s*budget|"
        r"capital\s*improvement|cip|operating\s*budget|revenue|expenditure",
        re.IGNORECASE),
    "meeting_minutes": re.compile(
        r"minutes|meeting\s*minutes|approved\s*minutes|draft\s*minutes",
        re.IGNORECASE),
    "agenda": re.compile(
        r"agenda|meeting\s*agenda|work\s*session|public\s*hearing\s*notice",
        re.IGNORECASE),
    "press_release": re.compile(
        r"press\s*release|news\s*release|media\s*advisory|public\s*notice|announcement",
        re.IGNORECASE),
    "department": re.compile(
        r"department|division|office\s*of|bureau|agency|services",
        re.IGNORECASE),
    "org_chart": re.compile(
        r"org\s*chart|organization\s*chart|organizational\s*structure|staff\s*directory",
        re.IGNORECASE),
    "ordinance": re.compile(
        r"ordinance|resolution|municipal\s*code|county\s*code|zoning\s*code",
        re.IGNORECASE),
    "annual_report": re.compile(
        r"annual\s*report|comprehensive\s*annual|cafr|acfr|popular\s*annual",
        re.IGNORECASE),
    "audit": re.compile(
        r"audit|financial\s*statement|independent\s*auditor",
        re.IGNORECASE),
    "plan": re.compile(
        r"comprehensive\s*plan|strategic\s*plan|master\s*plan|capital\s*plan",
        re.IGNORECASE),
    "procurement": re.compile(
        r"procurement|rfp|rfq|bid|solicitation|contract\s*award",
        re.IGNORECASE),
    "transparency": re.compile(
        r"transparency|open\s*data|foia|freedom\s*of\s*information|checkbook",
        re.IGNORECASE),
    "video": re.compile(
        r"video|recording|stream|broadcast|youtube|watch",
        re.IGNORECASE),
    "board_commission": re.compile(
        r"board|commission|committee|advisory|task\s*force|authority",
        re.IGNORECASE),
}

# ---------------------------------------------------------------------------
# External Domain Policy
# ---------------------------------------------------------------------------

# Government TLDs always followed
GOV_TLDS = {".gov", ".us"}

# Keywords in domain names suggesting government affiliation
GOV_DOMAIN_KEYWORDS = {
    "economic-development", "economicdevelopment",
    "housing", "transit", "water", "sewer",
    "library", "parks", "tourism", "visitor",
    "school", "education", "police", "sheriff",
    "fire", "rescue", "utility", "utilities",
    "airport", "port", "authority", "district",
    "planning", "development", "redevelopment",
    "health", "social-services", "socialservices",
    "museum", "arts", "cultural",
}

# ---------------------------------------------------------------------------
# Relevance Keywords (scoring for BFS priority)
# ---------------------------------------------------------------------------

RELEVANCE_KEYWORDS = {
    "budget": 3, "finance": 3, "financial": 3, "fiscal": 3, "revenue": 3,
    "meeting": 3, "minutes": 3, "agenda": 3,
    "council": 3, "board-of-supervisors": 3, "board": 2,
    "ordinance": 3, "resolution": 3,
    "audit": 3, "cafr": 3, "acfr": 3,
    "transparency": 3, "open-data": 3, "foia": 3,
    "procurement": 3, "bids": 3,
    "department": 2, "staff": 2, "directory": 2, "organization": 2,
    "report": 2, "annual": 2, "comprehensive": 2,
    "commission": 2, "committee": 2,
    "planning": 2, "zoning": 2,
    "human-resources": 2, "economic-development": 2,
    "capital-improvement": 2, "policy": 2, "code": 2,
    "government": 2, "departments": 2, "boards": 2,
    "press": 1, "news": 1, "release": 1, "announcement": 1,
    "calendar": 1,
    "parks": 1, "recreation": 1, "library": 1, "police": 1, "fire": 1,
    "public-works": 1, "utilities": 1, "water": 1, "sewer": 1,
    "community": 1, "housing": 1,
}

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

LOG_LEVEL = "INFO"

def log(msg: str, level: str = "INFO"):
    """Print timestamped log message."""
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {level}: {msg}", flush=True)


def log_debug(msg: str):
    if LOG_LEVEL == "DEBUG":
        log(msg, "DEBUG")


# ---------------------------------------------------------------------------
# URL Utilities
# ---------------------------------------------------------------------------

def normalize_url(url: str, base_url: str = "") -> str:
    """Normalize a URL: resolve relative, strip fragment, lowercase scheme/host."""
    if not url:
        return ""

    # Strip whitespace
    url = url.strip()

    # Skip non-HTTP
    if url.startswith(("mailto:", "tel:", "javascript:", "#", "data:")):
        return ""

    # Resolve relative URLs
    if base_url and not url.startswith(("http://", "https://", "//")):
        url = urllib.parse.urljoin(base_url, url)
    elif url.startswith("//"):
        url = "https:" + url

    # Parse and normalize
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return ""

    # Lowercase scheme and host
    scheme = parsed.scheme.lower()
    host = parsed.hostname or ""
    host = host.lower().rstrip(".")
    port = parsed.port

    # Reconstruct netloc
    netloc = host
    if port and port not in (80, 443):
        netloc = f"{host}:{port}"

    # Normalize path: remove trailing slash (except root), collapse double slashes
    path = parsed.path
    path = re.sub(r"/+", "/", path)
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")

    # Drop fragment, keep query
    normalized = urllib.parse.urlunparse((scheme, netloc, path, "", parsed.query, ""))
    return normalized


def url_domain(url: str) -> str:
    """Extract the domain (hostname) from a URL."""
    try:
        return urllib.parse.urlparse(url).hostname or ""
    except Exception:
        return ""


def is_same_domain(url: str, base_url: str) -> bool:
    """Check if URL is on the same domain (or www. variant) as base."""
    d1 = url_domain(url).lower().lstrip("www.")
    d2 = url_domain(base_url).lower().lstrip("www.")
    return d1 == d2


def url_path(url: str) -> str:
    """Extract the path component of a URL."""
    try:
        return urllib.parse.urlparse(url).path or "/"
    except Exception:
        return "/"


def is_document_url(url: str) -> bool:
    """Check if URL points to a downloadable document."""
    path = url_path(url).lower()
    # Strip query string from extension check
    path_no_query = path.split("?")[0]
    return any(path_no_query.endswith(ext) for ext in DOCUMENT_EXTENSIONS)


def should_skip_url(url: str) -> bool:
    """Return True if URL matches a skip pattern."""
    for pat in SKIP_PATTERNS:
        if pat.search(url):
            return True
    return False


def _is_blocked_domain(domain: str) -> bool:
    """Check if domain or any parent domain is in the blocklist."""
    domain = domain.lower().lstrip("www.")
    if domain in NEVER_FOLLOW_DOMAINS:
        return True
    # Walk up parent domains: "support.microsoft.com" → "microsoft.com" → "com"
    parts = domain.split(".")
    for i in range(1, len(parts)):
        parent = ".".join(parts[i:])
        if parent in NEVER_FOLLOW_DOMAINS:
            return True
    return False


def is_external_gov_link(url: str, base_url: str, municipality_name: str = "") -> bool:
    """Check if URL is an external government-related link."""
    if is_same_domain(url, base_url):
        return False

    domain = url_domain(url).lower()
    if not domain:
        return False

    # Never follow social media, search engines, CDNs, etc.
    if _is_blocked_domain(domain):
        return False

    # YouTube is handled separately
    if "youtube.com" in domain or "youtu.be" in domain:
        return False

    # Always follow .gov, .us
    for tld in GOV_TLDS:
        if domain.endswith(tld):
            return True

    # Check for municipality name in domain
    if municipality_name:
        slug = municipality_name.lower().replace(" ", "").replace("-", "")
        domain_clean = domain.replace("-", "").replace(".", "")
        if slug in domain_clean:
            return True

    # Check for gov-related keywords in domain segments.
    # Split domain on "." and "-" so that "port" matches "port.example.com"
    # but NOT "support.microsoft.com".
    domain_segments = set(re.split(r"[.\-]", domain))
    for keyword in GOV_DOMAIN_KEYWORDS:
        # Multi-word keywords (e.g. "economic-development") become segments
        kw_parts = set(keyword.split("-"))
        if kw_parts <= domain_segments:          # all parts present as segments
            return True

    return False


def classify_resource(url: str, link_text: str = "", page_title: str = "") -> str:
    """Classify a resource URL into a civic category."""
    combined = f"{url} {link_text} {page_title}".lower()
    for category, pattern in RESOURCE_CLASSIFICATIONS.items():
        if pattern.search(combined):
            return category
    return "other"


def url_relevance_score(url: str, link_text: str = "") -> int:
    """Score a URL's relevance for BFS prioritization (higher = more relevant)."""
    score = 0
    combined = f"{url} {link_text}".lower()
    # Replace hyphens/underscores with spaces for keyword matching
    combined_norm = combined.replace("-", " ").replace("_", " ")

    for keyword, weight in RELEVANCE_KEYWORDS.items():
        keyword_norm = keyword.replace("-", " ")
        if keyword_norm in combined_norm:
            score += weight

    return score


def md5_url(url: str) -> str:
    """MD5 hash of URL for cache filenames."""
    return hashlib.md5(url.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# State Management
# ---------------------------------------------------------------------------

def load_state() -> dict:
    """Load crawl state from JSON file."""
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            log(f"Warning: Could not load state file: {e}", "WARN")
    return {"municipalities": {}, "meta": {"started": TODAY, "last_updated": TODAY}}


def save_state(state: dict):
    """Atomically save state to JSON file."""
    state["meta"]["last_updated"] = datetime.now().isoformat()
    tmp_path = STATE_FILE.with_suffix(".tmp")
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, default=str)
        os.replace(str(tmp_path), str(STATE_FILE))
    except Exception as e:
        log(f"Error saving state: {e}", "ERROR")


def get_loc_state(state: dict, slug: str) -> dict:
    """Get or create per-municipality state."""
    if slug not in state["municipalities"]:
        state["municipalities"][slug] = {
            "phases_completed": [],
            "entry_point_url": None,
            "entry_point_method": None,
            "bfs": {
                "pages_crawled": 0,
                "max_depth_reached": 0,
                "queue": [],
                "visited": [],
                "documents": [],
                "youtube_refs": [],
                "external_links": [],
                "page_metadata": [],
            },
            "external": {
                "domains_crawled": {},
                "documents": [],
            },
            "youtube": {
                "channels": {},
                "videos": {},
            },
        }
    return state["municipalities"][slug]


# ---------------------------------------------------------------------------
# Seed & Sites Data Loading
# ---------------------------------------------------------------------------

def load_seed() -> List[dict]:
    """Load virginia-municipalities.json seed data."""
    if not SEED_FILE.exists():
        log(f"Seed file not found: {SEED_FILE}", "ERROR")
        sys.exit(1)
    with open(SEED_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("localities", [])


def load_sites() -> dict:
    """Load virginia-municipality-sites.json (page inventories)."""
    if not SITES_FILE.exists():
        return {}
    with open(SITES_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    # Index by slug for fast lookup
    result = {}
    for loc in data.get("localities", []):
        name = loc.get("name", "")
        slug = name.lower().replace(" ", "-").replace(".", "")
        result[slug] = loc
    return result


# ---------------------------------------------------------------------------
# BFS Queue
# ---------------------------------------------------------------------------

@dataclass(order=False)
class CrawlItem:
    """An item in the BFS queue."""
    url: str
    depth: int
    parent_url: str = ""
    link_text: str = ""
    priority: int = 0  # Higher = more relevant (negated for min-heap)

    def __lt__(self, other):
        # Min-heap: negate priority so high-priority items come first.
        # At same priority, prefer shallower depth.
        if self.priority != other.priority:
            return (-self.priority) < (-other.priority)
        return self.depth < other.depth

    def to_dict(self) -> dict:
        return {
            "url": self.url,
            "depth": self.depth,
            "parent_url": self.parent_url,
            "link_text": self.link_text,
            "priority": self.priority,
        }

    @staticmethod
    def from_dict(d: dict) -> "CrawlItem":
        return CrawlItem(
            url=d["url"],
            depth=d["depth"],
            parent_url=d.get("parent_url", ""),
            link_text=d.get("link_text", ""),
            priority=d.get("priority", 0),
        )


class BFSQueue:
    """Priority queue with deduplication and serialization for BFS crawling."""

    def __init__(self):
        self._heap: List[CrawlItem] = []
        self._seen: Set[str] = set()
        self._enqueued_count: int = 0

    def push(self, item: CrawlItem) -> bool:
        """Add item if URL not already seen. Returns True if added."""
        norm = normalize_url(item.url)
        if not norm or norm in self._seen:
            return False
        self._seen.add(norm)
        item.url = norm
        heapq.heappush(self._heap, item)
        self._enqueued_count += 1
        return True

    def pop(self) -> Optional[CrawlItem]:
        """Remove and return highest-priority item, or None if empty."""
        if not self._heap:
            return None
        return heapq.heappop(self._heap)

    def is_empty(self) -> bool:
        return len(self._heap) == 0

    def __len__(self) -> int:
        return len(self._heap)

    @property
    def seen_count(self) -> int:
        return len(self._seen)

    @property
    def enqueued_count(self) -> int:
        return self._enqueued_count

    def has_seen(self, url: str) -> bool:
        return normalize_url(url) in self._seen

    def mark_seen(self, url: str):
        """Mark a URL as seen without enqueuing it."""
        norm = normalize_url(url)
        if norm:
            self._seen.add(norm)

    def serialize(self) -> dict:
        """Serialize queue state for persistence."""
        return {
            "queue": [item.to_dict() for item in self._heap],
            "seen": list(self._seen),
        }

    @staticmethod
    def deserialize(data: dict) -> "BFSQueue":
        """Restore queue from serialized state."""
        q = BFSQueue()
        q._seen = set(data.get("seen", []))
        for item_dict in data.get("queue", []):
            item = CrawlItem.from_dict(item_dict)
            heapq.heappush(q._heap, item)
        q._enqueued_count = len(q._seen)
        return q


# ---------------------------------------------------------------------------
# Page Extraction Functions
# ---------------------------------------------------------------------------

def extract_links_from_page(html: str, page_url: str) -> List[dict]:
    """Extract all <a href> links from HTML, returning normalized URLs with metadata."""
    soup = BeautifulSoup(html, "html.parser")
    links = []
    seen_in_page = set()

    for tag in soup.find_all("a", href=True):
        raw_href = tag["href"].strip()
        if not raw_href:
            continue

        url = normalize_url(raw_href, base_url=page_url)
        if not url or url in seen_in_page:
            continue
        seen_in_page.add(url)

        link_text = tag.get_text(strip=True)[:200]
        # Determine link type
        if is_document_url(url):
            link_type = "document"
        elif "youtube.com" in url or "youtu.be" in url:
            link_type = "youtube"
        else:
            link_type = "page"

        links.append({
            "url": url,
            "text": link_text,
            "type": link_type,
        })

    return links


def extract_documents_from_page(html: str, page_url: str) -> List[dict]:
    """Extract document links (PDF, DOC, XLS, etc.) from HTML."""
    soup = BeautifulSoup(html, "html.parser")
    docs = []
    seen = set()

    for tag in soup.find_all("a", href=True):
        raw_href = tag["href"].strip()
        url = normalize_url(raw_href, base_url=page_url)
        if not url or url in seen:
            continue
        if not is_document_url(url):
            continue
        seen.add(url)

        link_text = tag.get_text(strip=True)[:200]
        ext = os.path.splitext(url_path(url).split("?")[0])[1].lower()

        docs.append({
            "url": url,
            "file_type": ext.lstrip("."),
            "link_text": link_text,
            "discovered_on_page": page_url,
            "civic_category": classify_resource(url, link_text),
        })

    return docs


def extract_youtube_refs_from_page(html: str, page_url: str) -> List[dict]:
    """Extract YouTube video, channel, and playlist references from HTML."""
    refs = []
    seen_ids = set()

    # Iframes (embedded videos)
    for m in YOUTUBE_IFRAME_RE.finditer(html):
        vid = m.group(1)
        if vid not in seen_ids:
            seen_ids.add(vid)
            refs.append({
                "type": "video",
                "video_id": vid,
                "url": f"https://www.youtube.com/watch?v={vid}",
                "discovered_on_page": page_url,
                "embed": True,
            })

    # Parse links from soup
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all("a", href=True):
        href = tag["href"].strip()
        link_text = tag.get_text(strip=True)[:200]

        # Video links
        vm = YOUTUBE_VIDEO_RE.search(href)
        if vm:
            vid = vm.group(1)
            if vid not in seen_ids:
                seen_ids.add(vid)
                refs.append({
                    "type": "video",
                    "video_id": vid,
                    "url": f"https://www.youtube.com/watch?v={vid}",
                    "discovered_on_page": page_url,
                    "link_text": link_text,
                    "embed": False,
                })
            continue

        # Channel links
        cm = YOUTUBE_CHANNEL_RE.search(href)
        if cm:
            channel_id = cm.group(1)
            if channel_id not in seen_ids:
                seen_ids.add(channel_id)
                refs.append({
                    "type": "channel",
                    "channel_id": channel_id,
                    "url": href if href.startswith("http") else f"https://www.youtube.com/{cm.group(0)}",
                    "discovered_on_page": page_url,
                    "link_text": link_text,
                })
            continue

        # Playlist links
        pm = YOUTUBE_PLAYLIST_RE.search(href)
        if pm:
            pl_id = pm.group(1)
            if pl_id not in seen_ids:
                seen_ids.add(pl_id)
                refs.append({
                    "type": "playlist",
                    "playlist_id": pl_id,
                    "url": f"https://www.youtube.com/playlist?list={pl_id}",
                    "discovered_on_page": page_url,
                    "link_text": link_text,
                })

    return refs


def extract_external_gov_links(html: str, page_url: str,
                               municipality_name: str = "") -> List[dict]:
    """Extract external government-related links from HTML."""
    soup = BeautifulSoup(html, "html.parser")
    ext_links = []
    seen = set()

    for tag in soup.find_all("a", href=True):
        href = tag["href"].strip()
        url = normalize_url(href, base_url=page_url)
        if not url or url in seen:
            continue
        seen.add(url)

        if is_external_gov_link(url, page_url, municipality_name):
            link_text = tag.get_text(strip=True)[:200]
            ext_links.append({
                "url": url,
                "domain": url_domain(url),
                "link_text": link_text,
                "discovered_on_page": page_url,
            })

    return ext_links


def extract_page_metadata(html: str, page_url: str) -> dict:
    """Extract page title, headings, and a text preview."""
    soup = BeautifulSoup(html, "html.parser")

    # Title
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else ""

    # Headings
    headings = []
    for level in ("h1", "h2", "h3"):
        for h in soup.find_all(level):
            text = h.get_text(strip=True)
            if text and len(text) < 200:
                headings.append({"level": level, "text": text})

    # Text preview (first 500 chars of body text)
    body = soup.find("body")
    text_preview = ""
    if body:
        # Remove script/style
        for tag in body.find_all(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        raw_text = body.get_text(separator=" ", strip=True)
        text_preview = raw_text[:500]

    # Classification
    classification = classify_resource(page_url, title)

    return {
        "url": page_url,
        "title": title,
        "headings": headings[:20],  # Limit
        "text_preview": text_preview,
        "classification": classification,
    }


# ---------------------------------------------------------------------------
# YouTube Functions
# ---------------------------------------------------------------------------

def check_ytdlp_available() -> bool:
    """Check if yt-dlp is installed."""
    try:
        result = subprocess.run(
            ["yt-dlp", "--version"],
            capture_output=True, text=True, timeout=10,
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False


def check_transcript_api_available() -> bool:
    """Check if youtube-transcript-api is installed."""
    try:
        import youtube_transcript_api  # noqa: F401
        return True
    except ImportError:
        return False


def get_youtube_video_metadata(video_id: str) -> Optional[dict]:
    """Get metadata for a single YouTube video using yt-dlp."""
    url = f"https://www.youtube.com/watch?v={video_id}"
    try:
        result = subprocess.run(
            ["yt-dlp", "--dump-json", "--no-download", "--no-playlist", url],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            log_debug(f"yt-dlp failed for {video_id}: {result.stderr[:200]}")
            return None
        data = json.loads(result.stdout)
        return {
            "video_id": video_id,
            "title": data.get("title", ""),
            "description": data.get("description", "")[:500],
            "duration_seconds": data.get("duration", 0),
            "upload_date": data.get("upload_date", ""),
            "view_count": data.get("view_count", 0),
            "channel_name": data.get("channel", ""),
            "channel_id": data.get("channel_id", ""),
            "url": url,
        }
    except (subprocess.TimeoutExpired, json.JSONDecodeError, Exception) as e:
        log_debug(f"yt-dlp error for {video_id}: {e}")
        return None


def get_youtube_channel_videos(channel_url: str,
                               max_videos: int = 50) -> List[dict]:
    """List videos from a YouTube channel using yt-dlp flat playlist."""
    try:
        result = subprocess.run(
            [
                "yt-dlp", "--dump-json", "--flat-playlist",
                "--playlist-end", str(max_videos),
                channel_url,
            ],
            capture_output=True, text=True, timeout=120,
        )
        if result.returncode != 0:
            log_debug(f"yt-dlp channel listing failed: {result.stderr[:200]}")
            return []
        videos = []
        for line in result.stdout.strip().split("\n"):
            if not line.strip():
                continue
            try:
                entry = json.loads(line)
                videos.append({
                    "video_id": entry.get("id", ""),
                    "title": entry.get("title", ""),
                    "url": entry.get("url", ""),
                    "duration": entry.get("duration"),
                })
            except json.JSONDecodeError:
                continue
        return videos
    except (subprocess.TimeoutExpired, Exception) as e:
        log_debug(f"yt-dlp channel error: {e}")
        return []


def get_youtube_transcript(video_id: str) -> Optional[dict]:
    """Get auto-generated transcript for a video using youtube-transcript-api."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        transcript_list = YouTubeTranscriptApi.get_transcript(
            video_id, languages=["en"]
        )
        full_text = " ".join(entry["text"] for entry in transcript_list)
        return {
            "video_id": video_id,
            "text": full_text,
            "segments": [
                {
                    "start": entry["start"],
                    "duration": entry["duration"],
                    "text": entry["text"],
                }
                for entry in transcript_list
            ],
        }
    except Exception as e:
        log_debug(f"Transcript fetch failed for {video_id}: {e}")
        return None


def save_transcript(slug: str, video_id: str, transcript: dict):
    """Save transcript to municipality cache."""
    transcript_dir = CACHE_DIR / slug / "transcripts"
    transcript_dir.mkdir(parents=True, exist_ok=True)

    # Plain text
    txt_path = transcript_dir / f"{video_id}.txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(transcript["text"])

    # Structured JSON with timestamps
    json_path = transcript_dir / f"{video_id}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(transcript, f, indent=2)

    return str(txt_path.relative_to(CACHE_DIR))


# ---------------------------------------------------------------------------
# Phase A: Entry Point Discovery
# ---------------------------------------------------------------------------

def discover_entry_point_from_inventory(slug: str, sites_data: dict,
                                        base_url: str = "") -> Optional[str]:
    """Search existing page inventory for a government directory URL.

    Returns the shallowest government-directory URL found, or infers the
    top-level ``/Government`` path from deep pages if the root page itself
    wasn't crawled.
    """
    loc_data = sites_data.get(slug)
    if not loc_data:
        return None

    pages = (loc_data.get("site_structure", {}).get("page_inventory", []))
    if not pages:
        return None

    # Score pages by how well they match government directory patterns
    best_url = None
    best_score = 0
    # Also track the shallowest government-prefixed path we see
    shallowest_gov_prefix = None
    shallowest_gov_depth = 999

    for page in pages:
        url = page.get("url", "")
        title = page.get("title", "").lower()
        path = url_path(url)

        for pattern in GOVERNMENT_PAGE_PATTERNS:
            if pattern.search(path):
                path_depth = path.strip("/").count("/") + 1  # segments

                # Track the shallowest gov path prefix
                if path_depth < shallowest_gov_depth:
                    shallowest_gov_depth = path_depth
                    shallowest_gov_prefix = path

                # Score: strongly prefer shallow paths (1-2 segments)
                score = max(1, 20 - path_depth * 3)
                # Bonus for "government" or "departments" in title
                if "government" in title or "departments" in title:
                    score += 5
                # Bonus for being exactly a root-level gov page
                if path_depth <= 2:
                    score += 10
                if score > best_score:
                    best_score = score
                    best_url = url
                break

    # If we only found sub-pages (e.g., /Government/Budget at depth 2+),
    # infer the top-level directory page (e.g., /Government).
    if best_url and shallowest_gov_depth >= 2 and base_url:
        # Extract the first path segment from the shallowest match
        segments = shallowest_gov_prefix.strip("/").split("/")
        if segments:
            inferred = base_url.rstrip("/") + "/" + segments[0]
            return inferred

    return best_url


def discover_entry_point_by_probing(base_url: str, client: HttpClient,
                                    dry_run: bool = False) -> Optional[str]:
    """Probe common CMS paths to find the government directory page."""
    for path in GOVERNMENT_PATH_CANDIDATES:
        probe_url = base_url.rstrip("/") + path
        if dry_run:
            log(f"  [dry-run] Would probe: {probe_url}")
            continue

        try:
            # HEAD first
            resp = client.get(probe_url, timeout=15)
            if resp.status_code == 200:
                # Verify it has navigation content (not just a redirect to homepage)
                text = resp.text[:5000].lower()
                if any(kw in text for kw in [
                    "department", "government", "boards", "commission",
                    "elected officials", "city council", "board of supervisors",
                ]):
                    log(f"  Found government page via probe: {probe_url}")
                    return probe_url
            time.sleep(0.5)
        except Exception as e:
            log_debug(f"  Probe failed for {probe_url}: {e}")
            continue

    return None


def discover_entry_point_from_homepage(base_url: str, client: HttpClient,
                                       dry_run: bool = False) -> Optional[str]:
    """Parse homepage navigation to find government directory link."""
    if dry_run:
        log(f"  [dry-run] Would parse homepage nav: {base_url}")
        return None

    try:
        resp = client.get(base_url, timeout=20)
        if resp.status_code != 200:
            return None

        soup = BeautifulSoup(resp.text, "html.parser")

        # Look in nav elements first
        nav_elements = soup.find_all(["nav", "header"])
        if not nav_elements:
            nav_elements = [soup]

        for nav in nav_elements:
            for link in nav.find_all("a", href=True):
                href = link["href"].strip()
                text = link.get_text(strip=True).lower()
                if any(kw in text for kw in [
                    "government", "departments", "your government",
                    "our government", "city hall", "county government",
                ]):
                    url = normalize_url(href, base_url=base_url)
                    if url and is_same_domain(url, base_url):
                        log(f"  Found government page via homepage nav: {url}")
                        return url

    except Exception as e:
        log_debug(f"  Homepage nav parse failed: {e}")

    return None


def phase_entry_points(localities: List[dict], state: dict,
                       sites_data: dict, client: HttpClient,
                       dry_run: bool = False,
                       slugs_filter: Optional[Set[str]] = None) -> int:
    """Phase A: Discover entry points for all municipalities."""
    log("=" * 60)
    log("PHASE A: Entry Point Discovery")
    log("=" * 60)

    found = 0
    for loc in localities:
        slug = loc.get("slug", "")
        name = loc.get("name", "")
        base_url = loc.get("website_url", "")

        if slugs_filter and slug not in slugs_filter:
            continue
        if not base_url:
            log(f"  {name}: No website URL, skipping")
            continue

        loc_state = get_loc_state(state, slug)

        # Already have an entry point?
        if loc_state.get("entry_point_url") and "entry_points" in loc_state.get("phases_completed", []):
            log(f"  {name}: Already discovered -> {loc_state['entry_point_url']}")
            found += 1
            continue

        log(f"  {name}: Discovering entry point...")

        # Strategy 1: existing page inventory
        url = discover_entry_point_from_inventory(slug, sites_data, base_url=base_url)
        if url:
            loc_state["entry_point_url"] = url
            loc_state["entry_point_method"] = "existing_data"
            log(f"    Found via inventory: {url}")
            found += 1
            if "entry_points" not in loc_state.get("phases_completed", []):
                loc_state.setdefault("phases_completed", []).append("entry_points")
            save_state(state)
            continue

        # Strategy 2: probe common paths
        url = discover_entry_point_by_probing(base_url, client, dry_run)
        if url:
            loc_state["entry_point_url"] = url
            loc_state["entry_point_method"] = "path_probe"
            found += 1
            if "entry_points" not in loc_state.get("phases_completed", []):
                loc_state.setdefault("phases_completed", []).append("entry_points")
            save_state(state)
            continue

        # Strategy 3: homepage navigation
        url = discover_entry_point_from_homepage(base_url, client, dry_run)
        if url:
            loc_state["entry_point_url"] = url
            loc_state["entry_point_method"] = "homepage_nav"
            found += 1
            if "entry_points" not in loc_state.get("phases_completed", []):
                loc_state.setdefault("phases_completed", []).append("entry_points")
            save_state(state)
            continue

        # Fallback: use homepage
        loc_state["entry_point_url"] = base_url
        loc_state["entry_point_method"] = "fallback_homepage"
        log(f"    Fallback: using homepage {base_url}")
        found += 1
        if "entry_points" not in loc_state.get("phases_completed", []):
            loc_state.setdefault("phases_completed", []).append("entry_points")
        save_state(state)

    log(f"Phase A complete: {found} entry points found")
    return found


# ---------------------------------------------------------------------------
# Phase B: BFS Deep Crawl
# ---------------------------------------------------------------------------

def _process_page(url: str, depth: int, client: HttpClient,
                  base_url: str, municipality_name: str,
                  bfs_state: dict) -> Tuple[List[dict], List[dict],
                                            List[dict], List[dict], dict]:
    """
    Fetch and process a single page.
    Returns: (child_links, documents, youtube_refs, external_links, page_meta)
    """
    child_links = []
    documents = []
    youtube_refs = []
    external_links = []
    page_meta = {"url": url, "depth": depth, "title": "", "classification": "other"}

    try:
        resp = client.get(url, timeout=20)
        if resp.status_code != 200:
            log_debug(f"  HTTP {resp.status_code}: {url}")
            return child_links, documents, youtube_refs, external_links, page_meta

        content_type = resp.headers.get("Content-Type", "")
        if "text/html" not in content_type and "application/xhtml" not in content_type:
            return child_links, documents, youtube_refs, external_links, page_meta

        html = resp.text

        # Extract page metadata
        page_meta = extract_page_metadata(html, url)
        page_meta["depth"] = depth

        # Extract all links
        all_links = extract_links_from_page(html, url)

        for link_info in all_links:
            link_url = link_info["url"]
            link_text = link_info["text"]

            if link_info["type"] == "document":
                doc = {
                    "url": link_url,
                    "file_type": os.path.splitext(url_path(link_url).split("?")[0])[1].lstrip(".").lower(),
                    "link_text": link_text,
                    "discovered_on_page": url,
                    "depth": depth,
                    "civic_category": classify_resource(link_url, link_text),
                }
                documents.append(doc)

            elif link_info["type"] == "youtube":
                # Will be parsed more precisely below
                pass

            elif is_same_domain(link_url, base_url):
                if not should_skip_url(link_url) and not is_document_url(link_url):
                    priority = url_relevance_score(link_url, link_text)
                    child_links.append({
                        "url": link_url,
                        "text": link_text,
                        "priority": priority,
                    })

            elif is_external_gov_link(link_url, base_url, municipality_name):
                external_links.append({
                    "url": link_url,
                    "domain": url_domain(link_url),
                    "link_text": link_text,
                    "discovered_on_page": url,
                })

        # Extract YouTube refs (more precise parsing)
        youtube_refs = extract_youtube_refs_from_page(html, url)

    except Exception as e:
        log_debug(f"  Error processing {url}: {e}")

    return child_links, documents, youtube_refs, external_links, page_meta


def phase_bfs_crawl(localities: List[dict], state: dict,
                    client: HttpClient, max_depth: int = 3,
                    max_pages: int = 500, delay: float = 1.5,
                    dry_run: bool = False,
                    slugs_filter: Optional[Set[str]] = None,
                    sites_data: Optional[dict] = None) -> int:
    """Phase B: BFS deep crawl from each municipality's entry point."""
    log("=" * 60)
    log("PHASE B: BFS Deep Crawl")
    log("=" * 60)

    total_pages = 0

    # Ensure entry points exist — auto-discover if Phase A wasn't run
    for loc in localities:
        slug = loc.get("slug", "")
        if slugs_filter and slug not in slugs_filter:
            continue
        loc_state = get_loc_state(state, slug)
        if not loc_state.get("entry_point_url"):
            base_url = loc.get("website_url", "")
            if not base_url:
                continue
            # Try inventory lookup first (no HTTP needed)
            if sites_data:
                url = discover_entry_point_from_inventory(slug, sites_data, base_url=base_url)
                if url:
                    loc_state["entry_point_url"] = url
                    loc_state["entry_point_method"] = "existing_data"
                    log(f"  {slug}: Auto-discovered entry point: {url}")
                    continue
            # Fallback to homepage
            loc_state["entry_point_url"] = base_url
            loc_state["entry_point_method"] = "fallback_homepage"
            log(f"  {slug}: Using homepage as entry point: {base_url}")

    for loc_slug, loc_data in sorted(state["municipalities"].items()):
        if slugs_filter and loc_slug not in slugs_filter:
            continue

        entry_url = loc_data.get("entry_point_url")
        if not entry_url:
            log(f"  {loc_slug}: No entry point, skipping")
            continue

        # Already completed?
        if "bfs" in loc_data.get("phases_completed", []):
            pages_done = loc_data.get("bfs", {}).get("pages_crawled", 0)
            log(f"  {loc_slug}: BFS already completed ({pages_done} pages)")
            total_pages += pages_done
            continue

        log(f"\n  {loc_slug}: BFS from {entry_url}")
        log(f"    max_depth={max_depth}, max_pages={max_pages}")

        # Find base_url and municipality name from localities
        base_url = entry_url
        municipality_name = loc_slug
        for loc in localities if hasattr(localities, '__iter__') else []:
            if loc.get("slug") == loc_slug:
                base_url = loc.get("website_url", entry_url)
                municipality_name = loc.get("name", loc_slug)
                break

        bfs_state = loc_data.setdefault("bfs", {
            "pages_crawled": 0,
            "max_depth_reached": 0,
            "queue": [],
            "visited": [],
            "documents": [],
            "youtube_refs": [],
            "external_links": [],
            "page_metadata": [],
        })

        # Restore or create BFS queue
        if bfs_state.get("queue") and isinstance(bfs_state["queue"], dict):
            # Resuming from serialized queue
            queue = BFSQueue.deserialize(bfs_state["queue"])
            log(f"    Resuming: {len(queue)} items in queue, {queue.seen_count} seen")
        else:
            queue = BFSQueue()
            # Seed with entry point
            queue.push(CrawlItem(
                url=entry_url, depth=0,
                parent_url="", link_text="entry_point",
                priority=100,
            ))
            # Also mark already-visited URLs
            for visited_url in bfs_state.get("visited", []):
                queue.mark_seen(visited_url)

        pages_crawled = bfs_state.get("pages_crawled", 0)
        consecutive_failures = 0
        save_interval = 25

        if dry_run:
            log(f"    [dry-run] Would BFS crawl from {entry_url}")
            log(f"    [dry-run] Queue seeded with 1 item")
            continue

        client.set_phase("bfs")
        client.set_item_id(loc_slug)

        while not queue.is_empty() and pages_crawled < max_pages:
            item = queue.pop()
            if item is None:
                break

            if item.depth > max_depth:
                continue

            log_debug(f"    [{pages_crawled+1}/{max_pages}] depth={item.depth} {item.url[:80]}")

            try:
                child_links, documents, youtube_refs, external_links, page_meta = \
                    _process_page(item.url, item.depth, client,
                                  base_url, municipality_name, bfs_state)

                # Record page metadata
                bfs_state["page_metadata"].append(page_meta)

                # Enqueue children
                for link in child_links:
                    if item.depth + 1 <= max_depth:
                        queue.push(CrawlItem(
                            url=link["url"],
                            depth=item.depth + 1,
                            parent_url=item.url,
                            link_text=link["text"],
                            priority=link["priority"],
                        ))

                # Collect documents (dedup by URL)
                existing_doc_urls = {d["url"] for d in bfs_state["documents"]}
                for doc in documents:
                    if doc["url"] not in existing_doc_urls:
                        bfs_state["documents"].append(doc)
                        existing_doc_urls.add(doc["url"])

                # Collect YouTube refs (dedup)
                existing_yt_ids = set()
                for ref in bfs_state["youtube_refs"]:
                    existing_yt_ids.add(ref.get("video_id", ref.get("channel_id", ref.get("playlist_id", ""))))
                for ref in youtube_refs:
                    ref_id = ref.get("video_id", ref.get("channel_id", ref.get("playlist_id", "")))
                    if ref_id and ref_id not in existing_yt_ids:
                        bfs_state["youtube_refs"].append(ref)
                        existing_yt_ids.add(ref_id)

                # Collect external links (dedup by URL)
                existing_ext_urls = {el["url"] for el in bfs_state["external_links"]}
                for el in external_links:
                    if el["url"] not in existing_ext_urls:
                        bfs_state["external_links"].append(el)
                        existing_ext_urls.add(el["url"])

                pages_crawled += 1
                bfs_state["pages_crawled"] = pages_crawled
                bfs_state["max_depth_reached"] = max(
                    bfs_state.get("max_depth_reached", 0), item.depth
                )

                consecutive_failures = 0

                # Save state periodically
                if pages_crawled % save_interval == 0:
                    bfs_state["queue"] = queue.serialize()
                    bfs_state["visited"] = list(queue._seen)
                    save_state(state)
                    log(f"    Progress: {pages_crawled} pages, "
                        f"{len(bfs_state['documents'])} docs, "
                        f"{len(bfs_state['youtube_refs'])} yt refs, "
                        f"{len(queue)} queued")

                time.sleep(delay)

            except Exception as e:
                log(f"    Error on {item.url[:60]}: {e}", "ERROR")
                consecutive_failures += 1
                if consecutive_failures >= 15:
                    log(f"    15 consecutive failures for {loc_slug}, skipping", "WARN")
                    break

        # Finalize BFS for this municipality
        bfs_state["queue"] = []  # Clear serialized queue on completion
        bfs_state["visited"] = list(queue._seen)
        if "bfs" not in loc_data.get("phases_completed", []):
            loc_data.setdefault("phases_completed", []).append("bfs")
        save_state(state)

        total_pages += pages_crawled
        log(f"  {loc_slug}: BFS complete — {pages_crawled} pages, "
            f"{len(bfs_state['documents'])} docs, "
            f"{len(bfs_state['youtube_refs'])} yt refs, "
            f"{len(bfs_state['external_links'])} ext links")

    log(f"\nPhase B complete: {total_pages} total pages crawled")
    return total_pages


# ---------------------------------------------------------------------------
# Phase C: External Domain Crawl
# ---------------------------------------------------------------------------

def _should_follow_external_domain(domain: str, municipality_name: str,
                                   whitelist: Set[str]) -> bool:
    """Determine if an external domain should be crawled."""
    domain = domain.lower()

    # Explicit whitelist
    if domain in whitelist:
        return True

    # Never follow
    if _is_blocked_domain(domain):
        return False

    # .gov / .us always
    for tld in GOV_TLDS:
        if domain.endswith(tld):
            return True

    # Municipality name in domain
    if municipality_name:
        slug = municipality_name.lower().replace(" ", "").replace("-", "")
        domain_clean = domain.replace("-", "").replace(".", "")
        if slug in domain_clean:
            return True

    # Gov-related keywords in domain segments
    domain_segments = set(re.split(r"[.\-]", domain))
    for keyword in GOV_DOMAIN_KEYWORDS:
        kw_parts = set(keyword.split("-"))
        if kw_parts <= domain_segments:
            return True

    return False


def phase_external_crawl(localities: List[dict], state: dict,
                         client: HttpClient,
                         max_pages_per_domain: int = 50,
                         delay: float = 1.5,
                         dry_run: bool = False,
                         slugs_filter: Optional[Set[str]] = None) -> int:
    """Phase C: Shallow crawl of external government-related domains."""
    log("=" * 60)
    log("PHASE C: External Domain Crawl")
    log("=" * 60)

    total_ext_pages = 0

    for loc_slug, loc_data in sorted(state["municipalities"].items()):
        if slugs_filter and loc_slug not in slugs_filter:
            continue

        bfs_state = loc_data.get("bfs", {})
        external_links = bfs_state.get("external_links", [])
        if not external_links:
            continue

        # Already completed?
        if "external" in loc_data.get("phases_completed", []):
            log(f"  {loc_slug}: External crawl already completed")
            continue

        municipality_name = loc_slug
        for loc in localities:
            if loc.get("slug") == loc_slug:
                municipality_name = loc.get("name", loc_slug)
                break

        # Group external links by domain
        domains: Dict[str, List[dict]] = {}
        for link in external_links:
            d = link.get("domain", "").lower()
            if d:
                domains.setdefault(d, []).append(link)

        ext_state = loc_data.setdefault("external", {
            "domains_crawled": {},
            "documents": [],
        })

        # Per-municipality whitelist (can be set in state file for edge cases)
        whitelist = set(loc_data.get("external_domain_whitelist", []))

        log(f"\n  {loc_slug}: {len(domains)} external domains discovered")

        for domain, links in sorted(domains.items()):
            if not _should_follow_external_domain(domain, municipality_name, whitelist):
                log_debug(f"    Skipping external domain: {domain}")
                continue

            if domain in ext_state["domains_crawled"]:
                log_debug(f"    Already crawled: {domain}")
                continue

            if dry_run:
                log(f"    [dry-run] Would crawl external: {domain} ({len(links)} seed links)")
                continue

            log(f"    Crawling external: {domain} ({len(links)} seed links)")

            domain_docs = []
            pages_this_domain = 0
            visited = set()
            domain_start_time = time.time()
            domain_time_limit = 180  # 3 minutes max per external domain

            client.set_phase("external")

            for link in links[:max_pages_per_domain]:
                # Per-domain time cap
                if time.time() - domain_start_time > domain_time_limit:
                    log(f"      Time limit ({domain_time_limit}s) reached for {domain}")
                    break
                url = link["url"]
                norm = normalize_url(url)
                if norm in visited:
                    continue
                visited.add(norm)

                try:
                    resp = client.get(url, timeout=20)
                    if resp.status_code != 200:
                        continue

                    ct = resp.headers.get("Content-Type", "")
                    if "text/html" not in ct:
                        continue

                    html = resp.text

                    # Extract documents from this page
                    docs = extract_documents_from_page(html, url)
                    for doc in docs:
                        doc["external_domain"] = domain
                        domain_docs.append(doc)

                    # Follow depth=1 links on the same external domain
                    page_links = extract_links_from_page(html, url)
                    for pl in page_links:
                        pl_url = pl["url"]
                        if (is_same_domain(pl_url, url)
                                and pl_url not in visited
                                and not should_skip_url(pl_url)
                                and not is_document_url(pl_url)
                                and pages_this_domain < max_pages_per_domain
                                and time.time() - domain_start_time < domain_time_limit):
                            visited.add(normalize_url(pl_url))

                            try:
                                resp2 = client.get(pl_url, timeout=20)
                                if resp2.status_code == 200:
                                    ct2 = resp2.headers.get("Content-Type", "")
                                    if "text/html" in ct2:
                                        docs2 = extract_documents_from_page(resp2.text, pl_url)
                                        for d2 in docs2:
                                            d2["external_domain"] = domain
                                            domain_docs.append(d2)
                                        pages_this_domain += 1
                                time.sleep(delay)
                            except Exception:
                                pass

                    pages_this_domain += 1
                    time.sleep(delay)

                except Exception as e:
                    log_debug(f"    External page error {url}: {e}")

            # Dedup domain docs by URL
            seen_urls = set()
            unique_docs = []
            for doc in domain_docs:
                if doc["url"] not in seen_urls:
                    seen_urls.add(doc["url"])
                    unique_docs.append(doc)

            ext_state["domains_crawled"][domain] = {
                "pages_crawled": pages_this_domain,
                "documents_found": len(unique_docs),
                "seed_links": len(links),
            }
            ext_state["documents"].extend(unique_docs)
            total_ext_pages += pages_this_domain

            log(f"      {domain}: {pages_this_domain} pages, {len(unique_docs)} docs")
            save_state(state)

        if "external" not in loc_data.get("phases_completed", []):
            loc_data.setdefault("phases_completed", []).append("external")
        save_state(state)

    log(f"\nPhase C complete: {total_ext_pages} external pages crawled")
    return total_ext_pages


# ---------------------------------------------------------------------------
# Phase D: YouTube Discovery
# ---------------------------------------------------------------------------

def phase_youtube(localities: List[dict], state: dict,
                  max_videos_per_channel: int = 50,
                  enable_transcripts: bool = True,
                  dry_run: bool = False,
                  slugs_filter: Optional[Set[str]] = None) -> int:
    """Phase D: YouTube metadata and transcript collection."""
    log("=" * 60)
    log("PHASE D: YouTube Discovery")
    log("=" * 60)

    has_ytdlp = check_ytdlp_available()
    has_transcript_api = check_transcript_api_available()

    if not has_ytdlp:
        log("WARNING: yt-dlp not installed. Skipping YouTube metadata collection.", "WARN")
        log("  Install with: pip install yt-dlp", "WARN")
        if not dry_run:
            return 0

    if enable_transcripts and not has_transcript_api:
        log("WARNING: youtube-transcript-api not installed. Transcripts will be skipped.", "WARN")
        log("  Install with: pip install youtube-transcript-api", "WARN")
        enable_transcripts = False

    total_videos = 0

    for loc_slug, loc_data in sorted(state["municipalities"].items()):
        if slugs_filter and loc_slug not in slugs_filter:
            continue

        bfs_state = loc_data.get("bfs", {})
        yt_refs = bfs_state.get("youtube_refs", [])
        if not yt_refs:
            continue

        # Already completed?
        if "youtube" in loc_data.get("phases_completed", []):
            log(f"  {loc_slug}: YouTube phase already completed")
            continue

        log(f"\n  {loc_slug}: {len(yt_refs)} YouTube references found")

        yt_state = loc_data.setdefault("youtube", {
            "channels": {},
            "videos": {},
        })

        # Separate into channels and individual videos
        channel_refs = [r for r in yt_refs if r.get("type") == "channel"]
        playlist_refs = [r for r in yt_refs if r.get("type") == "playlist"]
        video_refs = [r for r in yt_refs if r.get("type") == "video"]

        # Process channels: list their videos
        for ch_ref in channel_refs:
            ch_id = ch_ref.get("channel_id", "")
            ch_url = ch_ref.get("url", "")
            if not ch_url or ch_id in yt_state["channels"]:
                continue

            if dry_run:
                log(f"    [dry-run] Would list videos from channel: {ch_url}")
                yt_state["channels"][ch_id] = {
                    "url": ch_url,
                    "videos_listed": 0,
                    "dry_run": True,
                }
                continue

            if not has_ytdlp:
                continue

            log(f"    Listing channel: {ch_url}")
            channel_videos = get_youtube_channel_videos(
                ch_url, max_videos=max_videos_per_channel
            )

            yt_state["channels"][ch_id] = {
                "url": ch_url,
                "link_text": ch_ref.get("link_text", ""),
                "discovered_on_page": ch_ref.get("discovered_on_page", ""),
                "total_videos_cataloged": len(channel_videos),
            }

            # Add channel videos to the video processing list
            for cv in channel_videos:
                vid = cv.get("video_id", "")
                if vid and vid not in yt_state["videos"]:
                    video_refs.append({
                        "type": "video",
                        "video_id": vid,
                        "url": f"https://www.youtube.com/watch?v={vid}",
                        "discovered_on_page": ch_url,
                        "from_channel": ch_id,
                    })

            log(f"      Found {len(channel_videos)} videos")
            time.sleep(2)  # Rate limit

        # Process playlists similarly
        for pl_ref in playlist_refs:
            pl_id = pl_ref.get("playlist_id", "")
            pl_url = pl_ref.get("url", "")
            if not pl_url:
                continue

            if dry_run:
                log(f"    [dry-run] Would list playlist: {pl_url}")
                continue

            if not has_ytdlp:
                continue

            log(f"    Listing playlist: {pl_url}")
            pl_videos = get_youtube_channel_videos(
                pl_url, max_videos=max_videos_per_channel
            )
            for pv in pl_videos:
                vid = pv.get("video_id", "")
                if vid and vid not in yt_state["videos"]:
                    video_refs.append({
                        "type": "video",
                        "video_id": vid,
                        "url": f"https://www.youtube.com/watch?v={vid}",
                        "discovered_on_page": pl_url,
                        "from_playlist": pl_id,
                    })
            log(f"      Found {len(pl_videos)} videos")
            time.sleep(2)

        # Process individual videos: metadata + transcripts
        videos_processed = 0
        for v_ref in video_refs:
            vid = v_ref.get("video_id", "")
            if not vid or vid in yt_state["videos"]:
                continue

            if dry_run:
                log(f"    [dry-run] Would fetch metadata for video: {vid}")
                yt_state["videos"][vid] = {"video_id": vid, "dry_run": True}
                total_videos += 1
                continue

            if not has_ytdlp:
                continue

            # Fetch metadata
            meta = get_youtube_video_metadata(vid)
            if meta:
                video_record = {
                    **meta,
                    "discovered_on_page": v_ref.get("discovered_on_page", ""),
                    "from_channel": v_ref.get("from_channel", ""),
                    "from_playlist": v_ref.get("from_playlist", ""),
                    "transcript_available": False,
                    "transcript_path": None,
                    "needs_offline_processing": False,
                }

                # Fetch transcript
                if enable_transcripts:
                    transcript = get_youtube_transcript(vid)
                    if transcript:
                        rel_path = save_transcript(loc_slug, vid, transcript)
                        video_record["transcript_available"] = True
                        video_record["transcript_path"] = rel_path
                    else:
                        video_record["needs_offline_processing"] = True

                yt_state["videos"][vid] = video_record
                videos_processed += 1
                total_videos += 1

                if videos_processed % 10 == 0:
                    save_state(state)
                    log(f"    Progress: {videos_processed} videos processed")

                time.sleep(1)  # Rate limit
            else:
                yt_state["videos"][vid] = {
                    "video_id": vid,
                    "error": "metadata_fetch_failed",
                    "discovered_on_page": v_ref.get("discovered_on_page", ""),
                }

        if "youtube" not in loc_data.get("phases_completed", []):
            loc_data.setdefault("phases_completed", []).append("youtube")
        save_state(state)
        log(f"  {loc_slug}: {videos_processed} videos processed")

    log(f"\nPhase D complete: {total_videos} videos processed")
    return total_videos


# ---------------------------------------------------------------------------
# Phase E: Assembly
# ---------------------------------------------------------------------------

def _build_government_structure(page_metadata: List[dict]) -> dict:
    """Analyze page metadata to identify departments, boards, and commissions."""
    departments = []
    boards_commissions = []
    seen_dept_urls = set()
    seen_bc_urls = set()

    # Patterns for identifying departments vs boards/commissions
    dept_pattern = re.compile(
        r"department|division|office\s*of|bureau|services?$",
        re.IGNORECASE)
    bc_pattern = re.compile(
        r"board|commission|committee|advisory|task\s*force|authority|council",
        re.IGNORECASE)

    for page in page_metadata:
        url = page.get("url", "")
        title = page.get("title", "")
        classification = page.get("classification", "")
        depth = page.get("depth", 0)
        headings = page.get("headings", [])

        # Use the first meaningful heading or title
        name = ""
        for h in headings:
            if h.get("level") == "h1" and h.get("text"):
                name = h["text"]
                break
        if not name:
            name = title.split("|")[0].strip() if title else ""

        if not name or not url:
            continue

        # Check if it has YouTube refs
        has_youtube = "youtube" in page.get("text_preview", "").lower()

        if dept_pattern.search(name) or classification == "department":
            if url not in seen_dept_urls:
                seen_dept_urls.add(url)
                departments.append({
                    "name": name[:200],
                    "url": url,
                    "depth": depth,
                })
        elif bc_pattern.search(name) or classification == "board_commission":
            if url not in seen_bc_urls:
                seen_bc_urls.add(url)
                boards_commissions.append({
                    "name": name[:200],
                    "url": url,
                    "depth": depth,
                    "has_youtube": has_youtube,
                })

    return {
        "departments": departments,
        "commissions_and_boards": boards_commissions,
    }


def phase_assemble(localities: List[dict], state: dict,
                   dry_run: bool = False,
                   slugs_filter: Optional[Set[str]] = None) -> str:
    """Phase E: Compile all discoveries into virginia-gov-resources.json."""
    log("=" * 60)
    log("PHASE E: Assembly")
    log("=" * 60)

    output = {
        "schema": "wecanvote-va-gov-resources-v1",
        "generated": TODAY,
        "state": "Virginia",
        "summary": {
            "total_localities": 0,
            "localities_crawled": 0,
            "total_pages_crawled": 0,
            "total_documents": 0,
            "total_youtube_videos": 0,
            "total_external_domains": 0,
        },
        "localities": [],
    }

    for loc in localities:
        slug = loc.get("slug", "")
        name = loc.get("name", "")

        if slugs_filter and slug not in slugs_filter:
            continue

        output["summary"]["total_localities"] += 1

        loc_state = state.get("municipalities", {}).get(slug, {})
        if not loc_state:
            continue

        bfs_state = loc_state.get("bfs", {})
        ext_state = loc_state.get("external", {})
        yt_state = loc_state.get("youtube", {})

        pages_crawled = bfs_state.get("pages_crawled", 0)
        if pages_crawled == 0 and not loc_state.get("entry_point_url"):
            continue

        output["summary"]["localities_crawled"] += 1
        output["summary"]["total_pages_crawled"] += pages_crawled

        # Build documents list (BFS + external)
        all_docs = list(bfs_state.get("documents", []))
        all_docs.extend(ext_state.get("documents", []))
        output["summary"]["total_documents"] += len(all_docs)

        # Build YouTube data
        yt_videos = []
        yt_channels = []
        for vid, vdata in yt_state.get("videos", {}).items():
            if isinstance(vdata, dict) and not vdata.get("error"):
                yt_videos.append({
                    "video_id": vdata.get("video_id", vid),
                    "title": vdata.get("title", ""),
                    "duration_seconds": vdata.get("duration_seconds", 0),
                    "upload_date": vdata.get("upload_date", ""),
                    "view_count": vdata.get("view_count", 0),
                    "transcript_available": vdata.get("transcript_available", False),
                    "transcript_path": vdata.get("transcript_path"),
                    "needs_offline_processing": vdata.get("needs_offline_processing", False),
                })
        for ch_id, ch_data in yt_state.get("channels", {}).items():
            if isinstance(ch_data, dict):
                yt_channels.append({
                    "channel_id": ch_id,
                    "channel_name": ch_data.get("link_text", ""),
                    "url": ch_data.get("url", ""),
                    "total_videos_cataloged": ch_data.get("total_videos_cataloged", 0),
                })

        output["summary"]["total_youtube_videos"] += len(yt_videos)

        # External domains
        ext_domains = []
        for domain, ddata in ext_state.get("domains_crawled", {}).items():
            ext_domains.append({
                "domain": domain,
                "pages_crawled": ddata.get("pages_crawled", 0),
                "documents_found": ddata.get("documents_found", 0),
            })
        output["summary"]["total_external_domains"] += len(ext_domains)

        # Government structure from page metadata
        gov_structure = _build_government_structure(
            bfs_state.get("page_metadata", [])
        )

        locality_output = {
            "name": name,
            "slug": slug,
            "entry_point": {
                "url": loc_state.get("entry_point_url", ""),
                "discovery_method": loc_state.get("entry_point_method", ""),
            },
            "crawl_stats": {
                "pages_crawled": pages_crawled,
                "max_depth_reached": bfs_state.get("max_depth_reached", 0),
                "phases_completed": loc_state.get("phases_completed", []),
            },
            "government_structure": gov_structure,
            "resources": {
                "documents": all_docs,
                "youtube_videos": yt_videos,
                "youtube_channels": yt_channels,
            },
            "external_domains": ext_domains,
        }

        output["localities"].append(locality_output)

    # Write output
    if dry_run:
        log(f"[dry-run] Would write {len(output['localities'])} localities to {OUTPUT_FILE}")
    else:
        tmp_path = OUTPUT_FILE.with_suffix(".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, default=str)
        os.replace(str(tmp_path), str(OUTPUT_FILE))
        log(f"Wrote {OUTPUT_FILE}")

    log(f"\nPhase E complete:")
    log(f"  Localities: {output['summary']['localities_crawled']}")
    log(f"  Pages crawled: {output['summary']['total_pages_crawled']}")
    log(f"  Documents: {output['summary']['total_documents']}")
    log(f"  YouTube videos: {output['summary']['total_youtube_videos']}")
    log(f"  External domains: {output['summary']['total_external_domains']}")

    return str(OUTPUT_FILE)


# ---------------------------------------------------------------------------
# Document Download (optional)
# ---------------------------------------------------------------------------

def download_discovered_documents(state: dict, client: HttpClient,
                                  delay: float = 1.0,
                                  slugs_filter: Optional[Set[str]] = None) -> int:
    """Download documents discovered during BFS and external crawls."""
    log("=" * 60)
    log("Downloading discovered documents")
    log("=" * 60)

    total_downloaded = 0

    for loc_slug, loc_data in sorted(state["municipalities"].items()):
        if slugs_filter and loc_slug not in slugs_filter:
            continue

        bfs_docs = loc_data.get("bfs", {}).get("documents", [])
        ext_docs = loc_data.get("external", {}).get("documents", [])
        all_docs = bfs_docs + ext_docs

        if not all_docs:
            continue

        pdf_dir = CACHE_DIR / loc_slug / "pdfs"
        pdf_dir.mkdir(parents=True, exist_ok=True)

        downloaded = 0
        client.set_phase("download")
        client.set_item_id(loc_slug)

        for doc in all_docs:
            url = doc.get("url", "")
            if not url:
                continue

            # Generate filename from URL
            url_hash = md5_url(url)[:8]
            ext = doc.get("file_type", "pdf")
            filename = f"deep_{url_hash}.{ext}"
            filepath = pdf_dir / filename

            if filepath.exists():
                continue

            try:
                resp = client.get(url, timeout=30, stream=True)
                if resp.status_code == 200:
                    content = resp.content
                    if len(content) >= 1024:  # Min 1KB
                        with open(filepath, "wb") as f:
                            f.write(content)
                        doc["downloaded_path"] = str(filepath.relative_to(CACHE_DIR))
                        downloaded += 1
                time.sleep(delay)
            except Exception as e:
                log_debug(f"  Download failed {url[:60]}: {e}")

        if downloaded > 0:
            save_state(state)
            log(f"  {loc_slug}: Downloaded {downloaded}/{len(all_docs)} documents")
        total_downloaded += downloaded

    log(f"Download complete: {total_downloaded} documents")
    return total_downloaded


# ---------------------------------------------------------------------------
# Signal Handling
# ---------------------------------------------------------------------------

_global_state = None
_shutting_down = False


def _signal_handler(signum, frame):
    """Handle SIGINT: save state and exit gracefully."""
    global _shutting_down
    if _shutting_down:
        log("Force quit", "WARN")
        sys.exit(1)
    _shutting_down = True
    log("\nInterrupted — saving state...", "WARN")
    if _global_state is not None:
        save_state(_global_state)
        log(f"State saved to {STATE_FILE}")
    sys.exit(0)


# ---------------------------------------------------------------------------
# CLI & Main
# ---------------------------------------------------------------------------

def parse_args():
    parser = argparse.ArgumentParser(
        description="Deep Government Resource Discovery Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    # Target selection
    parser.add_argument(
        "--slug", "-s",
        help="Single municipality slug to process (e.g., arlington)",
    )
    parser.add_argument(
        "--slugs",
        help="Comma-separated list of municipality slugs",
    )

    # Phase selection
    parser.add_argument(
        "--phase",
        choices=["entry_points", "bfs", "external", "youtube", "assemble"],
        help="Run a single phase only",
    )
    parser.add_argument(
        "--youtube-only",
        action="store_true",
        help="Run only the YouTube phase",
    )
    parser.add_argument(
        "--no-youtube",
        action="store_true",
        help="Skip the YouTube phase",
    )
    parser.add_argument(
        "--no-external",
        action="store_true",
        help="Skip the external domain crawl phase",
    )

    # BFS parameters
    parser.add_argument(
        "--max-depth",
        type=int, default=3,
        help="Maximum BFS depth (default: 3)",
    )
    parser.add_argument(
        "--max-pages",
        type=int, default=500,
        help="Maximum pages per municipality BFS (default: 500)",
    )
    parser.add_argument(
        "--delay",
        type=float, default=1.5,
        help="Delay between HTTP requests in seconds (default: 1.5)",
    )

    # External crawl parameters
    parser.add_argument(
        "--max-external-pages",
        type=int, default=50,
        help="Maximum pages per external domain (default: 50)",
    )

    # YouTube parameters
    parser.add_argument(
        "--max-videos-per-channel",
        type=int, default=50,
        help="Maximum videos to list per YouTube channel (default: 50)",
    )
    parser.add_argument(
        "--no-transcripts",
        action="store_true",
        help="Skip transcript fetching",
    )

    # HTTP client
    parser.add_argument(
        "--max-tier",
        type=int, default=2,
        help="Maximum HTTP client tier (1=requests, 2=tls_client, 3=Playwright)",
    )

    # Misc
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from saved state",
    )
    parser.add_argument(
        "--download-docs",
        action="store_true",
        help="Download discovered documents to cache",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview mode: show what would be done without fetching",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug-level logging",
    )

    return parser.parse_args()


def main():
    global _global_state, LOG_LEVEL

    args = parse_args()

    if args.debug:
        LOG_LEVEL = "DEBUG"

    # Install signal handler
    signal.signal(signal.SIGINT, _signal_handler)

    log("Deep Government Resource Discovery Pipeline")
    log(f"Date: {TODAY}")

    # Determine slug filter
    slugs_filter = None
    if args.slug:
        slugs_filter = {args.slug}
    elif args.slugs:
        slugs_filter = {s.strip() for s in args.slugs.split(",")}

    if slugs_filter:
        log(f"Filter: {', '.join(sorted(slugs_filter))}")

    # Load data
    localities = load_seed()
    sites_data = load_sites()

    log(f"Loaded {len(localities)} localities from seed")
    log(f"Loaded page inventories for {len(sites_data)} localities")

    # Load or create state
    if args.resume:
        state = load_state()
        muni_count = len(state.get("municipalities", {}))
        log(f"Resuming from state: {muni_count} municipalities in progress")
    else:
        state = load_state()

    _global_state = state

    # Setup HTTP client
    request_logger = RequestLogger(
        base_dir=CACHE_DIR,
        job_id=f"deep-crawl-{TODAY}",
    )
    client = HttpClient(
        request_logger=request_logger,
        max_tier=args.max_tier,
        phase="init",
    )

    try:
        # Determine which phases to run
        if args.youtube_only:
            phases = ["youtube"]
        elif args.phase:
            phases = [args.phase]
        else:
            phases = ["entry_points", "bfs"]
            if not args.no_external:
                phases.append("external")
            if not args.no_youtube:
                phases.append("youtube")
            phases.append("assemble")

        log(f"Phases: {', '.join(phases)}")

        # Execute phases
        if "entry_points" in phases:
            phase_entry_points(
                localities, state, sites_data, client,
                dry_run=args.dry_run,
                slugs_filter=slugs_filter,
            )

        if "bfs" in phases:
            phase_bfs_crawl(
                localities, state, client,
                max_depth=args.max_depth,
                max_pages=args.max_pages,
                delay=args.delay,
                dry_run=args.dry_run,
                slugs_filter=slugs_filter,
                sites_data=sites_data,
            )

        if "external" in phases:
            phase_external_crawl(
                localities, state, client,
                max_pages_per_domain=args.max_external_pages,
                delay=args.delay,
                dry_run=args.dry_run,
                slugs_filter=slugs_filter,
            )

        if "youtube" in phases:
            phase_youtube(
                localities, state,
                max_videos_per_channel=args.max_videos_per_channel,
                enable_transcripts=not args.no_transcripts,
                dry_run=args.dry_run,
                slugs_filter=slugs_filter,
            )

        if "assemble" in phases:
            phase_assemble(
                localities, state,
                dry_run=args.dry_run,
                slugs_filter=slugs_filter,
            )

        if args.download_docs:
            download_discovered_documents(
                state, client,
                delay=args.delay,
                slugs_filter=slugs_filter,
            )

        # Final state save
        save_state(state)
        log(f"\nState saved to {STATE_FILE}")
        log("Pipeline complete.")

    except KeyboardInterrupt:
        log("\nInterrupted — saving state...", "WARN")
        save_state(state)
        log(f"State saved to {STATE_FILE}")
    finally:
        client.close()
        request_logger.close()


if __name__ == "__main__":
    main()
