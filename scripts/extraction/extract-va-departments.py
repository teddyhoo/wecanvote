#!/usr/bin/env python3
"""Virginia Municipality Department Extraction.

Extracts structured department records from cached municipality pages:
department heads, contact info (phone, email, fax), hours, office location,
services, budget allocations, and announcements.

Two-tier extraction:
  Tier 1 — CivicPlus Directory.aspx (structured HTML tables)
  Tier 2 — Generic (Drupal, WordPress, Revize, custom) via nav + regex

Four phases:
  1. Mine    — offline extraction from cached HTML pages
  2. Crawl   — targeted fetch for missing data
  3. Budget  — budget extraction from cached pages/PDFs
  4. Assemble — deduplicate, score, and output JSON

Usage:
  python3 extract-va-departments.py                        # full pipeline
  python3 extract-va-departments.py --phase mine           # offline only
  python3 extract-va-departments.py --phase crawl          # targeted fetch
  python3 extract-va-departments.py --phase budget         # budget extraction
  python3 extract-va-departments.py --phase assemble       # output assembly
  python3 extract-va-departments.py --locality Alexandria  # single locality
  python3 extract-va-departments.py --skip-crawl           # Phase 1 + 3 + 4
  python3 extract-va-departments.py --verbose              # detailed output
  python3 extract-va-departments.py --resume               # resume from state
"""

import argparse
import hashlib
import json
import os
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SITES_FILE = str(ROOT / "virginia-municipality-sites.json")
SEED_FILE = str(ROOT / "virginia-municipalities.json")
OUTPUT_FILE = str(ROOT / "virginia-municipality-departments.json")
CACHE_DIR = str(ROOT / "municipality-cache")
STATE_FILE = os.path.join(CACHE_DIR, "_dept_extract_state.json")

TODAY = datetime.now().strftime("%Y-%m-%d")
USER_AGENT = "WeCanVote-VA-Dept-Extractor/1.0 (civic data project; polite; cached)"
FETCH_DELAY = 0.75

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

REALISTIC_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36")

VERBOSE = False


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def log(msg):
    print(msg, flush=True)


def vlog(msg):
    if VERBOSE:
        print("  " + msg, flush=True)


# ---------------------------------------------------------------------------
# Utility (reused from crawl-va-municipalities.py)
# ---------------------------------------------------------------------------

def make_slug(name):
    return name.lower().replace(" ", "-").replace(".", "")


def md5_url(url):
    return hashlib.md5(url.encode("utf-8")).hexdigest()


def extract_title(html):
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()[:300]
    return ""


def extract_visible_text(html):
    text = re.sub(r"<script[^>]*>.*?</script>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    text = text.replace("&nbsp;", " ").replace("&#39;", "'").replace("&quot;", '"')
    text = text.replace("&rsquo;", "'").replace("&lsquo;", "'")
    text = text.replace("&mdash;", "—").replace("&ndash;", "–")
    text = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))) if int(m.group(1)) < 65536 else " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_headings(html):
    headings = []
    for m in re.finditer(r"<h([1-6])[^>]*>(.*?)</h\1>", html, re.IGNORECASE | re.DOTALL):
        level = int(m.group(1))
        text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        text = re.sub(r"\s+", " ", text)
        if text:
            headings.append({"level": level, "text": text[:200]})
    return headings[:50]


# ---------------------------------------------------------------------------
# HTTP fetching (matches crawl-va-municipalities.py conventions)
# ---------------------------------------------------------------------------

def fetch_url(url, timeout=30):
    headers = {"User-Agent": USER_AGENT}
    try:
        req = urllib.request.Request(url, headers=headers)
        resp = urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX)
        body = resp.read()
        return resp.getcode(), dict(resp.headers), body
    except urllib.error.HTTPError as e:
        return e.code, {}, b""
    except Exception as e:
        vlog("fetch error: %s -> %s" % (url[:80], e))
        return None, None, None


def fetch_text(url, timeout=30):
    code, headers, body = fetch_url(url, timeout=timeout)
    if code and code < 400 and body:
        ct = headers.get("Content-Type", "")
        charset = "utf-8"
        m = re.search(r"charset=([\w-]+)", ct)
        if m:
            charset = m.group(1)
        try:
            return body.decode(charset, errors="replace")
        except (LookupError, UnicodeDecodeError):
            return body.decode("utf-8", errors="replace")
    return None


def fetch_text_curl_cffi(url, timeout=15):
    try:
        from curl_cffi import requests as curl_requests
        resp = curl_requests.get(url, impersonate="chrome", timeout=timeout)
        if resp.status_code < 400:
            return resp.text
        return None
    except ImportError:
        return None
    except Exception as e:
        vlog("curl_cffi error: %s -> %s" % (url[:80], e))
        return None


def fetch_text_bypass(url, pw_browser=None, timeout=15):
    text = fetch_text_curl_cffi(url, timeout=timeout)
    if text and len(text) > 200 and "Just a moment" not in text[:500]:
        return text
    if pw_browser:
        vlog("curl_cffi blocked, trying Playwright for %s" % url[:60])
        return fetch_text_playwright(url, pw_browser)
    text = fetch_text(url, timeout=timeout)
    if text and len(text) > 200:
        return text
    return None


def fetch_text_playwright(url, browser, timeout=30000):
    ctx = None
    page = None
    try:
        ctx = browser.new_context(user_agent=REALISTIC_UA)
        page = ctx.new_page()
        page.goto(url, timeout=timeout, wait_until="domcontentloaded")
        page.wait_for_timeout(2000)
        html = page.content()
        page.close()
        ctx.close()
        return html
    except Exception as e:
        vlog("playwright error: %s -> %s" % (url[:80], e))
        try:
            if page:
                page.close()
        except Exception:
            pass
        try:
            if ctx:
                ctx.close()
        except Exception:
            pass
        return None


# ---------------------------------------------------------------------------
# State management
# ---------------------------------------------------------------------------

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {"localities": {}, "phase": None}


def save_state(state):
    os.makedirs(CACHE_DIR, exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, STATE_FILE)


def get_loc_state(state, slug):
    if slug not in state["localities"]:
        state["localities"][slug] = {
            "cms_platform": None,
            "departments_raw": [],
            "phases_done": [],
        }
    return state["localities"][slug]


# ---------------------------------------------------------------------------
# CMS Detection
# ---------------------------------------------------------------------------

CIVICPLUS_SIGS = [
    "cpDataLayer", "CivicPlus", "civicplus", "directory-table-row",
    "cp-breadcrumb", "/m/directory/", "CivicEngage",
]
DRUPAL_SIGS = ["drupal", "node--type", "data-drupal-", "drupal-link-system-path"]
WORDPRESS_SIGS = ["wp-content", "wp-includes", "wp-json", "wordpress"]
REVIZE_SIGS = ["revize", "rvwidget", "rv-widget", "revize.com"]


def detect_cms(html):
    if not html:
        return "unknown"
    sample = html[:5000].lower()
    for sig in CIVICPLUS_SIGS:
        if sig.lower() in sample:
            return "civicplus"
    for sig in DRUPAL_SIGS:
        if sig.lower() in sample:
            return "drupal"
    for sig in WORDPRESS_SIGS:
        if sig.lower() in sample:
            return "wordpress"
    for sig in REVIZE_SIGS:
        if sig.lower() in sample:
            return "revize"
    return "other"


# ---------------------------------------------------------------------------
# Regex patterns
# ---------------------------------------------------------------------------

PHONE_LABELED = re.compile(
    r'(?:Phone|Tel|Office|Main|General|Direct|Contact)[\s:#]*'
    r'\(?(\d{3})\)?[-.\s]?(\d{3})[-.\s]?(\d{4})',
    re.IGNORECASE)

PHONE_GENERIC = re.compile(
    r'\(?(\d{3})\)?[-.\s](\d{3})[-.\s](\d{4})')

PHONE_TEL_LINK = re.compile(
    r'href="tel:(\d{3}[-.]?\d{3}[-.]?\d{4})')

