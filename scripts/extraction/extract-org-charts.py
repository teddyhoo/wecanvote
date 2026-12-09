#!/usr/bin/env python3
"""Virginia Municipality Org Chart Extraction.

Builds comprehensive hierarchical org charts per municipality:
department heads, deputies, division heads, staff counts, budget allocations.

Four phases:
  1. mine-html  — enhanced extraction from cached HTML pages
  2. mine-pdf   — PDF extraction (ACFRs, budget docs, org charts)
  3. crawl      — targeted live crawl for missing data
  4. assemble   — build hierarchical JSON, merge, score, output

Usage:
  python3 extract-org-charts.py                                 # full pipeline
  python3 extract-org-charts.py --phase mine-html               # HTML only
  python3 extract-org-charts.py --phase mine-pdf                # PDF only
  python3 extract-org-charts.py --phase crawl                   # live crawl
  python3 extract-org-charts.py --phase assemble                # output assembly
  python3 extract-org-charts.py --locality Chesapeake --verbose  # single locality
  python3 extract-org-charts.py --pilot-only                    # 5 pilot municipalities
  python3 extract-org-charts.py --resume                        # resume from state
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
EXISTING_DEPTS_FILE = str(ROOT / "virginia-municipality-departments.json")
OUTPUT_FILE = str(ROOT / "virginia-municipality-org-charts.json")
CACHE_DIR = str(ROOT / "municipality-cache")
STATE_FILE = os.path.join(CACHE_DIR, "_orgchart_state.json")

TODAY = datetime.now().strftime("%Y-%m-%d")
USER_AGENT = "WeCanVote-VA-OrgChart-Extractor/1.0 (civic data project; polite; cached)"
FETCH_DELAY = 0.75

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

REALISTIC_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36")

VERBOSE = False

PILOT_MUNICIPALITIES = [
    "Chesapeake", "Prince William", "Alexandria", "Fairfax City", "Norfolk",
]


# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

def log(msg):
    print(msg, flush=True)


def vlog(msg):
    if VERBOSE:
        print("  " + msg, flush=True)


# ---------------------------------------------------------------------------
# Utility (reused from extract-va-departments.py)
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
    text = text.replace("&mdash;", "\u2014").replace("&ndash;", "\u2013")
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
# HTTP fetching (matches crawl conventions)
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
            "personnel": [],
            "staff_counts": [],
            "budget_items": [],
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
# Department category classification (reused)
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


def classify_department(name):
    name_lower = name.lower()
    for cat, pat in DEPT_CATEGORIES.items():
        if pat.search(name_lower):
            return cat
    return "general"


# ---------------------------------------------------------------------------
# Enhanced Personnel Title Vocabulary
# ---------------------------------------------------------------------------

# Department head titles
HEAD_TITLES = [
    "City Manager", "County Administrator", "County Executive",
    "Town Manager", "Town Administrator",
    "Director", "Executive Director", "Deputy Director",
    "Chief", "Chief of Police", "Fire Chief", "Police Chief",
    "Sheriff", "Commonwealth's Attorney", "Commonwealth Attorney",
    "Clerk of Circuit Court", "Clerk of the Circuit Court",
    "Commissioner of the Revenue", "Commissioner of Revenue",
    "Treasurer", "City Treasurer", "County Treasurer",
    "Superintendent", "Administrator", "Manager",
    "Commissioner", "Registrar", "General Registrar",
    "City Attorney", "County Attorney", "Town Attorney",
    "City Clerk", "County Clerk", "Town Clerk",
    "City Assessor", "Real Estate Assessor",
    "Comptroller", "Chief Financial Officer", "CFO",
    "Chief Information Officer", "CIO",
    "Chief Technology Officer", "CTO",
    "Chief Operating Officer", "COO",
]

# Deputy/assistant titles
DEPUTY_TITLES = [
    "Deputy City Manager", "Deputy County Administrator",
    "Assistant City Manager", "Assistant County Administrator",
    "Deputy Director", "Assistant Director",
    "Deputy Chief", "Assistant Chief",
    "Deputy Chief of Police", "Assistant Chief of Police",
    "Deputy Fire Chief", "Assistant Fire Chief",
    "Deputy Sheriff", "Undersheriff",
    "Deputy Clerk", "Deputy Treasurer",
    "Deputy Commissioner",
    "Assistant Superintendent",
    "Associate Director",
]

# Division/bureau head titles
DIVISION_TITLES = [
    "Division Chief", "Division Director", "Division Manager",
    "Bureau Chief", "Bureau Commander", "Bureau Director",
    "Section Chief", "Section Head", "Section Manager",
    "Unit Commander", "Unit Supervisor",
    "Branch Chief", "Branch Manager",
    "Program Manager", "Program Director",
]

# Law enforcement specific ranks (hierarchical order)
LAW_ENFORCEMENT_RANKS = [
    "Chief of Police", "Police Chief",
    "Deputy Chief of Police", "Deputy Chief",
    "Assistant Chief of Police", "Assistant Chief",
    "Major", "Commander",
    "Captain", "Lieutenant",
    "Sergeant", "Corporal",
    "Master Police Officer", "Senior Police Officer",
    "Detective", "Investigator",
    "Police Officer", "Officer",
    "School Resource Officer", "SRO",
]

# Fire department ranks
FIRE_RANKS = [
    "Fire Chief",
    "Deputy Fire Chief", "Deputy Chief",
    "Assistant Fire Chief", "Assistant Chief",
    "Battalion Chief",
    "Captain", "Lieutenant",
    "Fire Marshal", "Deputy Fire Marshal",
    "Fire Inspector",
    "Firefighter", "Engineer",
    "Paramedic", "EMT",
]

# Build combined title pattern for regex
ALL_TITLES = HEAD_TITLES + DEPUTY_TITLES + DIVISION_TITLES

# Sort by length descending so longer titles match first
ALL_TITLES_SORTED = sorted(set(ALL_TITLES), key=len, reverse=True)

TITLE_PATTERN_STR = "|".join(re.escape(t) for t in ALL_TITLES_SORTED)

# Also build a simpler keyword-based title pattern for less structured text
TITLE_KEYWORDS = re.compile(
    r'(?:Director|Manager|Chief|Superintendent|Administrator|Commissioner|'
    r'Coordinator|Registrar|Treasurer|Assessor|Attorney|Clerk|Sheriff|'
    r'Comptroller|Auditor|Inspector|Marshal|Colonel|Major|Captain|'
    r'Lieutenant|Commander|Sergeant|Deputy|Assistant)\b',
    re.IGNORECASE)


# ---------------------------------------------------------------------------
# Enhanced Regex Patterns
# ---------------------------------------------------------------------------

# Contact patterns (reused from reference)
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

# Personnel patterns: "Title: Name" (e.g., "Chief of Police: Mark Solesky")
PERSONNEL_TITLE_NAME = re.compile(
    r'(?:' + TITLE_PATTERN_STR + r')'
    r'[:\s,\u2013\u2014-]+\s*'
    r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+(?:Jr|Sr|II|III|IV)\.?)?)',
    re.MULTILINE)

# Personnel patterns: "Name, Title" (e.g., "Mark Solesky, Chief of Police")
PERSONNEL_NAME_TITLE = re.compile(
    r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+(?:Jr|Sr|II|III|IV)\.?)?)'
    r'\s*,\s*'
    r'(' + TITLE_PATTERN_STR + r')',
    re.MULTILINE)

# Personnel patterns: "Name ... Title" (dotted leaders in PDFs)
PERSONNEL_DOTTED = re.compile(
    r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+(?:Jr|Sr|II|III|IV)\.?)?)'
    r'\s*[.·]{3,}\s*'
    r'(' + TITLE_PATTERN_STR + r')',
    re.MULTILINE)

# Simple leader patterns (from reference, expanded)
LEADER_PATTERN = re.compile(
    r'(?:Director|Manager|Chief|Superintendent|Administrator|Commissioner|'
    r'Coordinator|Head|Secretary|Clerk|Registrar|Treasurer|Attorney|'
    r'Assessor|Auditor|Comptroller|Marshal)'
    r'[:\s,\u2013-]+([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)',
    re.MULTILINE)

LEADER_TITLED = re.compile(
    r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s*,\s*'
    r'(?:Director|Manager|Chief|Superintendent|Administrator|Commissioner|'
    r'Coordinator|Registrar|Treasurer|Attorney|Assessor|Auditor)',
    re.MULTILINE)

# Staff count patterns
STAFF_COUNT_PATTERNS = [
    # "450 employees" or "staff of 200" or "FTE: 300"
    re.compile(r'(\d{1,5})\s+(?:employees?|staff\s+members?|personnel|workers?)',
               re.IGNORECASE),
    re.compile(r'(?:staff|team)\s+of\s+(\d{1,5})', re.IGNORECASE),
    re.compile(r'(?:FTE|full[- ]time\s+equivalent)s?\s*[:\s]+(\d{1,5})', re.IGNORECASE),
    re.compile(r'(\d{1,5})\s+(?:FTE|full[- ]time\s+equivalent)', re.IGNORECASE),
    re.compile(r'(?:approximately|about|nearly|over|more\s+than)\s+(\d{1,5})\s+'
               r'(?:employees?|staff|personnel|sworn\s+officers?)', re.IGNORECASE),
    re.compile(r'(\d{1,5})\s+(?:sworn\s+(?:officers?|personnel)|firefighters?|'
               r'police\s+officers?|deputies)', re.IGNORECASE),
    re.compile(r'(?:authorized|budgeted|funded)\s+(?:positions?|FTEs?)\s*[:\s]+(\d{1,5})',
               re.IGNORECASE),
    re.compile(r'(?:workforce|headcount|staffing)\s*[:\s]+(\d{1,5})', re.IGNORECASE),
]

# Budget patterns (enhanced)
BUDGET_DEPT_PATTERN = re.compile(
    r'(?:^|\n)\s*([A-Z][\w\s&,/()-]+?)\s+'
    r'\$?\s*([\d,]+(?:\.\d{2})?)\s*$',
    re.MULTILINE)

BUDGET_TABLE_PATTERN = re.compile(
    r'<t[dr][^>]*>\s*([\w\s&,/()-]+?)\s*</t[dr]>\s*'
    r'<t[dr][^>]*>\s*\$?\s*([\d,]+(?:\.\d{2})?)\s*</t[dr]>',
    re.IGNORECASE)

BUDGET_INLINE = re.compile(
    r'(?:budget|appropriation|expenditure|allocation)\s*(?:of|:)?\s*\$\s*([\d,]+(?:\.\d{2})?)',
    re.IGNORECASE)


# ---------------------------------------------------------------------------
# Name validation
# ---------------------------------------------------------------------------

# Common false positive names (generic words that happen to be capitalized)
FALSE_POSITIVE_NAMES = {
    "the city", "the county", "the town", "our staff", "the department",
    "the office", "the division", "the bureau", "the board",
    "new york", "click here", "read more", "learn more", "view more",
    "see more", "contact us", "about us", "more information",
    "home page", "main page", "web page", "site map",
    "united states", "virginia beach", "social media",
    "public safety", "public works", "human resources",
    "general services", "community development", "economic development",
    "information technology", "code enforcement",
    "fiscal year", "annual report",
    "conference room", "meeting room", "council chambers",
    "city hall", "county building", "town hall",
    "salary schedule", "audit reports", "report fraud",
    "physical address", "mailing address",
    "city manager commissioner", "street closures",
    "follow us", "share this", "print this",
    "cox associates", "independent auditors",
}

# Valid name prefixes/suffixes
NAME_PREFIXES = {"dr", "mr", "mrs", "ms", "hon", "rev"}
NAME_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "esq", "phd", "md"}


def validate_person_name(name):
    """Validate that a string is likely a real person's name."""
    if not name or not isinstance(name, str):
        return False

    name = name.strip()

    # Length checks
    if len(name) < 4 or len(name) > 60:
        return False

    # Must contain at least a first and last name (space-separated)
    parts = name.split()
    if len(parts) < 2:
        return False

    # Strip common prefixes/suffixes for validation
    clean_parts = []
    for p in parts:
        p_clean = p.rstrip(".,").lower()
        if p_clean not in NAME_PREFIXES and p_clean not in NAME_SUFFIXES:
            clean_parts.append(p)

    if len(clean_parts) < 2:
        return False

    # Each significant part should start with uppercase
    for p in clean_parts:
        if not p[0].isupper() and p not in ("de", "van", "von", "la", "le", "da", "di"):
            return False

    # Reject known false positives
    if name.lower() in FALSE_POSITIVE_NAMES:
        return False

    # Reject names starting with "The "
    if name.startswith("The ") or name.startswith("the "):
        return False

    # Reject if it looks like a department or title name
    dept_words = {"department", "division", "office", "bureau", "board",
                  "commission", "committee", "authority", "services",
                  "center", "agency", "program", "section", "unit"}
    title_words = {"chief", "deputy", "assistant", "director", "manager",
                   "fire", "police", "officer", "city", "county", "town",
                   "operations", "staff", "attorney", "magistrate",
                   "procurement", "administrator", "commissioner",
                   "registrar", "treasurer", "resource", "email",
                   "information", "technology", "superintendent"}
    name_words_lower = {w.lower().rstrip(".,") for w in parts}
    if name_words_lower & dept_words:
        return False
    # If more than half the words are title words, reject
    title_overlap = name_words_lower & title_words
    if len(title_overlap) >= len(clean_parts) * 0.5 and len(clean_parts) <= 3:
        return False
    # Reject if first word is a common title/role word (not a plausible first name)
    first_lower = clean_parts[0].lower()
    obvious_non_names = {"deputy", "assistant", "chief", "operations", "fire",
                         "police", "staff", "email", "procurement", "magistrate",
                         "resource"}
    if first_lower in obvious_non_names:
        return False
    # Reject organizational/job-related terms appearing as "names"
    org_first_names = {"animal", "community", "comprehensive", "current",
                       "public", "employment", "chesapeake", "norfolk",
                       "alexandria", "fairfax", "prince", "general",
                       "human", "economic", "emergency", "building",
                       "code", "real", "circuit", "social", "water",
                       "solid", "storm", "fleet", "risk", "budget",
                       "works", "juvenile", "mental", "behavioral",
                       "customer", "facilities", "waste", "capital",
                       "environmental", "strategic", "neighborhood",
                       "transportation", "stormwater", "geographic",
                       "special", "internal", "external", "technical",
                       "municipal", "regional", "federal", "state",
                       "urban", "rural", "senior", "youth",
                       "volunteer", "parking", "traffic", "zoning",
                       "eviction", "follow", "click", "learn",
                       "general", "government", "municipal"}
    if first_lower in org_first_names and len(clean_parts) == 2:
        second_lower = clean_parts[1].lower()
        if second_lower in title_words | org_first_names | {"shelter", "programs",
                "planning", "utilities", "design", "services", "resources",
                "development", "enforcement", "estate", "court", "candidate",
                "interest", "relations", "affairs", "management", "waste",
                "construction", "maintenance", "improvement", "service",
                "control", "safety", "review", "inspection", "compliance",
                "prevention", "protection", "assessment", "collection",
                "recovery", "systems", "operations", "support", "center",
                "projects", "matters", "coordination", "outreach",
                "engagement", "initiative", "implementation",
                "government", "procedures", "us", "here"}:
            return False

    # Reject if it contains digits (except in suffixes like "III")
    for p in clean_parts:
        if any(c.isdigit() for c in p):
            return False

    # Reject if it contains suspicious punctuation
    if any(c in name for c in ['@', '#', '$', '%', '&', '*', '(', ')', '/', '\\']):
        return False

    # Reject all-caps (likely an acronym or header)
    if name == name.upper() and len(name) > 5:
        return False

    return True