FAX_PATTERN = re.compile(
    r'(?:Fax|Facsimile)[\s:#]*\(?(\d{3})\)?[-.\s]?(\d{3})[-.\s]?(\d{4})',
    re.IGNORECASE)

EMAIL_MAILTO = re.compile(r'href="mailto:([^"?]+)"', re.IGNORECASE)

EMAIL_TEXT = re.compile(
    r'[\w.+-]+@[\w-]+\.(?:gov|us|org|com|net|edu)', re.IGNORECASE)

ADDRESS_VA = re.compile(
    r'(\d+\s+[\w\s.]+?'
    r'(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|'
    r'Court|Ct|Way|Pike|Highway|Hwy|Place|Pl|Circle|Cir|Parkway|Pkwy|Trail|Trl)'
    r'\.?'
    r'(?:\s*,?\s*(?:Suite|Ste|Room|Rm|Floor|Fl|#)\s*[\w]+)?'
    r'\s*,?\s*[\w\s]+,?\s*VA\s+\d{5}(?:-\d{4})?)',
    re.IGNORECASE)

HOURS_PATTERN = re.compile(
    r'((?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\w*'
    r'\s*[-–through]+\s*'
    r'(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\w*'
    r'\s*[,:]\s*'
    r'\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|AM|am)'
    r'\s*[-–to]+\s*'
    r'\d{1,2}(?::\d{2})?\s*(?:p\.?m\.?|PM|pm))',
    re.IGNORECASE)

HOURS_SIMPLE = re.compile(
    r'(\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|AM|am)\s*[-–to]+\s*'
    r'\d{1,2}(?::\d{2})?\s*(?:p\.?m\.?|PM|pm)\s*'
    r'(?:Mon\w*\s*[-–]\s*Fri\w*)?)',
    re.IGNORECASE)

LEADER_PATTERN = re.compile(
    r'(?:Director|Manager|Chief|Superintendent|Administrator|Commissioner|'
    r'Coordinator|Head|Secretary|Clerk)'
    r'[:\s,–-]+([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
    re.MULTILINE)

LEADER_TITLED = re.compile(
    r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s*,\s*'
    r'(?:Director|Manager|Chief|Superintendent|Administrator|Commissioner|Coordinator)',
    re.MULTILINE)


# ---------------------------------------------------------------------------
# State/federal department filter
# ---------------------------------------------------------------------------

# Phrases that must appear as substrings to flag as state/federal
STATE_FEDERAL_PHRASES = [
    "department of motor vehicles",
    "virginia department of transportation",
    "department of environmental quality",
    "department of wildlife resources",
    "department of forestry",
    "virginia department of agriculture",
    "virginia department of education",
    "department of homeland security",
    "virginia department of health",
    "virginia department of social services",
    "virginia employment commission",
    "virginia department of corrections",
    "department of juvenile justice",
    "department of labor",
    "virginia department of housing",
    "internal revenue service",
    "social security administration",
    "u.s. postal service",
    "federal emergency management",
    "environmental protection agency",
    "department of veterans affairs",
    "virginia cooperative extension",
]

# Short abbreviations — must match as whole words
STATE_FEDERAL_ABBREVS = re.compile(
    r'\b(?:VDOT|DMV|VDH|DEQ|FEMA|EPA|USPS|IRS)\b', re.IGNORECASE)


def is_state_federal(name):
    name_lower = name.lower().strip()
    # Reject extremely long names (likely extracted from sentences, not dept names)
    if len(name_lower) > 80:
        return True
    for phrase in STATE_FEDERAL_PHRASES:
        if phrase in name_lower:
            return True
    if STATE_FEDERAL_ABBREVS.search(name):
        return True
    # Only filter "Virginia ..." if it's clearly a state agency
    if re.match(r'^virginia\s+(?:department|commission|board)\s+of\s+', name_lower):
        return True
    return False


# ---------------------------------------------------------------------------
# Department category classification
# ---------------------------------------------------------------------------

DEPT_CATEGORIES = {
    "public_safety": re.compile(
        r'police|fire|sheriff|emergency|e-?911|dispatch|public\s*safety|'
        r'animal\s*control|corrections|jail', re.IGNORECASE),
    "finance": re.compile(
        r'finance|treasury|treasurer|tax|revenue|accounting|budget|'
        r'auditor|assessor|commissioner\s*of\s*the\s*revenue|comptroller|'
        r'purchasing|procurement', re.IGNORECASE),
    "public_works": re.compile(
        r'public\s*works|water|sewer|utilities|waste|sanitation|stormwater|'
        r'solid\s*waste|streets|roads|transportation|fleet|facilities',
        re.IGNORECASE),
    "community_development": re.compile(
        r'planning|zoning|building|inspections?|code\s*enforcement|'
        r'community\s*development|economic\s*development|permits?|'
        r'housing|redevelopment', re.IGNORECASE),
    "parks_recreation": re.compile(
        r'parks|recreation|leisure|community\s*center|pool|athletic|'
        r'cultural|arts', re.IGNORECASE),
    "health_human_services": re.compile(
        r'health|human\s*services|social\s*services|mental\s*health|'
        r'aging|senior|youth|community\s*services|family\s*services',
        re.IGNORECASE),
    "administration": re.compile(
        r'city\s*manager|county\s*admin|town\s*manager|clerk|'
        r'human\s*resources|hr|information\s*technology|it\s|'
        r'communications|public\s*information|media|'
        r'general\s*services|risk\s*management|legal|attorney',
        re.IGNORECASE),
    "education_library": re.compile(
        r'library|school|education', re.IGNORECASE),
    "judicial": re.compile(
        r'court|circuit\s*court|general\s*district|juvenile|'
        r'commonwealth\s*attorney|magistrate', re.IGNORECASE),
    "elections": re.compile(
        r'registrar|election|voter|electoral', re.IGNORECASE),
}

CONSTITUTIONAL_OFFICERS = {
    "sheriff", "treasurer", "commissioner of the revenue",
    "commonwealth's attorney", "clerk of circuit court",
    "clerk of the circuit court",
}


def classify_department(name):
    name_lower = name.lower()
    for cat, pat in DEPT_CATEGORIES.items():
        if pat.search(name_lower):
            return cat
    return "general"


def is_constitutional_officer(name):
    name_lower = name.lower().strip()
    for co in CONSTITUTIONAL_OFFICERS:
        if co in name_lower:
            return True
    return False


def canonicalize_name(name):
    """Canonicalize department name: remove 'Department of', 'Division of', etc."""
    name = name.strip()
    name = re.sub(r'^(?:The\s+)?(?:Department|Division|Office|Bureau)\s+of\s+',
                  '', name, flags=re.IGNORECASE)
    name = re.sub(r'\s+(?:Department|Division|Office|Bureau)\s*$',
                  '', name, flags=re.IGNORECASE)
    name = re.sub(r'^\s*[-–—]+\s*', '', name)
    name = re.sub(r'\s+', ' ', name).strip()
    if name:
        name = name[0].upper() + name[1:]
    return name


# ---------------------------------------------------------------------------
# CivicPlus Directory.aspx parser
# ---------------------------------------------------------------------------

def parse_civicplus_directory(html, base_url):
    """Parse CivicPlus Directory.aspx page for department records.

    Returns list of department dicts with name, url, email, phone, indent_level.
    """
    departments = []
    seen_names = set()

    # Parse desktop layout rows (d-sm-flex d-none)
    row_pattern = re.compile(
        r'<div\s+class="directory-table-row\s+row\s+d-sm-flex\s+d-none\s+text-break\s+'
        r'landing-sub-category">(.*?)</div>\s*</div>\s*</div>\s*</div>',
        re.DOTALL | re.IGNORECASE)

    # More forgiving pattern: match each desktop row block
    row_start = re.compile(
        r'<div\s+class="directory-table-row\s+row\s+d-sm-flex\s+d-none\s+text-break\s+'
        r'landing-sub-category">',
        re.IGNORECASE)

    positions = [m.start() for m in row_start.finditer(html)]

    for i, pos in enumerate(positions):
        # Get the chunk from this row to the next desktop row
        end = positions[i + 1] if i + 1 < len(positions) else pos + 5000
        chunk = html[pos:end]

        # Extract department name and URL
        name_match = re.search(
            r'<a\s+href="([^"]+)"\s+class="[^"]*directory-table-cell[^"]*"'
            r'[^>]*style="margin-left:\s*(\d+)px[^"]*"[^>]*>\s*([^<]+)',
            chunk, re.DOTALL | re.IGNORECASE)

        if not name_match:
            # Alternate: simpler link pattern
            name_match = re.search(
                r'<a\s+href="(/m/directory/department\?did=\d+)"[^>]*>\s*([^<]+)',
                chunk, re.DOTALL | re.IGNORECASE)
            if name_match:
                dept_url = urllib.parse.urljoin(base_url, name_match.group(1))
                dept_name = name_match.group(2).strip()
                indent = 0
            else:
                continue
        else:
            dept_url = urllib.parse.urljoin(base_url, name_match.group(1))
            indent = int(name_match.group(2))
            dept_name = name_match.group(3).strip()

        if not dept_name or dept_name.lower() in seen_names:
            continue

        # Extract email
        email_match = re.search(r'href="mailto:([^"?]+)"', chunk, re.IGNORECASE)
        email = email_match.group(1).strip() if email_match else None

        # Extract phone
        phone_match = re.search(r'href="tel:([^"]+)"', chunk, re.IGNORECASE)
        phone = None
        if phone_match:
            raw = phone_match.group(1).strip().rstrip(",")
            digits = re.sub(r'\D', '', raw)
            if len(digits) == 10:
                phone = "%s-%s-%s" % (digits[:3], digits[3:6], digits[6:])
            elif len(digits) == 11 and digits[0] == '1':
                phone = "%s-%s-%s" % (digits[1:4], digits[4:7], digits[7:])

        seen_names.add(dept_name.lower())
        departments.append({
            "name": dept_name,
            "url": dept_url,
            "email": email,
            "phone": phone,
            "indent_level": indent,
        })

    return departments


def parse_civicplus_select_options(html):
    """Parse <select> dropdown for category hierarchy (additional departments)."""
    departments = []
    seen = set()
    for m in re.finditer(
        r'<option\s+value="(\d+)"[^>]*>\s*((?:&nbsp;)*)(.*?)</option>',
        html, re.IGNORECASE | re.DOTALL
    ):
        did = m.group(1)
        nbsp_prefix = m.group(2)
        name = re.sub(r'<[^>]+>', '', m.group(3)).strip()
        name = name.replace("&amp;", "&").replace("&#39;", "'")
        indent = nbsp_prefix.count("&nbsp;")

        if name and name.lower() not in seen and name.lower() != "all categories":
            seen.add(name.lower())
            departments.append({
                "name": name,
                "did": did,
                "indent_level": indent,
            })
    return departments


def parse_civicplus_detail_page(html, base_url):
    """Parse a CivicPlus department detail page for contact info."""
    info = {}

    # Address from contact widget
    addr_match = ADDRESS_VA.search(html)
    if addr_match:
        info["address"] = addr_match.group(1).strip()

    # Fax
    fax_match = FAX_PATTERN.search(html)
    if fax_match:
        info["fax"] = "%s-%s-%s" % (fax_match.group(1), fax_match.group(2), fax_match.group(3))

    # Hours
    text = extract_visible_text(html)
    hours_match = HOURS_PATTERN.search(text)
    if hours_match:
        info["hours"] = hours_match.group(1).strip()
    else:
        hours_match = HOURS_SIMPLE.search(text)
        if hours_match:
            info["hours"] = hours_match.group(1).strip()

    # Leader
    leader_match = LEADER_PATTERN.search(text)
    if leader_match:
        info["head_name"] = leader_match.group(1).strip()
    else:
        leader_match = LEADER_TITLED.search(text)
        if leader_match:
            info["head_name"] = leader_match.group(1).strip()

    # Leader title
    title_match = re.search(
        r'(?:Director|Manager|Chief|Superintendent|Administrator|Commissioner|Coordinator)',
        text)
    if title_match:
        info["head_title"] = title_match.group(0)

    # Additional phones from page
    phones = set()
    for pm in PHONE_TEL_LINK.finditer(html):
        raw = pm.group(1)
        digits = re.sub(r'\D', '', raw)
        if len(digits) == 10:
            phones.add("%s-%s-%s" % (digits[:3], digits[3:6], digits[6:]))
    if phones:
        info["phones"] = list(phones)

    # Additional emails from page
    emails = set()
    for em in EMAIL_MAILTO.finditer(html):
        email = em.group(1).strip()
        if '@' in email and not email.startswith('?'):
            emails.add(email.lower())
    if emails:
        info["emails"] = list(emails)

    return info


# ---------------------------------------------------------------------------
# Generic (non-CivicPlus) extraction
# ---------------------------------------------------------------------------

def extract_nav_department_links(html, base_url):
    """Extract department links from navigation menus."""
    departments = []
    seen_urls = set()

    parsed_base = urllib.parse.urlparse(base_url)
    base_domain = parsed_base.netloc.lower()

    # Nav menu links: <nav> or <ul class="menu..."> containing department-ish links
    dept_link_pattern = re.compile(
        r'<a\s[^>]*href="([^"]+)"[^>]*>\s*(.*?)\s*</a>',
        re.IGNORECASE | re.DOTALL)

    dept_keywords = re.compile(
        r'(?:department|division|office|bureau|services?|'
        r'police|fire|parks|recreation|library|finance|treasurer|'
        r'sheriff|public\s*works|utilities|water|planning|zoning|'
        r'building|inspections?|community|economic|development|'
        r'health|human|social|emergency|court|clerk|assessor|'
        r'commissioner|technology|administration|budget|'
        r'animal|fleet|facilities|communications|attorney)',
        re.IGNORECASE)

    for m in dept_link_pattern.finditer(html):
        href = m.group(1)
        link_text = re.sub(r'<[^>]+>', '', m.group(2)).strip()
        link_text = re.sub(r'\s+', ' ', link_text)

        if not link_text or len(link_text) < 3 or len(link_text) > 100:
            continue
        if href.startswith("#") or href.startswith("javascript:") or href.startswith("mailto:"):
            continue

        full_url = urllib.parse.urljoin(base_url, href)
        parsed_url = urllib.parse.urlparse(full_url)

        # Only same-domain links
        if base_domain not in parsed_url.netloc.lower():
            continue

        if full_url in seen_urls:
            continue

        # Score the link: does URL or text suggest a department page?
        url_lower = full_url.lower()
        is_dept_url = any(kw in url_lower for kw in [
            "department", "division", "office", "/police", "/fire",
            "/parks", "/finance", "/sheriff", "/public-works",
            "/utilities", "/planning", "/health", "/library",
            "/court", "/clerk", "/it/", "/hr/", "/emergency",
        ])
        is_dept_text = bool(dept_keywords.search(link_text))

        if is_dept_url or is_dept_text:
            seen_urls.add(full_url)
            departments.append({
                "name": link_text,
                "url": full_url,
                "source": "nav_menu",
            })

    return departments


def score_page_as_department(url, title, headings, text_preview):
    """Score whether a cached page is a department page (0-10)."""
    score = 0
    combined = "%s %s %s" % (url, title, text_preview[:500])
    combined_lower = combined.lower()

    # URL patterns
    if re.search(r'/departments?/', url, re.IGNORECASE):
        score += 3
    elif re.search(r'/(?:division|office|bureau)/', url, re.IGNORECASE):
        score += 2
    elif re.search(r'/(?:police|fire|sheriff|parks|finance|treasurer|public-works|'
                   r'utilities|planning|health|library|clerk)', url, re.IGNORECASE):
        score += 2

    # Title patterns
    if title:
        title_lower = title.lower()
        if any(kw in title_lower for kw in [
            "department", "division", "office", "bureau",
        ]):
            score += 2
        if any(kw in title_lower for kw in [
            "police", "fire", "sheriff", "parks", "finance",
            "treasurer", "public works", "utilities", "planning",
            "health", "library", "clerk", "emergency",
        ]):
            score += 1

    # Contact info presence suggests it's an org/dept page
    if re.search(r'(?:Phone|Tel|Contact|Email|Office Hours)', combined, re.IGNORECASE):
        score += 1

    return score