# ---------------------------------------------------------------------------
# HTML Structure Analysis for Personnel
# ---------------------------------------------------------------------------

def extract_personnel_from_html_structure(html):
    """Extract personnel from HTML structural patterns (cards, bios, tables)."""
    personnel = []

    # Pattern 1: Staff cards with name in heading and title in paragraph
    # <div class="staff-card"><h3>John Smith</h3><p>Director of Finance</p></div>
    card_patterns = [
        # h3/h4 name followed by p title
        re.compile(
            r'<h[34][^>]*>\s*([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+(?:Jr|Sr|II|III|IV)\.?)?)\s*</h[34]>'
            r'\s*<p[^>]*>\s*(' + TITLE_PATTERN_STR + r')',
            re.IGNORECASE | re.DOTALL),
        # div with class containing staff/bio/team/personnel + name pattern
        re.compile(
            r'<div[^>]*class="[^"]*(?:staff|bio|team|personnel|employee|official|leader|contact)[^"]*"[^>]*>'
            r'.*?<(?:h[2-5]|strong|b|span[^>]*class="[^"]*name[^"]*")[^>]*>\s*'
            r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+(?:Jr|Sr|II|III|IV)\.?)?)\s*'
            r'</(?:h[2-5]|strong|b|span)>'
            r'.*?(?:<(?:p|span|div)[^>]*>\s*(' + TITLE_PATTERN_STR + r'))',
            re.IGNORECASE | re.DOTALL),
    ]

    for pat in card_patterns:
        for m in pat.finditer(html):
            name = re.sub(r'\s+', ' ', m.group(1)).strip()
            title = re.sub(r'\s+', ' ', m.group(2)).strip()
            if validate_person_name(name):
                personnel.append({
                    "name": name,
                    "title": title,
                    "source": "html_structure",
                    "confidence": 0.85,
                })

    # Pattern 2: Tables with Name/Title columns
    # Look for <table> with header row containing Name and Title
    table_pattern = re.compile(
        r'<table[^>]*>(.*?)</table>', re.IGNORECASE | re.DOTALL)

    for table_match in table_pattern.finditer(html):
        table_html = table_match.group(1)

        # Check if header row has name/title columns
        header_match = re.search(
            r'<t(?:head|r)[^>]*>\s*(?:<t[hd][^>]*>.*?</t[hd]>\s*)*</t(?:head|r)>',
            table_html, re.IGNORECASE | re.DOTALL)
        if not header_match:
            continue

        header_text = extract_visible_text(header_match.group(0)).lower()
        has_name_col = any(w in header_text for w in ["name", "official", "officer", "staff"])
        has_title_col = any(w in header_text for w in ["title", "position", "role", "rank"])

        if not (has_name_col and has_title_col):
            continue

        # Find column indices
        header_cells = re.findall(r'<t[hd][^>]*>(.*?)</t[hd]>',
                                   header_match.group(0), re.IGNORECASE | re.DOTALL)
        name_col = -1
        title_col = -1
        for ci, cell in enumerate(header_cells):
            cell_text = extract_visible_text(cell).lower()
            if any(w in cell_text for w in ["name", "official", "officer"]) and name_col < 0:
                name_col = ci
            elif any(w in cell_text for w in ["title", "position", "role"]) and title_col < 0:
                title_col = ci

        if name_col < 0 or title_col < 0:
            continue

        # Parse data rows
        rows = re.finditer(r'<tr[^>]*>(.*?)</tr>', table_html, re.IGNORECASE | re.DOTALL)
        first_row = True
        for row_match in rows:
            if first_row:
                first_row = False
                continue  # Skip header row

            cells = re.findall(r'<td[^>]*>(.*?)</td>',
                               row_match.group(1), re.IGNORECASE | re.DOTALL)
            if len(cells) > max(name_col, title_col):
                name = extract_visible_text(cells[name_col]).strip()
                title = extract_visible_text(cells[title_col]).strip()
                if validate_person_name(name) and len(title) > 2:
                    personnel.append({
                        "name": name,
                        "title": title,
                        "source": "html_table",
                        "confidence": 0.90,
                    })

    # Pattern 3: <strong>Name</strong> followed by title text or vice versa
    strong_name_patterns = [
        re.compile(
            r'<(?:strong|b)>\s*([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+(?:Jr|Sr|II|III|IV)\.?)?)\s*'
            r'</(?:strong|b)>\s*(?:<br\s*/?>|,|\s*[-\u2013\u2014]\s*)\s*'
            r'(' + TITLE_PATTERN_STR + r')',
            re.IGNORECASE),
        re.compile(
            r'<(?:strong|b)>\s*(' + TITLE_PATTERN_STR + r')\s*</(?:strong|b)>\s*'
            r'(?:<br\s*/?>|:|\s*[-\u2013\u2014]\s*)\s*'
            r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+(?:Jr|Sr|II|III|IV)\.?)?)',
            re.IGNORECASE),
    ]

    for pat in strong_name_patterns:
        for m in pat.finditer(html):
            g1 = re.sub(r'\s+', ' ', m.group(1)).strip()
            g2 = re.sub(r'\s+', ' ', m.group(2)).strip()
            # Determine which is name and which is title
            if validate_person_name(g1) and not validate_person_name(g2):
                personnel.append({
                    "name": g1, "title": g2,
                    "source": "html_strong", "confidence": 0.80,
                })
            elif validate_person_name(g2) and not validate_person_name(g1):
                personnel.append({
                    "name": g2, "title": g1,
                    "source": "html_strong", "confidence": 0.80,
                })

    return personnel


def extract_personnel_from_text(text):
    """Extract personnel from visible text using regex patterns."""
    personnel = []

    # Title: Name pattern
    for m in PERSONNEL_TITLE_NAME.finditer(text):
        name = m.group(1).strip()
        # Find the title that matched
        title_match = re.match(r'(' + TITLE_PATTERN_STR + r')', m.group(0), re.IGNORECASE)
        title = title_match.group(1) if title_match else ""
        if validate_person_name(name):
            personnel.append({
                "name": name, "title": title,
                "source": "text_title_name", "confidence": 0.75,
            })

    # Name, Title pattern
    for m in PERSONNEL_NAME_TITLE.finditer(text):
        name = m.group(1).strip()
        title = m.group(2).strip()
        if validate_person_name(name):
            personnel.append({
                "name": name, "title": title,
                "source": "text_name_title", "confidence": 0.75,
            })

    # Simpler leader patterns (fallback)
    for m in LEADER_PATTERN.finditer(text):
        name = m.group(1).strip()
        title_m = re.match(
            r'(Director|Manager|Chief|Superintendent|Administrator|Commissioner|'
            r'Coordinator|Registrar|Treasurer|Attorney|Assessor|Auditor)',
            m.group(0), re.IGNORECASE)
        title = title_m.group(1) if title_m else ""
        if validate_person_name(name):
            # Check we don't already have this person
            if not any(p["name"] == name for p in personnel):
                personnel.append({
                    "name": name, "title": title,
                    "source": "text_leader", "confidence": 0.65,
                })

    for m in LEADER_TITLED.finditer(text):
        name = m.group(1).strip()
        title_m = re.search(
            r'(Director|Manager|Chief|Superintendent|Administrator|Commissioner|'
            r'Coordinator|Registrar|Treasurer|Attorney|Assessor|Auditor)',
            m.group(0), re.IGNORECASE)
        title = title_m.group(0) if title_m else ""
        if validate_person_name(name):
            if not any(p["name"] == name for p in personnel):
                personnel.append({
                    "name": name, "title": title,
                    "source": "text_titled", "confidence": 0.65,
                })

    return personnel