def extract_contact_from_page(html, text):
    """Extract contact info from a department page (generic path)."""
    info = {}

    # Phone — prefer labeled phones
    phones = []
    for pm in PHONE_LABELED.finditer(text):
        phone = "%s-%s-%s" % (pm.group(1), pm.group(2), pm.group(3))
        if phone not in phones:
            phones.append(phone)
    if not phones:
        for pm in PHONE_TEL_LINK.finditer(html):
            raw = pm.group(1)
            digits = re.sub(r'\D', '', raw)
            if len(digits) == 10:
                phone = "%s-%s-%s" % (digits[:3], digits[3:6], digits[6:])
                if phone not in phones:
                    phones.append(phone)
    if phones:
        info["phones"] = phones[:3]  # Cap at 3

    # Email — prefer mailto links
    emails = []
    for em in EMAIL_MAILTO.finditer(html):
        email = em.group(1).strip().lower()
        if '@' in email and email not in emails:
            emails.append(email)
    if not emails:
        for em in EMAIL_TEXT.finditer(text):
            email = em.group(0).lower()
            if email not in emails and not email.endswith('.png') and not email.endswith('.jpg'):
                emails.append(email)
    if emails:
        info["emails"] = emails[:3]

    # Address
    addr_match = ADDRESS_VA.search(text)
    if addr_match:
        info["address"] = addr_match.group(1).strip()

    # Fax
    fax_match = FAX_PATTERN.search(text)
    if fax_match:
        info["fax"] = "%s-%s-%s" % (fax_match.group(1), fax_match.group(2), fax_match.group(3))

    # Hours
    hours_match = HOURS_PATTERN.search(text)
    if hours_match:
        info["hours"] = hours_match.group(1).strip()
    else:
        hours_match = HOURS_SIMPLE.search(text)
        if hours_match:
            info["hours"] = hours_match.group(1).strip()

    # Leader
    leader_match = LEADER_PATTERN.search(text)
    if leader_match:
        info["head_name"] = leader_match.group(1).strip()
    else:
        leader_match = LEADER_TITLED.search(text)
        if leader_match:
            info["head_name"] = leader_match.group(1).strip()

    return info


def extract_services_from_page(html, text):
    """Extract services from bulleted lists and link text on a department page."""
    services = []
    seen = set()

    # Bulleted lists: <li> items within the page
    for m in re.finditer(r'<li[^>]*>\s*(?:<a[^>]*>)?\s*([^<]{5,80})', html, re.IGNORECASE):
        svc = m.group(1).strip()
        svc = re.sub(r'\s+', ' ', svc)
        svc_lower = svc.lower()
        # Filter out navigation/boilerplate
        if any(skip in svc_lower for skip in [
            'home', 'contact', 'login', 'sign in', 'skip to', 'menu',
            'search', 'facebook', 'twitter', 'instagram', 'youtube',
            'privacy', 'terms', 'copyright', 'powered by', 'site map',
            'accessibility', 'translate', 'google', 'cookie',
        ]):
            continue
        if svc_lower not in seen and len(svc) > 5:
            seen.add(svc_lower)
            services.append(svc)

    return services[:20]  # Cap at 20


# ---------------------------------------------------------------------------
# Phase 1: Mine cached pages (offline)
# ---------------------------------------------------------------------------

def phase_mine(sites_data, state, single_locality=None, verbose=False):
    """Phase 1: Mine cached pages for department data. No network."""
    log("=" * 60)
    log("PHASE 1: Mine Cached Pages (Offline)")
    log("=" * 60)

    localities = sites_data.get("localities", [])
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]
        if not localities:
            log("ERROR: locality '%s' not found" % single_locality)
            return

    # Load crawl state to get URL-to-file mappings
    crawl_state_file = os.path.join(CACHE_DIR, "_crawl_state.json")
    crawl_state = {}
    if os.path.exists(crawl_state_file):
        with open(crawl_state_file, "r") as f:
            crawl_state = json.load(f)

    total_depts = 0
    total_with_phone = 0
    total_with_email = 0

    for loc in localities:
        name = loc["name"]
        slug = make_slug(name)
        loc_state = get_loc_state(state, slug)
        website_url = loc.get("website_url", "")

        if "mine" in loc_state.get("phases_done", []):
            vlog("[skip] %s — already mined" % name)
            continue

        cache_dir = os.path.join(CACHE_DIR, slug, "pages")
        if not os.path.isdir(cache_dir):
            vlog("[skip] %s — no cached pages" % name)
            loc_state["phases_done"].append("mine")
            save_state(state)
            continue

        # Read first cached page to detect CMS
        html_files = [f for f in os.listdir(cache_dir) if f.endswith(".html")]
        if not html_files:
            vlog("[skip] %s — empty cache" % name)
            loc_state["phases_done"].append("mine")
            save_state(state)
            continue

        # Detect CMS from first page
        first_html_path = os.path.join(cache_dir, html_files[0])
        with open(first_html_path, "r", encoding="utf-8", errors="replace") as f:
            first_html = f.read()
        cms = detect_cms(first_html)
        loc_state["cms_platform"] = cms

        # Build URL->file map from crawl state
        cs_locality = crawl_state.get("localities", {}).get(slug, {})
        pages_discovered = cs_locality.get("pages_discovered", [])
        url_to_file = {}
        for url in pages_discovered:
            h = md5_url(url)
            fpath = os.path.join(cache_dir, "%s.html" % h)
            if os.path.exists(fpath):
                url_to_file[url] = fpath

        log("  [%s] %s — %s — %d cached pages" % (cms, name, website_url[:50], len(html_files)))

        departments = []

        if cms == "civicplus":
            departments = mine_civicplus(
                name, slug, website_url, cache_dir, html_files,
                url_to_file, pages_discovered)
        else:
            departments = mine_generic(
                name, slug, website_url, cache_dir, html_files,
                url_to_file, pages_discovered, cms)

        # Filter state/federal departments
        filtered = []
        for dept in departments:
            if not is_state_federal(dept.get("name", "")):
                filtered.append(dept)
            else:
                vlog("  [filter] state/federal: %s" % dept["name"])

        # Classify and canonicalize
        for dept in filtered:
            dept["category"] = classify_department(dept["name"])
            dept["canonical_name"] = canonicalize_name(dept["name"])
            dept["is_constitutional_officer"] = is_constitutional_officer(dept["name"])

        loc_state["departments_raw"] = filtered
        loc_state["phases_done"].append("mine")
        save_state(state)

        n_phone = sum(1 for d in filtered if d.get("contact", {}).get("phone"))
        n_email = sum(1 for d in filtered if d.get("contact", {}).get("email"))
        total_depts += len(filtered)
        total_with_phone += n_phone
        total_with_email += n_email

        log("    %d departments (phone: %d, email: %d)" %
            (len(filtered), n_phone, n_email))

    log("\nPhase 1 complete: %d departments (%d with phone, %d with email)" %
        (total_depts, total_with_phone, total_with_email))