def extract_staff_counts(text, url=""):
    """Extract staff/employee counts from text."""
    counts = []
    for pat in STAFF_COUNT_PATTERNS:
        for m in pat.finditer(text):
            try:
                count = int(m.group(1))
                if 2 <= count <= 50000:  # reasonable range
                    # Determine count type
                    match_text = m.group(0).lower()
                    if "fte" in match_text or "full-time" in match_text or "full time" in match_text:
                        count_type = "FTE"
                    elif "sworn" in match_text:
                        count_type = "sworn"
                    elif "authorized" in match_text or "budgeted" in match_text:
                        count_type = "authorized"
                    else:
                        count_type = "total"

                    counts.append({
                        "count": count,
                        "count_type": count_type,
                        "context": m.group(0)[:120],
                        "source_url": url,
                    })
            except (ValueError, IndexError):
                continue
    return counts


def extract_hierarchy_from_headings(html):
    """Extract organizational hierarchy from HTML heading levels and lists."""
    hierarchy = []

    # Look for department-related sections indicated by headings
    heading_pattern = re.compile(
        r'<h([2-5])[^>]*>(.*?)</h\1>(.*?)(?=<h[2-5]|$)',
        re.IGNORECASE | re.DOTALL)

    for m in heading_pattern.finditer(html):
        level = int(m.group(1))
        heading_text = re.sub(r'<[^>]+>', '', m.group(2)).strip()
        section_html = m.group(3)

        # Check if this heading looks like an org unit
        if re.search(r'(?:division|bureau|section|unit|branch|office|department)',
                      heading_text, re.IGNORECASE):
            # Look for sub-items in the section
            sub_items = []
            for li in re.finditer(r'<li[^>]*>\s*(?:<a[^>]*>)?\s*([^<]{3,80})',
                                   section_html, re.IGNORECASE):
                item_text = li.group(1).strip()
                if len(item_text) > 3:
                    sub_items.append(item_text)

            hierarchy.append({
                "level": level,
                "name": heading_text[:100],
                "sub_items": sub_items[:20],
            })

    return hierarchy


def extract_personnel_from_page(html, url=""):
    """Main extraction: combine all methods for a single page."""
    text = extract_visible_text(html)
    all_personnel = []

    # HTML structure-based extraction (highest confidence)
    struct_personnel = extract_personnel_from_html_structure(html)
    all_personnel.extend(struct_personnel)

    # Text-based extraction
    text_personnel = extract_personnel_from_text(text)
    all_personnel.extend(text_personnel)

    # Staff counts
    staff_counts = extract_staff_counts(text, url)

    # Hierarchy from headings
    hierarchy = extract_hierarchy_from_headings(html)

    # Deduplicate by name (keep highest confidence)
    seen = {}
    for p in all_personnel:
        name_key = p["name"].lower()
        if name_key not in seen or p["confidence"] > seen[name_key]["confidence"]:
            seen[name_key] = p
    deduped = list(seen.values())

    # Tag with source URL
    for p in deduped:
        p["source_url"] = url

    return {
        "personnel": deduped,
        "staff_counts": staff_counts,
        "hierarchy": hierarchy,
    }


# ---------------------------------------------------------------------------
# CivicPlus Directory Parser (enhanced from reference)
# ---------------------------------------------------------------------------

def parse_civicplus_directory_enhanced(html, base_url):
    """Parse CivicPlus Directory.aspx for department records with enhanced personnel extraction."""
    departments = []
    seen_names = set()

    # Parse desktop layout rows
    row_start = re.compile(
        r'<div\s+class="directory-table-row\s+row\s+d-sm-flex\s+d-none\s+text-break\s+'
        r'landing-sub-category">',
        re.IGNORECASE)

    positions = [m.start() for m in row_start.finditer(html)]

    for i, pos in enumerate(positions):
        end = positions[i + 1] if i + 1 < len(positions) else pos + 5000
        chunk = html[pos:end]

        name_match = re.search(
            r'<a\s+href="([^"]+)"\s+class="[^"]*directory-table-cell[^"]*"'
            r'[^>]*style="margin-left:\s*(\d+)px[^"]*"[^>]*>\s*([^<]+)',
            chunk, re.DOTALL | re.IGNORECASE)

        if not name_match:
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

        # Extract email and phone
        email_match = re.search(r'href="mailto:([^"?]+)"', chunk, re.IGNORECASE)
        email = email_match.group(1).strip() if email_match else None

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
    """Parse <select> dropdown for category hierarchy."""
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


def parse_civicplus_detail_page_enhanced(html, base_url):
    """Parse CivicPlus detail page with enhanced personnel + contact extraction."""
    info = {"personnel": [], "contact": {}}

    text = extract_visible_text(html)

    # Address
    addr_match = ADDRESS_VA.search(html)
    if addr_match:
        info["contact"]["address"] = addr_match.group(1).strip()

    # Fax
    fax_match = FAX_PATTERN.search(html)
    if fax_match:
        info["contact"]["fax"] = "%s-%s-%s" % (fax_match.group(1), fax_match.group(2), fax_match.group(3))

    # Hours
    hours_pat = re.compile(
        r'((?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\w*'
        r'\s*[-\u2013through]+\s*'
        r'(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\w*'
        r'\s*[,:]\s*'
        r'\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|AM|am)'
        r'\s*[-\u2013to]+\s*'
        r'\d{1,2}(?::\d{2})?\s*(?:p\.?m\.?|PM|pm))', re.IGNORECASE)
    hours_match = hours_pat.search(text)
    if hours_match:
        info["hours"] = hours_match.group(1).strip()
    else:
        hours_simple = re.compile(
            r'(\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|AM|am)\s*[-\u2013to]+\s*'
            r'\d{1,2}(?::\d{2})?\s*(?:p\.?m\.?|PM|pm)\s*'
            r'(?:Mon\w*\s*[-\u2013]\s*Fri\w*)?)', re.IGNORECASE)
        hours_match = hours_simple.search(text)
        if hours_match:
            info["hours"] = hours_match.group(1).strip()

    # Personnel extraction (enhanced)
    page_data = extract_personnel_from_page(html, base_url)
    info["personnel"] = page_data["personnel"]
    info["staff_counts"] = page_data["staff_counts"]

    # Phones
    phones = set()
    for pm in PHONE_TEL_LINK.finditer(html):
        raw = pm.group(1)
        digits = re.sub(r'\D', '', raw)
        if len(digits) == 10:
            phones.add("%s-%s-%s" % (digits[:3], digits[3:6], digits[6:]))
    for pm in PHONE_LABELED.finditer(text):
        phones.add("%s-%s-%s" % (pm.group(1), pm.group(2), pm.group(3)))
    if phones:
        info["contact"]["phone"] = list(phones)

    # Emails
    emails = set()
    for em in EMAIL_MAILTO.finditer(html):
        email = em.group(1).strip()
        if '@' in email and not email.startswith('?'):
            emails.add(email.lower())
    if emails:
        info["contact"]["email"] = list(emails)

    return info


# ---------------------------------------------------------------------------
# Phase 1: Mine HTML
# ---------------------------------------------------------------------------

def mine_civicplus_enhanced(name, slug, website_url, cache_dir, html_files,
                            url_to_file, pages_discovered):
    """Mine CivicPlus locality with enhanced personnel extraction."""
    all_personnel = []
    all_staff_counts = []
    dept_personnel_map = {}  # url -> personnel list

    parsed = urllib.parse.urlparse(website_url)
    base = "%s://%s" % (parsed.scheme, parsed.netloc)

    # Find Directory.aspx
    directory_url_candidates = [
        website_url.rstrip("/") + "/Directory.aspx",
        website_url.rstrip("/") + "/directory.aspx",
        base + "/Directory.aspx",
        base + "/directory.aspx",
    ]

    directory_html = None
    for dir_url in directory_url_candidates:
        h = md5_url(dir_url)
        fpath = os.path.join(cache_dir, "%s.html" % h)
        if os.path.exists(fpath):
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                directory_html = f.read()
            break

    if not directory_html:
        for fname in html_files:
            fpath = os.path.join(cache_dir, fname)
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                content = f.read(10000)
            if "directory-table-row" in content:
                with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                    directory_html = f.read()
                break

    dept_list = []
    if directory_html:
        dir_depts = parse_civicplus_directory_enhanced(directory_html, base)
        select_depts = parse_civicplus_select_options(directory_html)
        vlog("  CivicPlus: %d directory depts, %d dropdown categories" %
             (len(dir_depts), len(select_depts)))

        seen_names = set()
        for dd in dir_depts:
            if dd["name"].lower() not in seen_names:
                seen_names.add(dd["name"].lower())
                dept_list.append(dd)

        for sd in select_depts:
            if sd["name"].lower() not in seen_names:
                seen_names.add(sd["name"].lower())
                dept_list.append({
                    "name": sd["name"],
                    "url": "%s/m/directory/department?did=%s" % (base, sd["did"]),
                    "indent_level": sd.get("indent_level", 0),
                })

    # Scan ALL cached pages for personnel
    pages_scanned = 0
    for fname in html_files:
        fpath = os.path.join(cache_dir, fname)
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                html = f.read()
        except Exception:
            continue

        # Find the URL for this file
        page_url = ""
        for url, fp in url_to_file.items():
            if fp == fpath or os.path.basename(fp) == fname:
                page_url = url
                break

        page_data = extract_personnel_from_page(html, page_url)

        if page_data["personnel"]:
            all_personnel.extend(page_data["personnel"])
            if page_url:
                dept_personnel_map[page_url] = page_data["personnel"]

        if page_data["staff_counts"]:
            all_staff_counts.extend(page_data["staff_counts"])

        pages_scanned += 1

    vlog("  Scanned %d pages: %d personnel, %d staff counts" %
         (pages_scanned, len(all_personnel), len(all_staff_counts)))

    return {
        "departments": dept_list,
        "personnel": all_personnel,
        "staff_counts": all_staff_counts,
        "dept_personnel_map": dept_personnel_map,
    }


def mine_drupal_enhanced(name, slug, website_url, cache_dir, html_files,
                         url_to_file, pages_discovered):
    """Mine Drupal locality with enhanced extraction."""
    all_personnel = []
    all_staff_counts = []
    dept_personnel_map = {}

    # Scan all cached pages
    for fname in html_files:
        fpath = os.path.join(cache_dir, fname)
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                html = f.read()
        except Exception:
            continue

        page_url = ""
        for url, fp in url_to_file.items():
            if fp == fpath or os.path.basename(fp) == fname:
                page_url = url
                break

        page_data = extract_personnel_from_page(html, page_url)

        if page_data["personnel"]:
            all_personnel.extend(page_data["personnel"])
            if page_url:
                dept_personnel_map[page_url] = page_data["personnel"]

        if page_data["staff_counts"]:
            all_staff_counts.extend(page_data["staff_counts"])

    vlog("  Drupal scan: %d personnel, %d staff counts from %d pages" %
         (len(all_personnel), len(all_staff_counts), len(html_files)))

    return {
        "departments": [],  # Will come from existing dept data
        "personnel": all_personnel,
        "staff_counts": all_staff_counts,
        "dept_personnel_map": dept_personnel_map,
    }