def mine_civicplus(name, slug, website_url, cache_dir, html_files,
                   url_to_file, pages_discovered):
    """Mine CivicPlus locality: Directory.aspx + detail pages."""
    departments = []
    seen_names = set()

    parsed = urllib.parse.urlparse(website_url)
    base = "%s://%s" % (parsed.scheme, parsed.netloc)

    # Find Directory.aspx in cache
    directory_url_candidates = [
        website_url.rstrip("/") + "/Directory.aspx",
        website_url.rstrip("/") + "/directory.aspx",
        base + "/Directory.aspx",
        base + "/directory.aspx",
    ]

    directory_html = None
    directory_source = None
    for dir_url in directory_url_candidates:
        h = md5_url(dir_url)
        fpath = os.path.join(cache_dir, "%s.html" % h)
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                directory_html = f.read()
            directory_source = dir_url
            break

    # Also search all cached pages for directory-table-row content
    if not directory_html:
        for fname in html_files:
            fpath = os.path.join(cache_dir, fname)
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                content = f.read(10000)
            if "directory-table-row" in content:
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    directory_html = f.read()
                directory_source = "cached page %s" % fname
                break

    if directory_html:
        vlog("Found Directory.aspx: %s" % (directory_source or "unknown"))
        dir_depts = parse_civicplus_directory(directory_html, base)
        vlog("  %d departments from directory table" % len(dir_depts))

        # Also parse <select> options for additional departments
        select_depts = parse_civicplus_select_options(directory_html)
        vlog("  %d categories from dropdown" % len(select_depts))

        # Build from directory table (primary)
        for dd in dir_depts:
            dept_name = dd["name"]
            if dept_name.lower() in seen_names:
                continue
            seen_names.add(dept_name.lower())

            contact = {}
            if dd.get("phone"):
                contact["phone"] = [dd["phone"]]
            if dd.get("email"):
                contact["email"] = [dd["email"]]

            dept = {
                "name": dept_name,
                "url": dd.get("url", ""),
                "contact": contact,
                "head": None,
                "hours": None,
                "services": [],
                "sub_divisions": [],
                "source_pages": [directory_source or ""],
                "indent_level": dd.get("indent_level", 0),
            }

            # Try to find and parse the detail page in cache
            detail_url = dd.get("url", "")
            if detail_url:
                detail_hash = md5_url(detail_url)
                detail_path = os.path.join(cache_dir, "%s.html" % detail_hash)
                if os.path.exists(detail_path):
                    with open(detail_path, "r", encoding="utf-8", errors="replace") as f:
                        detail_html = f.read()
                    detail_info = parse_civicplus_detail_page(detail_html, detail_url)

                    if detail_info.get("address"):
                        contact["address"] = detail_info["address"]
                    if detail_info.get("fax"):
                        contact["fax"] = detail_info["fax"]
                    if detail_info.get("hours"):
                        dept["hours"] = detail_info["hours"]
                    if detail_info.get("head_name"):
                        title = detail_info.get("head_title", "")
                        dept["head"] = {"name": detail_info["head_name"], "title": title}
                    # Merge additional phones/emails
                    if detail_info.get("phones"):
                        existing = set(contact.get("phone", []))
                        for p in detail_info["phones"]:
                            if p not in existing:
                                contact.setdefault("phone", []).append(p)
                    if detail_info.get("emails"):
                        existing = set(contact.get("email", []))
                        for e in detail_info["emails"]:
                            if e not in existing:
                                contact.setdefault("email", []).append(e)

                    # Extract services
                    text = extract_visible_text(detail_html)
                    dept["services"] = extract_services_from_page(detail_html, text)
                    dept["source_pages"].append(detail_url)

            departments.append(dept)

        # Add departments from dropdown that weren't in the table
        for sd in select_depts:
            if sd["name"].lower() not in seen_names:
                seen_names.add(sd["name"].lower())
                detail_url = "%s/m/directory/department?did=%s" % (base, sd["did"])
                dept = {
                    "name": sd["name"],
                    "url": detail_url,
                    "contact": {},
                    "head": None,
                    "hours": None,
                    "services": [],
                    "sub_divisions": [],
                    "source_pages": [directory_source or ""],
                    "indent_level": sd.get("indent_level", 0),
                }

                # Try detail page
                detail_hash = md5_url(detail_url)
                detail_path = os.path.join(cache_dir, "%s.html" % detail_hash)
                if os.path.exists(detail_path):
                    with open(detail_path, "r", encoding="utf-8", errors="replace") as f:
                        detail_html = f.read()
                    detail_info = parse_civicplus_detail_page(detail_html, detail_url)
                    contact = {}
                    if detail_info.get("phones"):
                        contact["phone"] = detail_info["phones"]
                    if detail_info.get("emails"):
                        contact["email"] = detail_info["emails"]
                    if detail_info.get("address"):
                        contact["address"] = detail_info["address"]
                    if detail_info.get("fax"):
                        contact["fax"] = detail_info["fax"]
                    dept["contact"] = contact
                    if detail_info.get("hours"):
                        dept["hours"] = detail_info["hours"]
                    if detail_info.get("head_name"):
                        dept["head"] = {
                            "name": detail_info["head_name"],
                            "title": detail_info.get("head_title", ""),
                        }
                    text = extract_visible_text(detail_html)
                    dept["services"] = extract_services_from_page(detail_html, text)
                    dept["source_pages"].append(detail_url)

                departments.append(dept)

    else:
        vlog("No Directory.aspx found, falling back to generic extraction")
        departments = mine_generic(
            name, slug, website_url, cache_dir, html_files,
            url_to_file, [], "civicplus")

    # Build sub-division hierarchy from indent levels
    build_subdivisions(departments)

    return departments


def mine_generic(name, slug, website_url, cache_dir, html_files,
                 url_to_file, pages_discovered, cms):
    """Mine non-CivicPlus locality: nav menus + page content."""
    departments = []
    seen_names = set()

    parsed = urllib.parse.urlparse(website_url)
    base = "%s://%s" % (parsed.scheme, parsed.netloc)
    base_domain = parsed.netloc.lower()

    # Phase 1a: Extract department links from navigation menus
    # Read first few cached pages to find nav links
    nav_departments = []
    pages_scanned = 0
    for fname in html_files[:10]:  # Scan up to 10 pages for nav
        fpath = os.path.join(cache_dir, fname)
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                html = f.read()
        except Exception:
            continue

        nav_depts = extract_nav_department_links(html, website_url)
        for nd in nav_depts:
            nd_lower = nd["name"].lower()
            if nd_lower not in seen_names:
                seen_names.add(nd_lower)
                nav_departments.append(nd)

        pages_scanned += 1

    vlog("  %d department links from nav menus (%d pages scanned)" %
         (len(nav_departments), pages_scanned))

    # Phase 1b: Score each cached page as a department page
    page_scores = []
    for url, fpath in url_to_file.items():
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                html = f.read()
        except Exception:
            continue

        title = extract_title(html)
        headings = extract_headings(html)
        text = extract_visible_text(html)
        score = score_page_as_department(url, title, headings, text[:500])

        if score >= 2:
            page_scores.append({
                "url": url,
                "file": fpath,
                "title": title,
                "score": score,
                "html": html,
                "text": text,
            })

    page_scores.sort(key=lambda x: -x["score"])
    vlog("  %d pages scored as department pages" % len(page_scores))

    # Phase 1c: Build department records
    # From nav links + matched pages
    for nd in nav_departments:
        dept_name = nd["name"]
        dept_url = nd.get("url", "")
        contact = {}
        head = None
        hours = None
        services = []
        source_pages = []

        # Try to find the department's cached page
        if dept_url:
            dept_hash = md5_url(dept_url)
            dept_path = os.path.join(cache_dir, "%s.html" % dept_hash)
            if os.path.exists(dept_path):
                try:
                    with open(dept_path, "r", encoding="utf-8", errors="replace") as f:
                        dept_html = f.read()
                    dept_text = extract_visible_text(dept_html)
                    contact_info = extract_contact_from_page(dept_html, dept_text)

                    if contact_info.get("phones"):
                        contact["phone"] = contact_info["phones"]
                    if contact_info.get("emails"):
                        contact["email"] = contact_info["emails"]
                    if contact_info.get("address"):
                        contact["address"] = contact_info["address"]
                    if contact_info.get("fax"):
                        contact["fax"] = contact_info["fax"]
                    if contact_info.get("hours"):
                        hours = contact_info["hours"]
                    if contact_info.get("head_name"):
                        head = {
                            "name": contact_info["head_name"],
                            "title": "",
                        }

                    services = extract_services_from_page(dept_html, dept_text)
                    source_pages.append(dept_url)
                except Exception:
                    pass

        departments.append({
            "name": dept_name,
            "url": dept_url,
            "contact": contact,
            "head": head,
            "hours": hours,
            "services": services,
            "sub_divisions": [],
            "source_pages": source_pages,
            "indent_level": 0,
        })

    # Also add departments found by page scoring that aren't already in nav
    for ps in page_scores[:50]:
        # Try to derive department name from title
        title = ps.get("title", "")
        dept_name = title
        # Strip common suffixes like "| City of Alexandria, VA"
        dept_name = re.split(r'\s*[|–—-]\s*(?:City|County|Town)\s', dept_name)[0].strip()
        dept_name = re.sub(r'\s*[|–—]\s*$', '', dept_name).strip()

        if not dept_name or len(dept_name) < 5 or len(dept_name) > 80:
            continue
        if dept_name.lower() in seen_names:
            continue

        # Reject names that look like page titles, not departments
        # (dates, archive labels, meeting references, etc.)
        reject_patterns = re.compile(
            r'(?:^(?:FY|January|February|March|April|May|June|July|August|'
            r'September|October|November|December)\b|'
            r'\barchive[s]?\b|\bminutes\b|\bagenda[s]?\b|'
            r'\b\d{4}\b.*\b(?:report|budget|plan)\b|'
            r'^(?:About|How|What|When|Where|Be a|Apply|Request|Report|'
            r'Sign|Log|View|Download|Submit|Pay|Find)\b)',
            re.IGNORECASE)
        if reject_patterns.search(dept_name):
            continue

        # Only add if the name looks like an organizational unit
        dept_keywords = re.compile(
            r'(?:department|division|office\s+of|bureau|'
            r'police|fire\s+(?:department|station|marshal)|'
            r'sheriff|parks\s+(?:and|&)\s+recreation|library|'
            r'finance|treasurer|public\s*works|utilities|'
            r'planning|health|court|clerk|emergency|'
            r'technology|administration|human\s+(?:resources|services)|'
            r'economic\s+development|community\s+(?:development|services)|'
            r'animal\s+control|building\s+inspections?|'
            r'water|sewer|assessor|registrar|elections?)',
            re.IGNORECASE)
        if not dept_keywords.search(dept_name):
            continue

        seen_names.add(dept_name.lower())
        contact = {}
        head = None
        hours = None

        contact_info = extract_contact_from_page(ps["html"], ps["text"])
        if contact_info.get("phones"):
            contact["phone"] = contact_info["phones"]
        if contact_info.get("emails"):
            contact["email"] = contact_info["emails"]
        if contact_info.get("address"):
            contact["address"] = contact_info["address"]
        if contact_info.get("fax"):
            contact["fax"] = contact_info["fax"]
        if contact_info.get("hours"):
            hours = contact_info["hours"]
        if contact_info.get("head_name"):
            head = {"name": contact_info["head_name"], "title": ""}

        services = extract_services_from_page(ps["html"], ps["text"])

        departments.append({
            "name": dept_name,
            "url": ps["url"],
            "contact": contact,
            "head": head,
            "hours": hours,
            "services": services,
            "sub_divisions": [],
            "source_pages": [ps["url"]],
            "indent_level": 0,
        })

    return departments