def mine_generic_enhanced(name, slug, website_url, cache_dir, html_files,
                          url_to_file, pages_discovered, cms):
    """Mine generic CMS locality with enhanced extraction."""
    all_personnel = []
    all_staff_counts = []
    dept_personnel_map = {}

    for fname in html_files:
        fpath = os.path.join(cache_dir, fname)
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                html = f.read()
        except Exception:
            continue

        page_url = ""
        for url, fp in url_to_file.items():
            if fp == fpath or os.path.basename(fp) == fname:
                page_url = url
                break

        page_data = extract_personnel_from_page(html, page_url)

        if page_data["personnel"]:
            all_personnel.extend(page_data["personnel"])
            if page_url:
                dept_personnel_map[page_url] = page_data["personnel"]

        if page_data["staff_counts"]:
            all_staff_counts.extend(page_data["staff_counts"])

    vlog("  Generic (%s) scan: %d personnel, %d staff counts from %d pages" %
         (cms, len(all_personnel), len(all_staff_counts), len(html_files)))

    return {
        "departments": [],
        "personnel": all_personnel,
        "staff_counts": all_staff_counts,
        "dept_personnel_map": dept_personnel_map,
    }


def phase_mine_html(sites_data, state, single_locality=None, pilot_only=False):
    """Phase 1: Mine cached HTML pages for personnel and org data."""
    log("=" * 60)
    log("PHASE 1: Mine Cached HTML Pages")
    log("=" * 60)

    localities = sites_data.get("localities", [])
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]
        if not localities:
            log("ERROR: locality '%s' not found" % single_locality)
            return
    if pilot_only:
        pilot_set = {p.lower() for p in PILOT_MUNICIPALITIES}
        localities = [l for l in localities if l["name"].lower() in pilot_set]
        log("Pilot mode: %d municipalities" % len(localities))

    # Load crawl state for URL->file mappings
    crawl_state_file = os.path.join(CACHE_DIR, "_crawl_state.json")
    crawl_state = {}
    if os.path.exists(crawl_state_file):
        with open(crawl_state_file, "r") as f:
            crawl_state = json.load(f)

    total_personnel = 0
    total_staff_counts = 0

    for loc in localities:
        name = loc["name"]
        slug = make_slug(name)
        loc_state = get_loc_state(state, slug)
        website_url = loc.get("website_url", "")

        if "mine-html" in loc_state.get("phases_done", []):
            vlog("[skip] %s — already mined HTML" % name)
            continue

        cache_dir = os.path.join(CACHE_DIR, slug, "pages")
        if not os.path.isdir(cache_dir):
            vlog("[skip] %s — no cached pages" % name)
            loc_state["phases_done"].append("mine-html")
            save_state(state)
            continue

        html_files = [f for f in os.listdir(cache_dir) if f.endswith(".html")]
        if not html_files:
            vlog("[skip] %s — empty cache" % name)
            loc_state["phases_done"].append("mine-html")
            save_state(state)
            continue

        # Detect CMS
        first_html_path = os.path.join(cache_dir, html_files[0])
        with open(first_html_path, "r", encoding="utf-8", errors="replace") as f:
            first_html = f.read()
        cms = detect_cms(first_html)
        loc_state["cms_platform"] = cms

        # Build URL->file map
        cs_locality = crawl_state.get("localities", {}).get(slug, {})
        pages_discovered = cs_locality.get("pages_discovered", [])
        url_to_file = {}
        for url in pages_discovered:
            h = md5_url(url)
            fpath = os.path.join(cache_dir, "%s.html" % h)
            if os.path.exists(fpath):
                url_to_file[url] = fpath

        log("  [%s] %s — %d cached pages" % (cms, name, len(html_files)))

        # Mine based on CMS type
        if cms == "civicplus":
            result = mine_civicplus_enhanced(
                name, slug, website_url, cache_dir, html_files,
                url_to_file, pages_discovered)
        elif cms == "drupal":
            result = mine_drupal_enhanced(
                name, slug, website_url, cache_dir, html_files,
                url_to_file, pages_discovered)
        else:
            result = mine_generic_enhanced(
                name, slug, website_url, cache_dir, html_files,
                url_to_file, pages_discovered, cms)

        # Store results in state
        loc_state["personnel"] = result["personnel"]
        loc_state["staff_counts"] = result["staff_counts"]
        if result.get("departments"):
            loc_state["directory_departments"] = result["departments"]
        loc_state["dept_personnel_map"] = result.get("dept_personnel_map", {})
        loc_state["phases_done"].append("mine-html")
        save_state(state)

        n_personnel = len(result["personnel"])
        n_staff = len(result["staff_counts"])
        total_personnel += n_personnel
        total_staff_counts += n_staff

        log("    %d personnel extracted, %d staff counts" % (n_personnel, n_staff))
        if result["personnel"]:
            # Show top 3 by confidence
            top = sorted(result["personnel"], key=lambda p: -p.get("confidence", 0))[:3]
            for p in top:
                vlog("    -> %s, %s (conf=%.2f)" % (p["name"], p["title"], p["confidence"]))

    log("\nPhase 1 complete: %d personnel, %d staff counts extracted" %
        (total_personnel, total_staff_counts))


# ---------------------------------------------------------------------------
# Phase 2: Mine PDFs
# ---------------------------------------------------------------------------

def extract_pdf_text_pdfplumber(pdf_path, pages=None, timeout=60):
    """Extract text from PDF using pdfplumber. Returns list of (page_num, text)."""
    try:
        import pdfplumber
    except ImportError:
        vlog("pdfplumber not installed, trying pdftotext fallback")
        return extract_pdf_text_pdftotext(pdf_path, pages, timeout)

    results = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            page_indices = pages if pages else range(len(pdf.pages))
            for i in page_indices:
                if i >= len(pdf.pages):
                    break
                try:
                    page = pdf.pages[i]
                    text = page.extract_text() or ""
                    results.append((i + 1, text))  # 1-indexed page numbers
                except Exception as e:
                    vlog("    page %d extraction error: %s" % (i + 1, e))
                    continue
    except Exception as e:
        vlog("    pdfplumber error: %s -> %s" % (os.path.basename(pdf_path), e))

    return results


def extract_pdf_tables_pdfplumber(pdf_path, pages=None, timeout=60):
    """Extract tables from PDF using pdfplumber."""
    try:
        import pdfplumber
    except ImportError:
        return []

    tables = []
    try:
        with pdfplumber.open(pdf_path) as pdf:
            page_indices = pages if pages else range(len(pdf.pages))
            for i in page_indices:
                if i >= len(pdf.pages):
                    break
                try:
                    page = pdf.pages[i]
                    page_tables = page.extract_tables() or []
                    for table in page_tables:
                        if table and len(table) > 1:  # At least header + 1 row
                            tables.append({
                                "page": i + 1,
                                "rows": table,
                            })
                except Exception as e:
                    vlog("    table extraction page %d error: %s" % (i + 1, e))
                    continue
    except Exception as e:
        vlog("    pdfplumber table error: %s" % e)

    return tables


def extract_pdf_text_pdftotext(pdf_path, pages=None, timeout=30):
    """Fallback: extract text using pdftotext command-line tool."""
    try:
        args = ["pdftotext", "-layout"]
        if pages:
            # pdftotext uses -f (first) and -l (last) page
            args.extend(["-f", str(min(pages) + 1), "-l", str(max(pages) + 1)])
        args.extend([pdf_path, "-"])

        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        if result.returncode == 0:
            # Return as single page since pdftotext doesn't separate pages well
            return [(0, result.stdout)]
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        vlog("    pdftotext error: %s" % e)
    return []


def parse_acfr_officials(text):
    """Parse ACFR 'Directory of Principal Officials' page."""
    officials = []

    # Common ACFR formats:
    # "John Smith ........... City Manager"
    # "William Page Johnson II ... Commissioner of Revenue2"
    # "John O'Neal ... Fire Chief"

    # Dotted leader pattern: name (2-5 words including apostrophes, suffixes)
    # followed by dots, then title (possibly with trailing footnote digits)
    name_re = r"([A-Z][a-z']+(?:\s+[A-Z][a-z'.]+)*(?:\s+(?:Jr|Sr|II|III|IV)\.?)?)"
    dots_re = r"\s*[.·\u2026]{3,}\s*"
    title_re = r"([A-Za-z][A-Za-z\s,/()-]+?)\d*"

    for m in re.finditer(
        name_re + dots_re + title_re + r'(?:\n|$)',
        text
    ):
        name = m.group(1).strip()
        title = m.group(2).strip()

        # Skip "Vacant"
        if name.lower() == "vacant":
            continue

        if validate_person_name(name) and len(title) > 2 and len(title) < 80:
            officials.append({
                "name": name, "title": title,
                "source": "acfr_officials", "confidence": 0.95,
            })

    # Reverse dotted leader: title first, then name
    for m in re.finditer(
        r'([A-Za-z][A-Za-z\s,/()-]+?)' + dots_re + name_re + r'(?:\n|$)',
        text
    ):
        title = m.group(1).strip()
        name = m.group(2).strip()
        if name.lower() == "vacant":
            continue
        if validate_person_name(name) and len(title) > 2 and len(title) < 80:
            if not any(o["name"] == name for o in officials):
                officials.append({
                    "name": name, "title": title,
                    "source": "acfr_officials", "confidence": 0.95,
                })

    # Comma-separated: "Name, Title"
    for m in re.finditer(
        r'([A-Z][a-z]+(?:\s+[A-Z]\.?)?\s+[A-Z][a-z]+(?:\s+(?:Jr|Sr|II|III|IV)\.?)?)'
        r'\s*,\s+'
        r'((?:City|County|Town|Deputy|Assistant|Chief|Director|Commissioner|'
        r'Clerk|Sheriff|Treasurer|Superintendent|Manager|Attorney|'
        r'Registrar|Assessor|Comptroller|Auditor|Colonel|Major|'
        r'Captain|Lieutenant|Coordinator)[A-Za-z\s,/-]*?)(?:\n|$)',
        text
    ):
        name = m.group(1).strip()
        title = m.group(2).strip()
        if validate_person_name(name) and len(title) > 2 and len(title) < 80:
            if not any(o["name"] == name for o in officials):
                officials.append({
                    "name": name, "title": title,
                    "source": "acfr_officials", "confidence": 0.90,
                })

    return officials


def parse_acfr_fte_table(tables, text=""):
    """Parse FTE-by-department table from ACFR."""
    fte_data = []

    for table_info in tables:
        rows = table_info["rows"]
        if not rows or len(rows) < 2:
            continue

        # Look for header with FTE-related terms
        header = rows[0] if rows[0] else []
        header_text = " ".join(str(c or "").lower() for c in header)

        is_fte_table = any(term in header_text for term in [
            "fte", "full-time", "full time", "positions",
            "authorized", "employees", "personnel", "staffing",
        ])

        if not is_fte_table:
            continue

        # Find the department name column and FTE column(s)
        dept_col = -1
        fte_cols = []
        year_labels = []

        for ci, cell in enumerate(header):
            cell_str = str(cell or "").strip().lower()
            if any(w in cell_str for w in ["department", "function", "activity", "program"]):
                dept_col = ci
            elif any(w in cell_str for w in ["fte", "positions", "authorized", "total"]):
                fte_cols.append(ci)
                # Try to extract year
                year_m = re.search(r'20\d{2}', str(cell or ""))
                year_labels.append(year_m.group(0) if year_m else None)
            elif re.search(r'20\d{2}', cell_str):
                fte_cols.append(ci)
                year_m = re.search(r'20\d{2}', cell_str)
                year_labels.append(year_m.group(0) if year_m else None)

        if dept_col < 0:
            dept_col = 0  # Assume first column

        if not fte_cols:
            # Try last numeric column
            for ci in range(len(header) - 1, 0, -1):
                cell_str = str(header[ci] or "").strip()
                if re.match(r'[\d,]+$', cell_str):
                    fte_cols.append(ci)
                    break

        if not fte_cols:
            continue

        # Parse data rows
        for row in rows[1:]:
            if not row or len(row) <= max(fte_cols + [dept_col]):
                continue

            dept_name = str(row[dept_col] or "").strip()
            if not dept_name or len(dept_name) < 3:
                continue

            # Skip total/subtotal rows
            if re.match(r'^\s*(?:total|subtotal|grand\s+total)\b', dept_name, re.IGNORECASE):
                continue

            # Get FTE count (prefer most recent year)
            for fi, fcol in enumerate(reversed(fte_cols)):
                try:
                    val_str = str(row[fcol] or "").strip().replace(",", "").replace(" ", "")
                    if not val_str:
                        continue
                    # Handle decimal FTEs
                    count = float(val_str)
                    if 0 < count < 50000:
                        year_idx = len(fte_cols) - 1 - fi
                        year = year_labels[year_idx] if year_idx < len(year_labels) else None
                        fte_data.append({
                            "department": dept_name,
                            "count": count,
                            "count_type": "FTE",
                            "fiscal_year": year,
                            "source": "acfr_fte_table",
                            "page": table_info["page"],
                        })
                        break
                except (ValueError, IndexError):
                    continue

    # Also try text-based FTE extraction if tables didn't yield results
    if not fte_data and text:
        # Detect FTE-like pages
        is_fte_page = bool(re.search(
            r'full[- ]time\s+equivalent|fte\s|employees?\s+by\s+function|'
            r'staffing\s+levels|positions?\s+by\s+(?:function|department)',
            text, re.IGNORECASE))

        if is_fte_page:
            # Try to find the fiscal year from header
            year_match = re.search(r'20(\d{2})', text[:500])
            # Find lines: department name followed by numbers
            for line in text.split('\n'):
                line = line.strip()
                if not line or len(line) < 5:
                    continue

                # Skip headers, totals
                if re.match(r'^\s*(?:function|program|department|total|subtotal|'
                            r'grand\s+total|city\s+of|county\s+of|last\s+ten|'
                            r'unaudited|\(unaudited\))',
                            line, re.IGNORECASE):
                    continue

                # Pattern: "Name text  number number number..."
                m = re.match(
                    r'^([A-Za-z][\w\s&,/()-]*?)\s+([\d,.]+(?:\s+[\d,.]+)*)\s*$',
                    line)
                if not m:
                    continue

                dept_name = m.group(1).strip().rstrip('*')
                numbers_str = m.group(2).strip()
                numbers = numbers_str.split()

                # Filter: must have department name and at least one valid number
                if not dept_name or len(dept_name) < 2:
                    continue
                if re.match(r'^\d', dept_name):
                    continue

                # Take the last number (most recent year)
                valid_numbers = []
                for n in numbers:
                    n_clean = n.replace(",", "")
                    if n_clean == "-":
                        continue
                    try:
                        valid_numbers.append(float(n_clean))
                    except ValueError:
                        continue

                if valid_numbers:
                    count = valid_numbers[-1]
                    if 0 < count < 50000:
                        fte_data.append({
                            "department": dept_name,
                            "count": count,
                            "count_type": "FTE",
                            "fiscal_year": None,
                            "source": "acfr_text",
                        })

        # Also try the original multi-space pattern for other formats
        if not fte_data:
            for m in re.finditer(
                r'^([A-Z][\w\s&,/()-]+?)\s{2,}([\d,.]+(?:\s+[\d,.]+)*)\s*$',
                text, re.MULTILINE
            ):
                dept_name = m.group(1).strip()
                numbers = m.group(2).strip().split()
                if dept_name and numbers:
                    try:
                        count = float(numbers[-1].replace(",", ""))
                        if 0 < count < 50000 and len(dept_name) > 3:
                            fte_data.append({
                                "department": dept_name,
                                "count": count,
                                "count_type": "FTE",
                                "fiscal_year": None,
                                "source": "acfr_text",
                            })
                    except ValueError:
                        continue

    return fte_data


def parse_budget_pdf(tables, text=""):
    """Parse budget data from PDF tables and text."""
    budget_data = []

    for table_info in tables:
        rows = table_info["rows"]
        if not rows or len(rows) < 2:
            continue

        header = rows[0] if rows[0] else []
        header_text = " ".join(str(c or "").lower() for c in header)

        is_budget_table = any(term in header_text for term in [
            "expenditure", "appropriation", "budget", "allocation",
            "amount", "adopted", "proposed", "approved", "actual",
        ])

        if not is_budget_table:
            continue

        # Find columns
        dept_col = -1
        amount_cols = []
        year_labels = []

        for ci, cell in enumerate(header):
            cell_str = str(cell or "").strip().lower()
            if any(w in cell_str for w in ["department", "function", "activity", "program", "fund"]):
                dept_col = ci
            elif any(w in cell_str for w in [
                "adopted", "approved", "budget", "actual", "expenditure",
                "appropriation", "amount", "total",
            ]) or re.search(r'\$|20\d{2}', cell_str):
                amount_cols.append(ci)
                year_m = re.search(r'20\d{2}', str(cell or ""))
                year_labels.append(year_m.group(0) if year_m else None)

        if dept_col < 0:
            dept_col = 0

        if not amount_cols:
            continue

        for row in rows[1:]:
            if not row or len(row) <= max(amount_cols + [dept_col]):
                continue

            dept_name = str(row[dept_col] or "").strip()
            if not dept_name or len(dept_name) < 3:
                continue
            if re.match(r'^\s*(?:total|subtotal|grand\s+total)\b', dept_name, re.IGNORECASE):
                continue

            # Get amount (prefer most recent/adopted)
            for ai, acol in enumerate(reversed(amount_cols)):
                try:
                    val_str = str(row[acol] or "").strip()
                    val_str = val_str.replace(",", "").replace("$", "").replace(" ", "").replace("(", "-").replace(")", "")
                    if not val_str:
                        continue
                    amount = float(val_str)
                    if amount > 10000:  # Skip trivially small
                        year_idx = len(amount_cols) - 1 - ai
                        year = year_labels[year_idx] if year_idx < len(year_labels) else None
                        budget_data.append({
                            "department": dept_name,
                            "amount": amount,
                            "fiscal_year": year,
                            "source": "budget_pdf",
                            "page": table_info["page"],
                        })
                        break
                except (ValueError, IndexError):
                    continue

    # Text-based budget extraction fallback
    if text:
        for m in BUDGET_DEPT_PATTERN.finditer(text):
            dept_text = m.group(1).strip()
            amount_str = m.group(2).replace(",", "")
            try:
                amount = float(amount_str)
                if amount > 10000 and len(dept_text) > 3:
                    if not any(b["department"] == dept_text for b in budget_data):
                        fy_match = re.search(r'FY\s*(\d{4})', text[:3000], re.IGNORECASE)
                        budget_data.append({
                            "department": dept_text,
                            "amount": amount,
                            "fiscal_year": fy_match.group(1) if fy_match else None,
                            "source": "budget_text",
                        })
            except ValueError:
                continue

    return budget_data