def build_subdivisions(departments):
    """Build sub_divisions hierarchy from indent_level."""
    if not departments:
        return

    # Sort by original order (which should be hierarchical for CivicPlus)
    # Build parent stack
    stack = []  # (indent_level, dept_index)

    for i, dept in enumerate(departments):
        indent = dept.get("indent_level", 0)

        # Pop stack until we find a parent with smaller indent
        while stack and stack[-1][0] >= indent:
            stack.pop()

        if stack and indent > 0:
            parent_idx = stack[-1][1]
            parent = departments[parent_idx]
            sub = {
                "name": dept["name"],
                "phone": (dept.get("contact", {}).get("phone", [None]) or [None])[0],
                "email": (dept.get("contact", {}).get("email", [None]) or [None])[0],
            }
            parent["sub_divisions"].append(sub)

        stack.append((indent, i))


# ---------------------------------------------------------------------------
# Phase 2: Targeted Crawl (Network)
# ---------------------------------------------------------------------------

def phase_crawl(sites_data, state, single_locality=None, verbose=False):
    """Phase 2: Targeted crawl for missing department data."""
    log("=" * 60)
    log("PHASE 2: Targeted Crawl for Missing Data")
    log("=" * 60)

    localities = sites_data.get("localities", [])
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]

    pw_browser = None
    pw_instance = None

    try:
        total_fetched = 0
        total_enriched = 0

        for loc in localities:
            name = loc["name"]
            slug = make_slug(name)
            loc_state = get_loc_state(state, slug)
            website_url = loc.get("website_url", "")

            if "crawl" in loc_state.get("phases_done", []):
                continue

            departments = loc_state.get("departments_raw", [])
            if not departments:
                loc_state["phases_done"].append("crawl")
                save_state(state)
                continue

            cms = loc_state.get("cms_platform", "other")
            parsed = urllib.parse.urlparse(website_url)
            base = "%s://%s" % (parsed.scheme, parsed.netloc)

            # Find departments missing contact info
            needs_fetch = []
            for dept in departments:
                contact = dept.get("contact", {})
                has_phone = bool(contact.get("phone"))
                has_email = bool(contact.get("email"))
                dept_url = dept.get("url", "")

                if dept_url and not has_phone and not has_email:
                    # Check if we already have this in cache
                    cache_path = os.path.join(CACHE_DIR, slug, "pages",
                                              "%s.html" % md5_url(dept_url))
                    if not os.path.exists(cache_path):
                        needs_fetch.append(dept)

            # Also check for Directory.aspx if CivicPlus and not in cache
            if cms == "civicplus":
                dir_url = base + "/Directory.aspx"
                dir_cache = os.path.join(CACHE_DIR, slug, "pages",
                                         "%s.html" % md5_url(dir_url))
                if not os.path.exists(dir_cache):
                    needs_fetch.insert(0, {"_special": "directory", "url": dir_url})

            if not needs_fetch:
                loc_state["phases_done"].append("crawl")
                save_state(state)
                continue

            log("  [crawl] %s — %d pages to fetch" % (name, len(needs_fetch)))

            # Cap fetches per locality
            for dept in needs_fetch[:30]:
                url = dept.get("url", "")
                if not url:
                    continue

                vlog("    fetching: %s" % url[:70])
                html = fetch_text_bypass(url, pw_browser)

                if html and len(html) > 200:
                    # Cache it
                    cache_dir = os.path.join(CACHE_DIR, slug, "pages")
                    os.makedirs(cache_dir, exist_ok=True)
                    cache_path = os.path.join(cache_dir, "%s.html" % md5_url(url))
                    with open(cache_path, "w", encoding="utf-8") as f:
                        f.write(html)

                    total_fetched += 1

                    # If this was Directory.aspx, re-mine it
                    if dept.get("_special") == "directory":
                        vlog("    re-mining Directory.aspx")
                        # Will be picked up on next mine run
                    else:
                        # Extract contact info and enrich the department
                        text = extract_visible_text(html)
                        if cms == "civicplus":
                            info = parse_civicplus_detail_page(html, url)
                        else:
                            info = extract_contact_from_page(html, text)

                        contact = dept.get("contact", {})
                        if info.get("phones") and not contact.get("phone"):
                            contact["phone"] = info["phones"]
                        if info.get("emails") and not contact.get("email"):
                            contact["email"] = info["emails"]
                        if info.get("address") and not contact.get("address"):
                            contact["address"] = info["address"]
                        if info.get("fax") and not contact.get("fax"):
                            contact["fax"] = info["fax"]
                        dept["contact"] = contact
                        if info.get("hours") and not dept.get("hours"):
                            dept["hours"] = info["hours"]
                        if info.get("head_name") and not dept.get("head"):
                            dept["head"] = {
                                "name": info["head_name"],
                                "title": info.get("head_title", ""),
                            }
                        total_enriched += 1

                time.sleep(FETCH_DELAY)

            loc_state["phases_done"].append("crawl")
            save_state(state)

        log("\nPhase 2 complete: %d pages fetched, %d departments enriched" %
            (total_fetched, total_enriched))

    finally:
        if pw_browser:
            try:
                pw_browser.close()
            except Exception:
                pass
        if pw_instance:
            try:
                pw_instance.stop()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Phase 3: Budget Extraction