def phase_mine_pdfs(sites_data, state, single_locality=None, pilot_only=False):
    """Phase 2: Mine cached PDFs for org chart data."""
    log("=" * 60)
    log("PHASE 2: Mine Cached PDFs")
    log("=" * 60)

    # Check for pdfplumber
    has_pdfplumber = False
    try:
        import pdfplumber
        has_pdfplumber = True
        vlog("pdfplumber available")
    except ImportError:
        vlog("pdfplumber not available")

    has_pdftotext = False
    try:
        subprocess.run(["pdftotext", "-v"], capture_output=True, timeout=5)
        has_pdftotext = True
        vlog("pdftotext available")
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass

    if not has_pdfplumber and not has_pdftotext:
        log("WARNING: Neither pdfplumber nor pdftotext available. Skipping PDF phase.")
        return

    localities = sites_data.get("localities", [])
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]
        if not localities:
            log("ERROR: locality '%s' not found" % single_locality)
            return
    if pilot_only:
        pilot_set = {p.lower() for p in PILOT_MUNICIPALITIES}
        localities = [l for l in localities if l["name"].lower() in pilot_set]

    total_officials = 0
    total_fte = 0
    total_budgets = 0

    for loc in localities:
        name = loc["name"]
        slug = make_slug(name)
        loc_state = get_loc_state(state, slug)

        if "mine-pdf" in loc_state.get("phases_done", []):
            vlog("[skip] %s — already mined PDFs" % name)
            continue

        pdf_dir = os.path.join(CACHE_DIR, slug, "pdfs")
        if not os.path.isdir(pdf_dir):
            vlog("[skip] %s — no cached PDFs" % name)
            loc_state["phases_done"].append("mine-pdf")
            save_state(state)
            continue

        pdf_files = [f for f in os.listdir(pdf_dir) if f.lower().endswith(".pdf")]
        if not pdf_files:
            vlog("[skip] %s — no PDF files" % name)
            loc_state["phases_done"].append("mine-pdf")
            save_state(state)
            continue

        log("  %s — %d PDF files" % (name, len(pdf_files)))

        pdf_personnel = []
        pdf_fte_data = []
        pdf_budget_data = []

        # Classify PDFs by type
        acfr_pdfs = [f for f in pdf_files if re.search(
            r'acfr|comprehensive.?financial|annual.?(?:comprehensive|financial)',
            f, re.IGNORECASE)]
        budget_pdfs = [f for f in pdf_files if re.search(
            r'budget|fiscal|fy.?20\d{2}|operating|capital.?improvement|appropriation',
            f, re.IGNORECASE)]
        org_pdfs = [f for f in pdf_files if re.search(
            r'org.?chart|organization|directory|staff|personnel|employee',
            f, re.IGNORECASE)]

        # Process ACFRs (richest source)
        for pdf_file in acfr_pdfs[:5]:
            pdf_path = os.path.join(pdf_dir, pdf_file)
            try:
                fsize = os.path.getsize(pdf_path)
                if fsize > 100_000_000:
                    vlog("    skipping oversized PDF: %s (%.1f MB)" %
                         (pdf_file, fsize / 1_000_000))
                    continue
            except OSError:
                continue

            vlog("    ACFR: %s (%.1f MB)" % (pdf_file, fsize / 1_000_000))

            # Extract officials (typically pages 1-30)
            official_pages = list(range(0, min(30, 300)))
            page_texts = extract_pdf_text_pdfplumber(pdf_path, official_pages)

            for page_num, text in page_texts:
                # Look for "Directory of Principal Officials", "PRINCIPAL OFFICIALS", etc.
                if re.search(r'(?:directory|list)\s+of\s+(?:principal\s+)?(?:officials?|officers?)|'
                             r'principal\s+officials?|'
                             r'city\s+(?:council|officials)|county\s+(?:board|officials)|'
                             r'(?:elected|appointed)\s+(?:and\s+appointed\s+)?officials?',
                             text, re.IGNORECASE):
                    officials = parse_acfr_officials(text)
                    if officials:
                        vlog("      page %d: %d officials" % (page_num, len(officials)))
                        pdf_personnel.extend(officials)

                # Also look for staff sections with dotted leaders
                if re.search(r'(?:staff|management|leadership|administration)',
                             text, re.IGNORECASE) and '...' in text:
                    officials = parse_acfr_officials(text)
                    for o in officials:
                        if not any(p["name"] == o["name"] for p in pdf_personnel):
                            pdf_personnel.append(o)

            # Extract FTE table: scan pages for one containing "Full-Time Equivalent"
            # First, find the right page(s) by scanning text
            fte_pages_found = []
            scan_pages = list(range(max(0, 100), min(250, 500)))
            scan_texts = extract_pdf_text_pdfplumber(pdf_path, scan_pages)
            for page_num, ptext in scan_texts:
                if re.search(r'full[- ]time\s+equivalent|fte\s+.*employees?\s+by\s+function',
                             ptext, re.IGNORECASE):
                    fte_pages_found.append(page_num - 1)  # Convert to 0-indexed
                    vlog("      Found FTE page at page %d" % page_num)

            if not fte_pages_found:
                # Fallback: try broader range
                fte_pages_found = list(range(max(0, 150), min(200, 300)))

            fte_tables = extract_pdf_tables_pdfplumber(pdf_path, fte_pages_found)
            fte_text_pages = extract_pdf_text_pdfplumber(pdf_path, fte_pages_found)
            combined_fte_text = "\n".join(t for _, t in fte_text_pages)

            fte_data = parse_acfr_fte_table(fte_tables, combined_fte_text)
            if fte_data:
                vlog("      FTE data: %d departments" % len(fte_data))
                pdf_fte_data.extend(fte_data)

            # Extract budget/expenditure data (typically pages 50-150)
            budget_pages = list(range(30, min(160, 300)))
            budget_tables = extract_pdf_tables_pdfplumber(pdf_path, budget_pages)
            budget_text_pages = extract_pdf_text_pdfplumber(pdf_path, budget_pages)
            combined_budget_text = "\n".join(t for _, t in budget_text_pages)

            budget_data = parse_budget_pdf(budget_tables, combined_budget_text)
            if budget_data:
                vlog("      Budget data: %d departments" % len(budget_data))
                pdf_budget_data.extend(budget_data)

        # Process budget PDFs
        for pdf_file in budget_pdfs[:10]:
            if pdf_file in acfr_pdfs:
                continue  # Already processed

            pdf_path = os.path.join(pdf_dir, pdf_file)
            try:
                fsize = os.path.getsize(pdf_path)
                if fsize > 100_000_000:
                    continue
            except OSError:
                continue

            vlog("    Budget PDF: %s" % pdf_file)
            tables = extract_pdf_tables_pdfplumber(pdf_path, list(range(0, 50)))
            text_pages = extract_pdf_text_pdfplumber(pdf_path, list(range(0, 50)))
            combined_text = "\n".join(t for _, t in text_pages)

            budget_data = parse_budget_pdf(tables, combined_text)
            if budget_data:
                vlog("      %d budget items" % len(budget_data))
                # Only add if not already found
                existing_depts = {b["department"].lower() for b in pdf_budget_data}
                for bd in budget_data:
                    if bd["department"].lower() not in existing_depts:
                        pdf_budget_data.append(bd)

        # Process org chart / directory PDFs
        for pdf_file in org_pdfs[:5]:
            if pdf_file in acfr_pdfs or pdf_file in budget_pdfs:
                continue

            pdf_path = os.path.join(pdf_dir, pdf_file)
            try:
                fsize = os.path.getsize(pdf_path)
                if fsize > 100_000_000:
                    continue
            except OSError:
                continue

            vlog("    Org chart PDF: %s" % pdf_file)
            text_pages = extract_pdf_text_pdfplumber(pdf_path, list(range(0, 20)))

            for page_num, text in text_pages:
                # Try to extract personnel from text
                for m in PERSONNEL_NAME_TITLE.finditer(text):
                    name = m.group(1).strip()
                    title = m.group(2).strip()
                    if validate_person_name(name):
                        if not any(p["name"] == name for p in pdf_personnel):
                            pdf_personnel.append({
                                "name": name, "title": title,
                                "source": "orgchart_pdf", "confidence": 0.80,
                            })

                # Also try dotted leader pattern
                for m in PERSONNEL_DOTTED.finditer(text):
                    name = m.group(1).strip()
                    title = m.group(2).strip()
                    if validate_person_name(name):
                        if not any(p["name"] == name for p in pdf_personnel):
                            pdf_personnel.append({
                                "name": name, "title": title,
                                "source": "orgchart_pdf", "confidence": 0.80,
                            })

                # Extract staff counts from org chart text
                counts = extract_staff_counts(text)
                loc_state.setdefault("staff_counts", []).extend(counts)

                # Flag visual-only org charts for manual review
                if re.search(r'org\w*\s*chart', text, re.IGNORECASE) and len(text.strip()) < 200:
                    vlog("      page %d: possible visual-only org chart (flag for review)" % page_num)

        # Store results
        existing_personnel = loc_state.get("personnel", [])
        for pp in pdf_personnel:
            if not any(ep["name"] == pp["name"] for ep in existing_personnel):
                existing_personnel.append(pp)
        loc_state["personnel"] = existing_personnel

        existing_fte = loc_state.get("fte_data", [])
        existing_fte.extend(pdf_fte_data)
        loc_state["fte_data"] = existing_fte

        existing_budgets = loc_state.get("budget_items", [])
        existing_budgets.extend(pdf_budget_data)
        loc_state["budget_items"] = existing_budgets

        loc_state["phases_done"].append("mine-pdf")
        save_state(state)

        total_officials += len(pdf_personnel)
        total_fte += len(pdf_fte_data)
        total_budgets += len(pdf_budget_data)

        log("    PDF results: %d officials, %d FTE entries, %d budget items" %
            (len(pdf_personnel), len(pdf_fte_data), len(pdf_budget_data)))

    log("\nPhase 2 complete: %d officials, %d FTE entries, %d budget items" %
        (total_officials, total_fte, total_budgets))


# ---------------------------------------------------------------------------
# Phase 3: Live Crawl
# ---------------------------------------------------------------------------

HIGH_VALUE_URL_PATTERNS = [
    r'/staff', r'/directory', r'/leadership', r'/org-?chart',
    r'/about[/-]us/leadership', r'/about[/-]us/staff',
    r'/government/departments', r'/departments',
    r'/our-?team', r'/meet-?the-?(?:staff|team)',
    r'/officials', r'/elected-?officials',
    r'/city-?manager', r'/county-?administrator',
    r'/administration', r'/executive-?team',
]

HIGH_VALUE_URL_RE = re.compile(
    '|'.join(HIGH_VALUE_URL_PATTERNS), re.IGNORECASE)


def discover_crawl_urls(website_url, cache_dir, url_to_file, sitemap_urls=None):
    """Discover high-value URLs to crawl for org chart data."""
    targets = []
    seen = set()

    parsed = urllib.parse.urlparse(website_url)
    base = "%s://%s" % (parsed.scheme, parsed.netloc)

    # Generate standard URL patterns to try
    standard_paths = [
        "/staff", "/directory", "/leadership", "/org-chart",
        "/organization-chart", "/about-us/leadership",
        "/about-us/staff", "/government/departments",
        "/departments", "/our-team", "/officials",
        "/elected-officials", "/city-manager",
        "/county-administrator", "/administration",
        "/directory.aspx", "/Directory.aspx",
        "/government/leadership",
    ]

    for path in standard_paths:
        url = base + path
        if url not in url_to_file and url not in seen:
            seen.add(url)
            targets.append({"url": url, "reason": "standard_path"})

    # Check sitemap for high-value URLs
    if sitemap_urls:
        for surl in sitemap_urls:
            if surl in url_to_file or surl in seen:
                continue
            if HIGH_VALUE_URL_RE.search(surl):
                seen.add(surl)
                targets.append({"url": surl, "reason": "sitemap_match"})

    # Scan cached pages for links to uncrawled high-value pages
    for url, fpath in url_to_file.items():
        try:
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                html = f.read(50000)
        except Exception:
            continue

        for m in re.finditer(r'href="([^"]+)"', html, re.IGNORECASE):
            href = m.group(1)
            if href.startswith("#") or href.startswith("javascript:") or href.startswith("mailto:"):
                continue
            full_url = urllib.parse.urljoin(url, href)
            parsed_link = urllib.parse.urlparse(full_url)

            # Same domain only
            if parsed.netloc.lower() not in parsed_link.netloc.lower():
                continue

            if full_url in url_to_file or full_url in seen:
                continue

            if HIGH_VALUE_URL_RE.search(full_url):
                seen.add(full_url)
                targets.append({"url": full_url, "reason": "linked_highvalue"})

    return targets[:100]  # Cap at 100


def discover_civicplus_detail_urls(html, base_url):
    """Discover CivicPlus detail page URLs for directory entries."""
    urls = []
    seen = set()

    # Find all department detail links: /m/directory/department?did=N
    for m in re.finditer(
        r'(?:href="|value=")(/m/directory/department\?did=(\d+))',
        html, re.IGNORECASE
    ):
        url = urllib.parse.urljoin(base_url, m.group(1))
        if url not in seen:
            seen.add(url)
            urls.append(url)

    # Also from select options
    for m in re.finditer(r'<option\s+value="(\d+)"', html, re.IGNORECASE):
        did = m.group(1)
        url = "%s/m/directory/department?did=%s" % (
            base_url.rstrip("/"), did)
        if url not in seen:
            seen.add(url)
            urls.append(url)

    return urls


def phase_live_crawl(sites_data, state, single_locality=None, pilot_only=False):
    """Phase 3: Targeted live crawl for missing org chart data."""
    log("=" * 60)
    log("PHASE 3: Targeted Live Crawl")
    log("=" * 60)

    localities = sites_data.get("localities", [])
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]
        if not localities:
            log("ERROR: locality '%s' not found" % single_locality)
            return
    if pilot_only:
        pilot_set = {p.lower() for p in PILOT_MUNICIPALITIES}
        localities = [l for l in localities if l["name"].lower() in pilot_set]

    # Load crawl state for URL->file mappings
    crawl_state_file = os.path.join(CACHE_DIR, "_crawl_state.json")
    crawl_state = {}
    if os.path.exists(crawl_state_file):
        with open(crawl_state_file, "r") as f:
            crawl_state = json.load(f)

    pw_browser = None
    total_fetched = 0
    total_new_personnel = 0

    try:
        for loc in localities:
            name = loc["name"]
            slug = make_slug(name)
            loc_state = get_loc_state(state, slug)
            website_url = loc.get("website_url", "")
            cms = loc_state.get("cms_platform", "other")

            if "crawl" in loc_state.get("phases_done", []):
                vlog("[skip] %s — already crawled" % name)
                continue

            cache_dir = os.path.join(CACHE_DIR, slug, "pages")
            os.makedirs(cache_dir, exist_ok=True)

            # Build URL->file map
            cs_locality = crawl_state.get("localities", {}).get(slug, {})
            pages_discovered = cs_locality.get("pages_discovered", [])
            url_to_file = {}
            for url in pages_discovered:
                h = md5_url(url)
                fpath = os.path.join(cache_dir, "%s.html" % h)
                if os.path.exists(fpath):
                    url_to_file[url] = fpath

            # Also add files that exist but aren't in crawl state
            for fname in os.listdir(cache_dir) if os.path.isdir(cache_dir) else []:
                if fname.endswith(".html"):
                    fpath = os.path.join(cache_dir, fname)
                    if fpath not in url_to_file.values():
                        url_to_file["__cached_" + fname] = fpath

            # Get sitemap URLs
            sitemap_urls = cs_locality.get("sitemap_urls", [])

            # Discover URLs to crawl
            targets = discover_crawl_urls(website_url, cache_dir, url_to_file, sitemap_urls)

            # For CivicPlus, also discover detail pages
            if cms == "civicplus":
                parsed = urllib.parse.urlparse(website_url)
                base = "%s://%s" % (parsed.scheme, parsed.netloc)

                # Look for Directory.aspx in cache
                for dir_url in [base + "/Directory.aspx", base + "/directory.aspx"]:
                    h = md5_url(dir_url)
                    fpath = os.path.join(cache_dir, "%s.html" % h)
                    if os.path.exists(fpath):
                        with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                            dir_html = f.read()
                        detail_urls = discover_civicplus_detail_urls(dir_html, base)
                        for du in detail_urls:
                            if du not in url_to_file:
                                targets.append({"url": du, "reason": "civicplus_detail"})
                        break

            if not targets:
                vlog("[skip] %s — no URLs to crawl" % name)
                loc_state["phases_done"].append("crawl")
                save_state(state)
                continue

            log("  [crawl] %s — %d target URLs" % (name, len(targets)))

            loc_fetched = 0
            loc_new_personnel = 0

            for target in targets[:100]:  # Cap at 100 per locality
                url = target["url"]

                # Check if already cached
                h = md5_url(url)
                cache_path = os.path.join(cache_dir, "%s.html" % h)
                if os.path.exists(cache_path):
                    continue

                vlog("    fetching: %s (%s)" % (url[:70], target.get("reason", "")))

                html = fetch_text_bypass(url, pw_browser)

                if html and len(html) > 200:
                    # Cache it
                    with open(cache_path, "w", encoding="utf-8") as f:
                        f.write(html)
                    loc_fetched += 1
                    total_fetched += 1

                    # Extract personnel immediately
                    page_data = extract_personnel_from_page(html, url)
                    if page_data["personnel"]:
                        existing = loc_state.get("personnel", [])
                        for pp in page_data["personnel"]:
                            if not any(ep["name"] == pp["name"] for ep in existing):
                                existing.append(pp)
                                loc_new_personnel += 1
                        loc_state["personnel"] = existing

                    if page_data["staff_counts"]:
                        loc_state.setdefault("staff_counts", []).extend(
                            page_data["staff_counts"])

                time.sleep(FETCH_DELAY)

            total_new_personnel += loc_new_personnel
            loc_state["phases_done"].append("crawl")
            save_state(state)

            log("    fetched %d pages, %d new personnel" %
                (loc_fetched, loc_new_personnel))

    finally:
        if pw_browser:
            try:
                pw_browser.close()
            except Exception:
                pass

    log("\nPhase 3 complete: %d pages fetched, %d new personnel" %
        (total_fetched, total_new_personnel))


# ---------------------------------------------------------------------------
# Phase 4: Assemble
# ---------------------------------------------------------------------------

def match_personnel_to_department(person, departments, url_to_dept=None):
    """Match a person to a department based on title keywords and URL."""
    # Try URL matching first
    source_url = person.get("source_url", "")
    if source_url and url_to_dept:
        dept = url_to_dept.get(source_url)
        if dept:
            return dept

    title = person.get("title", "").lower()
    name = person.get("name", "")

    best_match = None
    best_score = 0

    for dept in departments:
        dept_name = dept.get("name", "").lower()
        dept_url = dept.get("url", "").lower()
        score = 0

        # Title contains department-related keywords
        if "police" in title and "police" in dept_name:
            score += 10
        elif "fire" in title and "fire" in dept_name:
            score += 10
        elif "sheriff" in title and "sheriff" in dept_name:
            score += 10

        # Generic title-to-department matching
        title_dept_map = {
            "city manager": ["city manager", "administration", "executive"],
            "county administrator": ["county administrator", "administration"],
            "town manager": ["town manager", "administration"],
            "finance": ["finance", "treasury"],
            "treasurer": ["treasurer", "treasury", "finance"],
            "clerk": ["clerk", "circuit court"],
            "commonwealth": ["commonwealth", "attorney"],
            "registrar": ["registrar", "election", "voter"],
            "assessor": ["assessor", "real estate", "assessment"],
            "library": ["library"],
            "parks": ["parks", "recreation"],
            "public works": ["public works", "infrastructure"],
            "utilities": ["utilities", "water", "sewer"],
            "planning": ["planning", "zoning"],
            "building": ["building", "inspection", "permits"],
            "technology": ["technology", "information", "it"],
            "human resources": ["human resources", "hr", "personnel"],
            "communications": ["communications", "public information"],
        }

        for title_kw, dept_kws in title_dept_map.items():
            if title_kw in title:
                for dk in dept_kws:
                    if dk in dept_name:
                        score += 8
                        break

        # URL path matching
        if source_url and dept_url:
            source_path = urllib.parse.urlparse(source_url).path.lower()
            dept_path = urllib.parse.urlparse(dept_url).path.lower()
            if source_path and dept_path:
                # Same path or one contains the other
                if source_path == dept_path:
                    score += 15
                elif dept_path in source_path or source_path in dept_path:
                    score += 5

        if score > best_score:
            best_score = score
            best_match = dept

    if best_score >= 5:
        return best_match
    return None


def classify_person_role(title):
    """Classify a person's role in the hierarchy."""
    title_lower = title.lower()

    # Top official
    if re.search(r'city\s+manager|county\s+(?:administrator|executive)|town\s+manager',
                 title_lower):
        return "top_official"

    # Department head
    if re.search(r'^(?:director|chief(?:\s+of)?|superintendent|commissioner|'
                 r'sheriff|treasurer|clerk|registrar|assessor|'
                 r'city\s+attorney|county\s+attorney|auditor|comptroller)\b',
                 title_lower):
        return "head"

    # Deputy/assistant
    if re.search(r'^(?:deputy|assistant|associate|vice)\s+', title_lower):
        return "deputy"

    # Division head
    if re.search(r'division\s+(?:chief|director|manager)|'
                 r'bureau\s+(?:chief|commander|director)|'
                 r'section\s+(?:chief|head|manager)', title_lower):
        return "division_head"

    # Law enforcement middle management
    if re.search(r'^(?:major|commander|captain)\b', title_lower):
        return "division_head"

    # Supervisor level
    if re.search(r'^(?:lieutenant|sergeant)\b', title_lower):
        return "supervisor"

    return "staff"


def build_department_tree(departments, personnel, fte_data, budget_data,
                          url_to_dept=None, dept_personnel_map=None):
    """Build hierarchical department tree with matched personnel."""

    # Build URL -> department mapping (exact URL and path-based)
    if not url_to_dept:
        url_to_dept = {}
    path_to_dept = {}  # URL path -> department
    for dept in departments:
        dept_url = dept.get("url", "")
        if dept_url:
            url_to_dept[dept_url] = dept
            path = urllib.parse.urlparse(dept_url).path.lower().rstrip("/")
            if path:
                path_to_dept[path] = dept

    # Build source page URL -> department mapping from dept_personnel_map
    page_to_dept = {}
    if dept_personnel_map:
        for page_url in dept_personnel_map:
            # Try matching page URL to a department URL
            page_path = urllib.parse.urlparse(page_url).path.lower().rstrip("/")
            for dept_path, dept in path_to_dept.items():
                if page_path == dept_path:
                    page_to_dept[page_url] = dept
                    break
                # Also match if page URL path contains dept-related keywords
                dept_name_slug = dept.get("name", "").lower().replace(" ", "-").replace("'", "")
                if dept_name_slug and len(dept_name_slug) > 5 and dept_name_slug in page_path:
                    page_to_dept[page_url] = dept
                    break

    # Merge url_to_dept with page_to_dept
    combined_url_to_dept = dict(url_to_dept)
    combined_url_to_dept.update(page_to_dept)

    # Match each person to a department
    dept_personnel = {}  # dept_name_lower -> list of personnel
    unmatched = []

    for person in personnel:
        # First try direct URL match
        source_url = person.get("source_url", "")
        dept = combined_url_to_dept.get(source_url)

        # Then try path-based match
        if not dept and source_url:
            source_path = urllib.parse.urlparse(source_url).path.lower().rstrip("/")
            dept = path_to_dept.get(source_path)

            # Try partial path matching
            if not dept:
                for dept_path, d in path_to_dept.items():
                    if source_path.startswith(dept_path) or dept_path.startswith(source_path):
                        dept = d
                        break

        # Finally try title-based matching
        if not dept:
            dept = match_personnel_to_department(person, departments, combined_url_to_dept)

        if dept:
            key = dept.get("name", "").lower()
            dept_personnel.setdefault(key, []).append(person)
        else:
            unmatched.append(person)

    # Match FTE data to departments
    dept_fte = {}  # dept_name_lower -> fte record
    for fte in fte_data:
        fte_dept = fte.get("department", "").lower()
        # Try exact match first
        for dept in departments:
            dept_lower = dept.get("name", "").lower()
            canonical = dept.get("canonical_name", "").lower()
            if fte_dept == dept_lower or fte_dept == canonical:
                dept_fte[dept_lower] = fte
                break
            elif fte_dept in dept_lower or dept_lower in fte_dept:
                if dept_lower not in dept_fte:
                    dept_fte[dept_lower] = fte
                break

    # Match budget data to departments
    dept_budget = {}
    for bd in budget_data:
        bd_dept = bd.get("department", "").lower()
        for dept in departments:
            dept_lower = dept.get("name", "").lower()
            canonical = dept.get("canonical_name", "").lower()
            if bd_dept == dept_lower or bd_dept == canonical:
                dept_budget[dept_lower] = bd
                break
            elif bd_dept in dept_lower or dept_lower in bd_dept:
                if dept_lower not in dept_budget:
                    dept_budget[dept_lower] = bd
                break

    # Build tree for each department
    formatted_departments = []
    for dept in departments:
        dept_name = dept.get("name", "")
        dept_lower = dept_name.lower()

        # Get matched personnel
        people = dept_personnel.get(dept_lower, [])

        # Classify and sort personnel
        head = None
        deputies = []
        division_heads = []

        for person in people:
            role = classify_person_role(person.get("title", ""))
            person_record = {
                "name": person["name"],
                "title": person["title"],
            }
            # Add contact info if available
            if person.get("phone"):
                person_record["phone"] = person["phone"]
            if person.get("email"):
                person_record["email"] = person["email"]

            if role == "head" or role == "top_official":
                if head is None:
                    head = person_record
                else:
                    deputies.append(person_record)
            elif role == "deputy":
                deputies.append(person_record)
            elif role == "division_head":
                division_heads.append(person_record)

        # Get existing head from department data if we didn't find one
        if head is None and dept.get("head"):
            existing_head = dept["head"]
            if isinstance(existing_head, dict) and existing_head.get("name"):
                head = {
                    "name": existing_head["name"],
                    "title": existing_head.get("title", ""),
                }

        # Get FTE data
        fte = dept_fte.get(dept_lower)
        staff_count = None
        if fte:
            staff_count = {
                "count": fte["count"],
                "count_type": fte.get("count_type", "FTE"),
                "fiscal_year": fte.get("fiscal_year"),
            }

        # Get budget data
        budget = dept_budget.get(dept_lower)
        budget_record = None
        if budget:
            budget_record = {
                "amount": budget["amount"],
                "fiscal_year": budget.get("fiscal_year"),
            }
        elif dept.get("budget") and dept["budget"].get("amount"):
            budget_record = dept["budget"]

        # Get contact info
        contact_info = dept.get("contact", {})
        contact = {
            "phone": contact_info.get("phone", []),
            "email": contact_info.get("email", []),
            "address": contact_info.get("address"),
        }

        # Build divisions list
        divisions = []
        for dh in division_heads:
            divisions.append({
                "name": "",  # Will be inferred from title if possible
                "head": dh,
                "units": [],
            })

        # Also include sub_divisions from existing data
        for sub in dept.get("sub_divisions", []):
            if isinstance(sub, dict):
                divisions.append({
                    "name": sub.get("name", ""),
                    "head": None,
                    "units": [],
                })

        # Compute extraction confidence
        confidence = compute_extraction_confidence(dept, head, deputies, staff_count,
                                                     budget_record, divisions)

        formatted = {
            "name": dept_name,
            "category": dept.get("category", classify_department(dept_name)),
            "head": head,
            "deputies": deputies,
            "budget": budget_record or {"amount": None, "fiscal_year": None},
            "staff_count": staff_count,
            "contact": contact,
            "divisions": divisions,
            "extraction_confidence": confidence,
        }
        formatted_departments.append(formatted)

    return formatted_departments, unmatched