# ---------------------------------------------------------------------------

BUDGET_DEPT_PATTERN = re.compile(
    r'(?:^|\n)\s*([A-Z][\w\s&,/()-]+?)\s+'
    r'\$?\s*([\d,]+(?:\.\d{2})?)\s*$',
    re.MULTILINE)

BUDGET_TABLE_PATTERN = re.compile(
    r'<t[dr][^>]*>\s*([\w\s&,/()-]+?)\s*</t[dr]>\s*'
    r'<t[dr][^>]*>\s*\$?\s*([\d,]+(?:\.\d{2})?)\s*</t[dr]>',
    re.IGNORECASE)


def phase_budget(sites_data, state, single_locality=None, verbose=False):
    """Phase 3: Extract budget allocations from cached pages/PDFs."""
    log("=" * 60)
    log("PHASE 3: Budget Extraction")
    log("=" * 60)

    localities = sites_data.get("localities", [])
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]

    has_pdftotext = False
    try:
        subprocess.run(["pdftotext", "-v"], capture_output=True, timeout=5)
        has_pdftotext = True
        vlog("pdftotext available")
    except (FileNotFoundError, subprocess.TimeoutExpired):
        vlog("pdftotext not available, skipping PDF budget extraction")

    total_budgets = 0

    for loc in localities:
        name = loc["name"]
        slug = make_slug(name)
        loc_state = get_loc_state(state, slug)

        if "budget" in loc_state.get("phases_done", []):
            continue

        departments = loc_state.get("departments_raw", [])
        if not departments:
            loc_state["phases_done"].append("budget")
            save_state(state)
            continue

        # Build department name index for matching
        dept_name_index = {}
        for i, dept in enumerate(departments):
            canon = dept.get("canonical_name", dept["name"]).lower()
            dept_name_index[canon] = i
            # Also index the full name
            dept_name_index[dept["name"].lower()] = i

        budget_found = 0

        # Scan budget-classified pages from the site inventory
        page_inventory = loc.get("site_structure", {}).get("page_inventory", [])
        for page_info in page_inventory:
            if page_info.get("type") != "budget":
                continue

            page_url = page_info.get("url", "")
            if not page_url:
                continue

            # Read cached page
            cache_path = os.path.join(CACHE_DIR, slug, "pages",
                                      "%s.html" % md5_url(page_url))
            if not os.path.exists(cache_path):
                continue

            try:
                with open(cache_path, "r", encoding="utf-8", errors="replace") as f:
                    html = f.read()
            except Exception:
                continue

            text = extract_visible_text(html)

            # Try HTML table extraction
            for m in BUDGET_TABLE_PATTERN.finditer(html):
                dept_text = re.sub(r'<[^>]+>', '', m.group(1)).strip()
                amount_str = m.group(2).replace(",", "")
                try:
                    amount = float(amount_str)
                except ValueError:
                    continue

                if amount < 10000:  # Skip trivially small amounts
                    continue

                # Match to a department
                dept_lower = dept_text.lower()
                matched_idx = dept_name_index.get(dept_lower)
                if matched_idx is None:
                    # Fuzzy: check if any dept name is contained
                    for dname, didx in dept_name_index.items():
                        if dname in dept_lower or dept_lower in dname:
                            matched_idx = didx
                            break

                if matched_idx is not None:
                    dept = departments[matched_idx]
                    if not dept.get("budget", {}).get("amount"):
                        # Try to extract fiscal year from page
                        fy_match = re.search(r'FY\s*(\d{4})', text, re.IGNORECASE)
                        fy = fy_match.group(1) if fy_match else None
                        dept["budget"] = {
                            "amount": amount,
                            "fiscal_year": fy,
                        }
                        budget_found += 1

            # Try text-based extraction
            for m in BUDGET_DEPT_PATTERN.finditer(text):
                dept_text = m.group(1).strip()
                amount_str = m.group(2).replace(",", "")
                try:
                    amount = float(amount_str)
                except ValueError:
                    continue

                if amount < 10000:
                    continue

                dept_lower = dept_text.lower()
                matched_idx = dept_name_index.get(dept_lower)
                if matched_idx is None:
                    for dname, didx in dept_name_index.items():
                        if dname in dept_lower or dept_lower in dname:
                            matched_idx = didx
                            break

                if matched_idx is not None:
                    dept = departments[matched_idx]
                    if not dept.get("budget", {}).get("amount"):
                        fy_match = re.search(r'FY\s*(\d{4})', text, re.IGNORECASE)
                        fy = fy_match.group(1) if fy_match else None
                        dept["budget"] = {"amount": amount, "fiscal_year": fy}
                        budget_found += 1

        # PDF budget extraction
        if has_pdftotext:
            pdf_dir = os.path.join(CACHE_DIR, slug, "pdfs")
            if os.path.isdir(pdf_dir):
                pdf_files = [f for f in os.listdir(pdf_dir) if f.lower().endswith(".pdf")]
                budget_pdfs = [f for f in pdf_files if re.search(
                    r'budget|fiscal|fy.?20\d{2}|operating|capital.?improvement',
                    f, re.IGNORECASE)]

                for pdf_file in budget_pdfs[:20]:  # Process up to 20 budget PDFs
                    pdf_path = os.path.join(pdf_dir, pdf_file)
                    try:
                        fsize = os.path.getsize(pdf_path)
                        if fsize > 100_000_000:  # 100MB hard limit
                            vlog("    skipping extremely large PDF: %s (%.1f MB)" %
                                 (pdf_file, fsize / 1_000_000))
                            continue
                    except OSError:
                        continue
                    # For large budget PDFs (>10MB), extract more pages with longer timeout
                    page_limit = "50" if fsize > 10_000_000 else "20"
                    pdf_timeout = 60 if fsize > 10_000_000 else 15
                    try:
                        result = subprocess.run(
                            ["pdftotext", "-layout", "-l", page_limit, pdf_path, "-"],
                            capture_output=True, text=True, timeout=pdf_timeout)
                        if result.returncode == 0:
                            pdf_text = result.stdout
                            for m in BUDGET_DEPT_PATTERN.finditer(pdf_text):
                                dept_text = m.group(1).strip()
                                amount_str = m.group(2).replace(",", "")
                                try:
                                    amount = float(amount_str)
                                except ValueError:
                                    continue
                                if amount < 10000:
                                    continue

                                dept_lower = dept_text.lower()
                                matched_idx = dept_name_index.get(dept_lower)
                                if matched_idx is None:
                                    for dname, didx in dept_name_index.items():
                                        if dname in dept_lower or dept_lower in dname:
                                            matched_idx = didx
                                            break

                                if matched_idx is not None:
                                    dept = departments[matched_idx]
                                    if not dept.get("budget", {}).get("amount"):
                                        fy_match = re.search(r'FY\s*(\d{4})', pdf_text[:2000])
                                        fy = fy_match.group(1) if fy_match else None
                                        dept["budget"] = {"amount": amount, "fiscal_year": fy}
                                        budget_found += 1
                    except (subprocess.TimeoutExpired, Exception) as e:
                        vlog("    PDF extraction error: %s -> %s" % (pdf_file, e))

        if budget_found > 0:
            log("  [budget] %s — %d departments with budget data" % (name, budget_found))
            total_budgets += budget_found

        loc_state["phases_done"].append("budget")
        save_state(state)

    log("\nPhase 3 complete: %d budget allocations extracted" % total_budgets)


# ---------------------------------------------------------------------------
# Phase 4: Assembly
# ---------------------------------------------------------------------------

def compute_confidence(dept):
    """Compute extraction confidence score for a department."""
    score = 0.30  # Base

    if dept.get("url"):
        score += 0.15
    contact = dept.get("contact", {})
    if contact.get("phone"):
        score += 0.15
    if contact.get("email"):
        score += 0.10
    if contact.get("address"):
        score += 0.10
    if dept.get("head"):
        score += 0.10
    if dept.get("hours"):
        score += 0.05
    if dept.get("services"):
        score += 0.05

    return round(score, 2)