def compute_extraction_confidence(dept, head, deputies, staff_count, budget, divisions):
    """Compute extraction confidence score for a department."""
    score = 0.20  # Base

    if dept.get("url"):
        score += 0.10

    contact = dept.get("contact", {})
    if contact.get("phone"):
        score += 0.10
    if contact.get("email"):
        score += 0.05
    if contact.get("address"):
        score += 0.05

    if head:
        score += 0.20
    if deputies:
        score += 0.10
    if staff_count:
        score += 0.10
    if budget and budget.get("amount"):
        score += 0.05
    if divisions:
        score += 0.05

    return round(min(score, 1.0), 2)


def deduplicate_personnel(personnel):
    """Deduplicate personnel by name, keeping highest confidence."""
    seen = {}
    for p in personnel:
        key = p["name"].lower()
        if key not in seen or p.get("confidence", 0) > seen[key].get("confidence", 0):
            seen[key] = p
    return list(seen.values())


def find_top_official(personnel):
    """Find the top municipal official (City Manager, County Admin, etc.)."""
    for person in personnel:
        role = classify_person_role(person.get("title", ""))
        if role == "top_official":
            return {
                "name": person["name"],
                "title": person["title"],
                "phone": person.get("phone"),
                "email": person.get("email"),
            }
    return None


def compute_quality_scores(departments):
    """Compute data quality metrics for a municipality."""
    total = len(departments)
    if total == 0:
        return {
            "departments_total": 0,
            "departments_with_head": 0,
            "departments_with_budget": 0,
            "departments_with_staff_count": 0,
            "coverage_score": 0.0,
        }

    with_head = sum(1 for d in departments if d.get("head"))
    with_budget = sum(1 for d in departments
                      if d.get("budget") and d["budget"].get("amount"))
    with_staff = sum(1 for d in departments if d.get("staff_count"))
    with_deputies = sum(1 for d in departments if d.get("deputies"))
    with_divisions = sum(1 for d in departments if d.get("divisions"))

    # Coverage score: weighted average
    coverage = 0.0
    if total > 0:
        head_pct = with_head / total
        budget_pct = with_budget / total
        staff_pct = with_staff / total
        deputy_pct = with_deputies / total
        coverage = (head_pct * 0.40 + budget_pct * 0.25 +
                    staff_pct * 0.20 + deputy_pct * 0.15)

    return {
        "departments_total": total,
        "departments_with_head": with_head,
        "departments_with_budget": with_budget,
        "departments_with_staff_count": with_staff,
        "departments_with_deputies": with_deputies,
        "departments_with_divisions": with_divisions,
        "coverage_score": round(coverage, 2),
    }


def phase_assemble(sites_data, state, single_locality=None, pilot_only=False):
    """Phase 4: Assemble hierarchical org chart JSON output."""
    log("=" * 60)
    log("PHASE 4: Assemble Org Charts")
    log("=" * 60)

    localities = sites_data.get("localities", [])
    if single_locality:
        localities = [l for l in localities if l["name"] == single_locality]
    if pilot_only:
        pilot_set = {p.lower() for p in PILOT_MUNICIPALITIES}
        localities = [l for l in localities if l["name"].lower() in pilot_set]

    # Load existing department data for department lists + merging
    existing_depts_data = {}
    if os.path.exists(EXISTING_DEPTS_FILE):
        with open(EXISTING_DEPTS_FILE, "r") as f:
            ed = json.load(f)
        for eloc in ed.get("localities", []):
            existing_depts_data[eloc["name"]] = eloc

    # Load seed data
    seed_data = {}
    if os.path.exists(SEED_FILE):
        with open(SEED_FILE, "r") as f:
            seed = json.load(f)
        for sl in seed.get("localities", []):
            seed_data[sl["name"]] = sl

    output_municipalities = []
    grand_total_depts = 0
    grand_total_heads = 0
    grand_total_budgets = 0
    grand_total_staff = 0

    for loc in localities:
        name = loc["name"]
        slug = make_slug(name)
        loc_state = get_loc_state(state, slug)
        website_url = loc.get("website_url", "")

        # Get personnel (deduplicated)
        personnel = deduplicate_personnel(loc_state.get("personnel", []))

        # Get departments from existing data or directory extraction
        departments = []
        existing_loc = existing_depts_data.get(name, {})
        if existing_loc.get("departments"):
            for ed in existing_loc["departments"]:
                departments.append(ed)
        elif loc_state.get("directory_departments"):
            for dd in loc_state["directory_departments"]:
                departments.append(dd)

        if not departments and not personnel:
            continue

        # Get FTE and budget data
        fte_data = loc_state.get("fte_data", [])
        budget_data = loc_state.get("budget_items", [])

        # Build department tree
        dept_personnel_map = loc_state.get("dept_personnel_map", {})
        formatted_depts, unmatched = build_department_tree(
            departments, personnel, fte_data, budget_data,
            dept_personnel_map=dept_personnel_map)

        # Find top official
        top_official = find_top_official(personnel)

        # Compute quality
        quality = compute_quality_scores(formatted_depts)

        # Sort departments: by category then name
        formatted_depts.sort(key=lambda d: (d.get("category", "zzz"), d.get("name", "")))

        seed_info = seed_data.get(name, {})
        municipality_record = {
            "name": name,
            "type": loc.get("type", seed_info.get("type", "")),
            "website_url": website_url,
            "top_official": top_official,
            "org_chart": {
                "departments": formatted_depts,
            },
            "data_quality": quality,
        }
        output_municipalities.append(municipality_record)

        grand_total_depts += quality["departments_total"]
        grand_total_heads += quality["departments_with_head"]
        grand_total_budgets += quality["departments_with_budget"]
        grand_total_staff += quality["departments_with_staff_count"]

        log("  %s: %d depts, %d heads, %d budgets, %d staff counts, score=%.2f" %
            (name, quality["departments_total"], quality["departments_with_head"],
             quality["departments_with_budget"], quality["departments_with_staff_count"],
             quality["coverage_score"]))

        if unmatched:
            vlog("    %d unmatched personnel:" % len(unmatched))
            for u in unmatched[:5]:
                vlog("      %s, %s" % (u["name"], u.get("title", "")))

    # Sort municipalities alphabetically
    output_municipalities.sort(key=lambda m: m["name"])

    output = {
        "schema": "wecanvote-va-municipality-org-charts-v1",
        "generated": TODAY,
        "summary": {
            "total_municipalities": len(output_municipalities),
            "total_departments": grand_total_depts,
            "departments_with_head": grand_total_heads,
            "departments_with_budget": grand_total_budgets,
            "departments_with_staff_count": grand_total_staff,
        },
        "municipalities": output_municipalities,
    }

    with open(OUTPUT_FILE, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    log("\nAssembly complete:")
    log("  Output: %s" % OUTPUT_FILE)
    log("  Municipalities: %d" % len(output_municipalities))
    log("  Departments: %d" % grand_total_depts)
    log("  With head: %d" % grand_total_heads)
    log("  With budget: %d" % grand_total_budgets)
    log("  With staff count: %d" % grand_total_staff)

    # Quality report
    log("\n--- Quality Report ---")
    for muni in output_municipalities:
        q = muni["data_quality"]
        log("  %-20s  depts=%3d  heads=%3d  budget=%3d  staff=%3d  score=%.2f" %
            (muni["name"], q["departments_total"], q["departments_with_head"],
             q["departments_with_budget"], q["departments_with_staff_count"],
             q["coverage_score"]))

    return output


# ---------------------------------------------------------------------------
# CLI and Main
# ---------------------------------------------------------------------------

def main():
    global VERBOSE

    parser = argparse.ArgumentParser(
        description="Extract Virginia municipality org charts from cached data")
    parser.add_argument("--phase", type=str, default=None,
                        choices=["mine-html", "mine-pdf", "crawl", "assemble"],
                        help="Run a single phase")
    parser.add_argument("--locality", type=str, default=None,
                        help="Process a single locality by name")
    parser.add_argument("--pilot-only", action="store_true",
                        help="Process only 5 pilot municipalities")
    parser.add_argument("--verbose", action="store_true",
                        help="Detailed output")
    parser.add_argument("--resume", action="store_true",
                        help="Resume from saved state (skip completed phases per locality)")
    args = parser.parse_args()

    VERBOSE = args.verbose

    log("Virginia Municipality Org Chart Extractor")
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
        state = {"localities": {}, "phase": None}
        log("Starting fresh extraction")

    if args.pilot_only:
        log("Pilot municipalities: %s" % ", ".join(PILOT_MUNICIPALITIES))

    # Determine phases
    if args.phase:
        phases = [args.phase]
    else:
        phases = ["mine-html", "mine-pdf", "crawl", "assemble"]

    # Run phases
    if "mine-html" in phases:
        phase_mine_html(sites_data, state,
                        single_locality=args.locality,
                        pilot_only=args.pilot_only)

    if "mine-pdf" in phases:
        phase_mine_pdfs(sites_data, state,
                        single_locality=args.locality,
                        pilot_only=args.pilot_only)

    if "crawl" in phases:
        phase_live_crawl(sites_data, state,
                         single_locality=args.locality,
                         pilot_only=args.pilot_only)

    if "assemble" in phases:
        phase_assemble(sites_data, state,
                       single_locality=args.locality,
                       pilot_only=args.pilot_only)

    log("\nDone.")


if __name__ == "__main__":
    main()