def deduplicate_departments(departments):
    """Deduplicate departments, merging records from multiple pages."""
    merged = {}

    for dept in departments:
        key = dept.get("canonical_name", dept["name"]).lower()

        if key in merged:
            existing = merged[key]
            # Merge contact info
            ec = existing.get("contact", {})
            nc = dept.get("contact", {})
            for field in ["phone", "email"]:
                existing_vals = set(ec.get(field, []))
                new_vals = nc.get(field, [])
                for v in new_vals:
                    if v not in existing_vals:
                        ec.setdefault(field, []).append(v)
            for field in ["address", "fax"]:
                if nc.get(field) and not ec.get(field):
                    ec[field] = nc[field]
            existing["contact"] = ec

            # Merge other fields
            if dept.get("head") and not existing.get("head"):
                existing["head"] = dept["head"]
            if dept.get("hours") and not existing.get("hours"):
                existing["hours"] = dept["hours"]
            if dept.get("url") and not existing.get("url"):
                existing["url"] = dept["url"]
            if dept.get("budget") and not existing.get("budget"):
                existing["budget"] = dept["budget"]

            # Merge services
            existing_svc = set(s.lower() for s in existing.get("services", []))
            for svc in dept.get("services", []):
                if svc.lower() not in existing_svc:
                    existing.setdefault("services", []).append(svc)
                    existing_svc.add(svc.lower())

            # Merge source pages
            existing_pages = set(existing.get("source_pages", []))
            for sp in dept.get("source_pages", []):
                if sp and sp not in existing_pages:
                    existing.setdefault("source_pages", []).append(sp)
                    existing_pages.add(sp)

            # Merge sub_divisions
            existing_subs = set(s["name"].lower() for s in existing.get("sub_divisions", []))
            for sub in dept.get("sub_divisions", []):
                if sub["name"].lower() not in existing_subs:
                    existing.setdefault("sub_divisions", []).append(sub)
                    existing_subs.add(sub["name"].lower())
        else:
            merged[key] = dict(dept)

    return list(merged.values())


def phase_assemble(sites_data, state, single_locality=None, verbose=False):
    """Phase 4: Assemble final output JSON."""
    log("=" * 60)
    log("PHASE 4: Assembly")
    log("=" * 60)

    localities = sites_data.get("localities", [])
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]

    # Load seed data for additional fields
    seed_data = {}
    if os.path.exists(SEED_FILE):
        with open(SEED_FILE, "r") as f:
            seed = json.load(f)
        for sl in seed.get("localities", []):
            seed_data[sl["name"]] = sl

    output_localities = []
    total_depts = 0
    total_with_phone = 0
    total_with_email = 0
    total_with_address = 0
    total_with_head = 0
    localities_with_depts = 0

    for loc in localities:
        name = loc["name"]
        slug = make_slug(name)
        loc_state = get_loc_state(state, slug)
        website_url = loc.get("website_url", "")
        cms = loc_state.get("cms_platform", "unknown")

        departments = loc_state.get("departments_raw", [])

        # Deduplicate
        departments = deduplicate_departments(departments)

        # Format output
        formatted_depts = []
        for dept in departments:
            contact = dept.get("contact", {})

            formatted = {
                "name": dept.get("name", ""),
                "canonical_name": dept.get("canonical_name", dept.get("name", "")),
                "category": dept.get("category", "general"),
                "url": dept.get("url", ""),
                "head": dept.get("head"),
                "contact": {
                    "phone": contact.get("phone", []),
                    "email": contact.get("email", []),
                    "fax": contact.get("fax"),
                    "address": contact.get("address"),
                },
                "hours": dept.get("hours"),
                "services": dept.get("services", []),
                "sub_divisions": dept.get("sub_divisions", []),
                "budget": dept.get("budget", {"amount": None, "fiscal_year": None}),
                "announcements": [],
                "is_constitutional_officer": dept.get("is_constitutional_officer", False),
                "extraction_confidence": compute_confidence(dept),
                "source_pages": dept.get("source_pages", []),
            }
            formatted_depts.append(formatted)

            # Count stats
            if formatted["contact"]["phone"]:
                total_with_phone += 1
            if formatted["contact"]["email"]:
                total_with_email += 1
            if formatted["contact"]["address"]:
                total_with_address += 1
            if formatted["head"]:
                total_with_head += 1

        # Sort: constitutional officers first, then by name
        formatted_depts.sort(key=lambda d: (
            not d["is_constitutional_officer"],
            d["canonical_name"].lower(),
        ))

        total_depts += len(formatted_depts)
        if formatted_depts:
            localities_with_depts += 1

        seed_info = seed_data.get(name, {})
        locality_record = {
            "name": name,
            "type": loc.get("type", seed_info.get("type", "")),
            "slug": slug,
            "website_url": website_url,
            "cms_platform": cms,
            "departments": formatted_depts,
        }
        output_localities.append(locality_record)

    # Sort localities alphabetically
    output_localities.sort(key=lambda l: l["name"])

    output = {
        "schema": "wecanvote-va-municipality-departments-v1",
        "generated": TODAY,
        "summary": {
            "total_localities": len(output_localities),
            "localities_with_departments": localities_with_depts,
            "total_departments": total_depts,
            "departments_with_phone": total_with_phone,
            "departments_with_email": total_with_email,
            "departments_with_address": total_with_address,
            "departments_with_head": total_with_head,
        },
        "localities": output_localities,
    }

    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    log("\nAssembly complete:")
    log("  Output: %s" % OUTPUT_FILE)
    log("  Localities: %d (%d with departments)" %
        (len(output_localities), localities_with_depts))
    log("  Departments: %d" % total_depts)
    log("  With phone: %d" % total_with_phone)
    log("  With email: %d" % total_with_email)
    log("  With address: %d" % total_with_address)
    log("  With head: %d" % total_with_head)

    return output


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    global VERBOSE

    parser = argparse.ArgumentParser(
        description="Extract Virginia municipality department data from cached pages")
    parser.add_argument("--phase", type=str, default=None,
                        choices=["mine", "crawl", "budget", "assemble"],
                        help="Run a single phase")
    parser.add_argument("--locality", type=str, default=None,
                        help="Process a single locality by name")
    parser.add_argument("--skip-crawl", action="store_true",
                        help="Skip Phase 2 (network crawl)")
    parser.add_argument("--verbose", action="store_true",
                        help="Detailed output")
    parser.add_argument("--resume", action="store_true",
                        help="Resume from saved state")
    args = parser.parse_args()

    VERBOSE = args.verbose

    log("Virginia Municipality Department Extractor")
    log("Date: %s" % TODAY)
    log("")

    # Load site inventory
    if not os.path.exists(SITES_FILE):
        log("ERROR: %s not found. Run crawl-va-municipalities.py first." % SITES_FILE)
        sys.exit(1)
    with open(SITES_FILE, "r") as f:
        sites_data = json.load(f)
    log("Loaded %d localities from %s" % (len(sites_data.get("localities", [])), SITES_FILE))

    # Load or initialize state
    if args.resume:
        state = load_state()
        log("Resuming from saved state (%d locality records)" %
            len(state.get("localities", {})))
    else:
        state = load_state()
        if state["localities"]:
            log("Found existing state (%d locality records)" %
                len(state["localities"]))
        else:
            log("Starting fresh extraction")

    # Determine phases
    if args.phase:
        phases = [args.phase]
    else:
        phases = ["mine", "budget", "assemble"]
        if not args.skip_crawl:
            phases = ["mine", "crawl", "budget", "assemble"]

    # Run phases
    if "mine" in phases:
        phase_mine(sites_data, state,
                   single_locality=args.locality,
                   verbose=args.verbose)

    if "crawl" in phases:
        phase_crawl(sites_data, state,
                    single_locality=args.locality,
                    verbose=args.verbose)

    if "budget" in phases:
        phase_budget(sites_data, state,
                     single_locality=args.locality,
                     verbose=args.verbose)

    if "assemble" in phases:
        phase_assemble(sites_data, state,
                       single_locality=args.locality,
                       verbose=args.verbose)

    log("\nDone.")


if __name__ == "__main__":
    main()
