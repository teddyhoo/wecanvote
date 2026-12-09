#!/usr/bin/env python3
"""National ACFR Probe — Discover and download Annual Comprehensive Financial
Reports (ACFRs) for the top 100 US metropolitan areas.

For each MSA: principal city + 10-15 largest suburbs (~1,200-1,500 entities).
Discovers ACFR URLs via multi-phase pipeline, logs the full access path,
and downloads the PDFs.

Phases:
  1. Website Discovery   — find/verify official municipal websites
  2. Finance Page Discovery — locate finance/budget landing pages
  3. ACFR Discovery      — find ACFR PDF links on finance pages
  4. Download            — download ACFR PDFs to local cache

Usage:
  python3 probe-national-acfr.py                    # all MSAs
  python3 probe-national-acfr.py --msa "Chicago"    # single MSA
  python3 probe-national-acfr.py --resume            # resume interrupted
  python3 probe-national-acfr.py --phase discovery   # single phase
  python3 probe-national-acfr.py --report-only       # regen HTML from state
  python3 probe-national-acfr.py -v                  # verbose
  python3 probe-national-acfr.py --dry-run           # preview, no fetching
  python3 probe-national-acfr.py --max-entities 50   # limit scope
"""

import argparse
import hashlib
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from html import escape
from pathlib import Path

# ============================================================================
# Section A: Constants & Config
# ============================================================================

ROOT = Path(__file__).resolve().parent.parent.parent
SEED_FILE = str(ROOT / "national-msa-entities.json")
CENSUS_FILE = str(ROOT / "us-municipalities-census-2026.json")
CACHE_DIR = str(ROOT / "municipality-cache")
STATE_FILE = os.path.join(CACHE_DIR, "_acfr_probe_state.json")
ACCESS_LOG_FILE = os.path.join(CACHE_DIR, "acfr-access-paths.json")
REPORT_FILE = str(ROOT / "acfr-probe-diagnostic.html")

TODAY = datetime.now().strftime("%Y-%m-%d")
USER_AGENT = "WeCanVote-ACFR-Probe/1.0 (civic transparency project)"
REALISTIC_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36")

# Rate limiting
FETCH_DELAY = 1.0
SEARCH_DELAY = 2.0

# Download limits
MAX_PDF_SIZE = 200 * 1024 * 1024  # 200 MB
DOWNLOAD_TIMEOUT = 120

# SSL context (some .gov sites have cert issues)
SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

# ACFR detection patterns
ACFR_RE = re.compile(
    r'(acfr|cafr|annual.comprehensive|financial.report|comprehensive.annual)',
    re.IGNORECASE)

ACFR_LINK_TEXT_RE = re.compile(
    r'(annual\s+comprehensive\s+financial\s+report|'
    r'comprehensive\s+annual\s+financial\s+report|'
    r'\bacfr\b|\bcafr\b|'
    r'audited?\s+financial\s+(?:report|statement)|'
    r'annual\s+financial\s+report|'
    r'independent\s+auditor)',
    re.IGNORECASE)

FISCAL_YEAR_RE = re.compile(
    r'(?:for\s+the\s+)?(?:fiscal\s+)?year\s+ended\s+\w+\s+\d+,?\s+(\d{4})|'
    r'fiscal\s+year\s+(\d{4})\s*[-/]\s*(\d{2,4})|'
    r'FY\s*[-/]?\s*(\d{4})|'
    r'20[12]\d[\s_-]20[12]\d|'
    r'\b(20[12]\d)\b',
    re.IGNORECASE)

# Common finance page paths to probe
FINANCE_PATHS = [
    "/finance", "/Finance", "/financial-reports", "/financial-reports/",
    "/budget", "/Budget", "/budget-finance", "/budget-and-finance",
    "/departments/finance", "/departments/finance/",
    "/government/departments/finance",
    "/government/finance", "/government/budget",
    "/city-government/finance", "/city-government/departments/finance",
    "/transparency", "/financial-transparency",
    "/DocumentCenter/Index/", "/Archive.aspx",
    "/financial-services", "/accounting",
    "/departments/accounting", "/departments/budget",
    "/annual-reports", "/annual-report",
    "/auditor", "/city-auditor", "/comptroller",
    "/comprehensive-annual-financial-report",
    "/acfr", "/cafr", "/ACFR", "/CAFR",
]

# State ACFR aggregator sites
STATE_ACFR_AGGREGATORS = {
    "TX": "https://comptroller.texas.gov/transparency/local/",
    "OH": "https://ohioauditor.gov/auditsearch/search.aspx",
    "CA": "https://www.sco.ca.gov/ard_locrpts.html",
    "FL": "https://flauditor.gov/pages/search.aspx",
    "PA": "https://www.paauditor.gov/audit-reports",
    "NY": "https://www.osc.state.ny.us/local-government/data",
    "IL": "https://www.ilga.gov/commission/lru/LocalGovernment.html",
    "MI": "https://www.michigan.gov/treasury/local/audit",
    "GA": "https://www.audits.ga.gov/rsaAudits/",
    "NC": "https://www.nctreasurer.com/slg-resources/financial-reports",
    "NJ": "https://www.nj.gov/dca/divisions/dlgs/resources/fiscal_data.html",
    "VA": "https://www.apa.virginia.gov/APA_Reports/Reports.aspx",
    "WA": "https://portal.sao.wa.gov/ReportSearch",
    "MA": "https://www.mass.gov/municipal-finance-reports",
    "TN": "https://www.comptroller.tn.gov/office-functions/la/audit-reports.html",
    "AZ": "https://www.azauditor.gov/reports-publications/cities-and-towns",
    "MN": "https://www.osa.state.mn.us/reports-data/",
    "CO": "https://www.colorado.gov/pacific/treasury/local-government-filings",
    "MO": "https://app.auditor.mo.gov/AuditReports/",
    "WI": "https://doa.wi.gov/budget/localgovt.htm",
    "SC": "https://osa.sc.gov/reports/",
    "AL": "https://examiners.alabama.gov/audit-reports.aspx",
    "LA": "https://app.lla.state.la.us/PublicReports.nsf",
    "KY": "https://auditor.ky.gov/Reports/Pages/default.aspx",
    "OR": "https://sos.oregon.gov/audits/Pages/default.aspx",
    "OK": "https://www.sai.ok.gov/audit-reports/",
    "CT": "https://www.opm.state.ct.us/igp/munfinsr/mfsr_home.htm",
    "UT": "https://auditor.utah.gov/municipal-reports/",
    "NV": "https://controller.nv.gov/FinancialReports/LocalGovFinancialRpts/",
    "AR": "https://www.arklegaudit.gov/reports",
    "MS": "https://www.osa.ms.gov/reports-data",
    "KS": "https://admin.ks.gov/offices/accounts-reports/municipal-services",
    "NM": "https://www.saonm.org/audit-reports",
    "NE": "https://auditors.nebraska.gov/APA/reportsbycounty",
    "ID": "https://legislature.idaho.gov/lso/audit/",
    "IA": "https://auditor.iowa.gov/reports",
    "IN": "https://www.in.gov/sboa/find-a-report/",
    "RI": "https://www.oag.ri.gov/offices-divisions/bureau-audits",
    "HI": "https://ags.hawaii.gov/auditor/",
    "DE": "https://auditor.delaware.gov/audits/",
    "WV": "https://www.wvsao.gov/eReport/eReport.aspx",
    "MD": "https://www.marylandtaxes.gov/individual/local-tax.php",
}

VERBOSE = False


def log(msg):
    """Print log message."""
    print(msg, flush=True)


def vlog(msg):
    """Print verbose log message."""
    if VERBOSE:
        print("  [v] " + msg, flush=True)

# ============================================================================
# Section B: Utilities
# ============================================================================

def make_entity_slug(name, state):
    """Convert entity name + state to filesystem-safe slug: 'new-york-ny'."""
    slug = name.lower().replace("'", "").replace(".", "").replace(",", "")
    slug = re.sub(r'[^a-z0-9]+', '-', slug).strip('-')
    return "%s-%s" % (slug, state.lower())


def make_msa_slug(msa_name):
    """Convert MSA name to filesystem-safe slug: 'new-york-newark-jersey-city'."""
    slug = msa_name.lower().replace("'", "").replace(".", "").replace(",", "")
    slug = re.sub(r'[^a-z0-9]+', '-', slug).strip('-')
    return slug


def extract_domain(url):
    """Extract domain from URL."""
    try:
        return urllib.parse.urlparse(url).netloc.lower()
    except Exception:
        return ""


def is_gov_domain(url):
    """Check if URL has a .gov or .us domain."""
    domain = extract_domain(url)
    return domain.endswith(".gov") or domain.endswith(".us")


def normalize_url(url):
    """Normalize URL for deduplication."""
    try:
        parsed = urllib.parse.urlparse(url)
        path = parsed.path.rstrip("/")
        return urllib.parse.urlunparse((
            parsed.scheme, parsed.netloc.lower(), path,
            parsed.params, parsed.query, ""
        ))
    except Exception:
        return url


def md5_url(url):
    """MD5 hash of URL for cache filenames."""
    return hashlib.md5(url.encode("utf-8")).hexdigest()


def sanitize_filename(name, max_len=200):
    """Make a string safe for use as a filename."""
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = re.sub(r'\s+', '_', name)
    name = name.strip('._')
    if len(name) > max_len:
        name = name[:max_len]
    return name


def fmt_size(nbytes):
    """Format byte count as human-readable string."""
    if nbytes is None:
        return "N/A"
    if nbytes < 1024:
        return "%d B" % nbytes
    elif nbytes < 1024 * 1024:
        return "%.1f KB" % (nbytes / 1024)
    else:
        return "%.1f MB" % (nbytes / (1024 * 1024))


def fmt_pop(pop):
    """Format population with commas."""
    if pop is None:
        return "N/A"
    return "{:,}".format(pop)


def h(s):
    """HTML-escape a string."""
    return escape(str(s)) if s else ""


# ============================================================================
# Section C: HTTP Fetching — 3-tier pattern
# ============================================================================

class DomainRateLimiter:
    """Track per-domain request timestamps to enforce polite delays."""

    def __init__(self, default_delay=1.0):
        self.default_delay = default_delay
        self._last_request = {}  # domain -> timestamp

    def wait(self, url):
        """Wait if needed before making a request to this domain."""
        domain = extract_domain(url)
        if not domain:
            return
        last = self._last_request.get(domain, 0)
        elapsed = time.time() - last
        if elapsed < self.default_delay:
            time.sleep(self.default_delay - elapsed)
        self._last_request[domain] = time.time()


RATE_LIMITER = DomainRateLimiter(FETCH_DELAY)


# --- Tier 1: urllib ---

def fetch_url(url, timeout=30, method="GET", accept=None):
    """Fetch a URL using urllib. Returns (status_code, headers, body_bytes) or (None, None, None)."""
    headers = {"User-Agent": USER_AGENT}
    if accept:
        headers["Accept"] = accept
    try:
        req = urllib.request.Request(url, method=method, headers=headers)
        resp = urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX)
        body = resp.read() if method != "HEAD" else b""
        return resp.getcode(), dict(resp.headers), body
    except urllib.error.HTTPError as e:
        return e.code, {}, b""
    except Exception as e:
        vlog("fetch error: %s -> %s" % (url[:80], e))
        return None, None, None


def fetch_text(url, timeout=30):
    """Fetch URL and return decoded text or None."""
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


def fetch_head(url, timeout=15):
    """HEAD request. Returns status code or None."""
    code, _, _ = fetch_url(url, timeout=timeout, method="HEAD")
    if code is None:
        code, _, _ = fetch_url(url, timeout=timeout)
    return code


# --- Tier 2: curl_cffi ---

def fetch_text_curl_cffi(url, timeout=15):
    """Fetch URL text using curl_cffi with Chrome TLS impersonation."""
    try:
        from curl_cffi import requests as curl_requests
        resp = curl_requests.get(url, impersonate="chrome", timeout=timeout)
        if resp.status_code < 400:
            return resp.text
        else:
            vlog("curl_cffi: HTTP %d for %s" % (resp.status_code, url[:80]))
            return None
    except ImportError:
        return None
    except Exception as e:
        vlog("curl_cffi error: %s -> %s" % (url[:80], e))
        return None


# --- Tier 3: Playwright ---

_PW_BROWSER = None

def get_playwright_browser():
    """Lazy-init a shared Playwright browser instance."""
    global _PW_BROWSER
    if _PW_BROWSER is None:
        try:
            from playwright.sync_api import sync_playwright
            pw = sync_playwright().start()
            _PW_BROWSER = pw.chromium.launch(headless=True)
            log("  [playwright] Browser launched")
        except Exception as e:
            log("  [playwright] Not available: %s" % e)
            return None
    return _PW_BROWSER


def fetch_text_playwright(url, timeout=30000):
    """Fetch URL text using a shared Playwright browser instance."""
    browser = get_playwright_browser()
    if not browser:
        return None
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
        vlog("playwright fetch error: %s -> %s" % (url[:80], e))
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


# --- Combined fetch ---

def fetch_text_bypass(url, timeout=15):
    """Three-tier WAF bypass: urllib -> curl_cffi -> Playwright."""
    # Tier 1: urllib (fastest)
    text = fetch_text(url, timeout=timeout)
    if text and len(text) > 200 and "Just a moment" not in text[:500]:
        return text

    # Tier 2: curl_cffi (TLS impersonation)
    text = fetch_text_curl_cffi(url, timeout=timeout)
    if text and len(text) > 200 and "Just a moment" not in text[:500]:
        return text

    # Tier 3: Playwright (JS challenges)
    vlog("urllib+curl_cffi blocked, trying Playwright for %s" % url[:80])
    return fetch_text_playwright(url)


def download_file(url, local_path, timeout=120):
    """Download a file to local_path. Returns file size or None."""
    parsed = urllib.parse.urlparse(url)
    decoded_path = urllib.parse.unquote(parsed.path)
    decoded_query = urllib.parse.unquote(parsed.query)
    safe_path = urllib.parse.quote(decoded_path, safe="/:@!$&'()*+,;=-._~")
    safe_query = urllib.parse.quote(decoded_query, safe="/:@!$&'()*+,;=-._~?=")
    url = urllib.parse.urlunparse((parsed.scheme, parsed.netloc, safe_path,
                                   parsed.params, safe_query, parsed.fragment))
    headers = {"User-Agent": USER_AGENT}
    try:
        req = urllib.request.Request(url, headers=headers)
        resp = urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX)
        os.makedirs(os.path.dirname(local_path), exist_ok=True)

        tmp_path = local_path + ".tmp"
        total = 0
        with open(tmp_path, "wb") as f:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                f.write(chunk)
                total += len(chunk)
                if total > MAX_PDF_SIZE:
                    log("    download aborted: exceeds %s" % fmt_size(MAX_PDF_SIZE))
                    os.remove(tmp_path)
                    return None
        os.replace(tmp_path, local_path)
        return total
    except Exception as e:
        log("    download error: %s -> %s" % (url[:80], e))
        for p in [local_path + ".tmp", local_path]:
            if os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass
        return None

# ============================================================================
# Section D: Seed Data Loading
# ============================================================================

def load_seed():
    """Load national-msa-entities.json."""
    if not os.path.exists(SEED_FILE):
        log("ERROR: %s not found." % SEED_FILE)
        sys.exit(1)
    with open(SEED_FILE, "r") as f:
        return json.load(f)


def load_seed_for_msa(msa_filter):
    """Load seed data filtered to a single MSA (by partial name match)."""
    seed = load_seed()
    msa_filter_lower = msa_filter.lower()
    matched = [m for m in seed["msas"]
               if msa_filter_lower in m["msa_name"].lower()
               or msa_filter_lower in m["principal_city"].lower()]
    if not matched:
        log("ERROR: No MSA matching '%s'" % msa_filter)
        sys.exit(1)
    seed["msas"] = matched
    return seed


def load_census_websites():
    """Load census web_address lookup: (name_lower, state) -> url."""
    if not os.path.exists(CENSUS_FILE):
        return {}
    with open(CENSUS_FILE, "r") as f:
        census = json.load(f)
    lookup = {}
    for state_code, state_data in census.get("states", {}).items():
        for county in state_data.get("counties", []):
            name = county["name"].lower().strip()
            web = county.get("web_address", "")
            if web:
                lookup[(name, state_code)] = web
    return lookup


# ============================================================================
# Section E: State Management
# ============================================================================

def load_state():
    """Load probe state from disk."""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            log("WARNING: Corrupt state file, starting fresh")
    return {"entities": {}, "started": TODAY, "last_updated": TODAY}


def save_state(state):
    """Save probe state atomically."""
    state["last_updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(CACHE_DIR, exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=2)
    os.replace(tmp, STATE_FILE)


def get_entity_state(state, entity_key):
    """Get or create state entry for an entity. Key = 'msa-slug/entity-slug'."""
    if entity_key not in state["entities"]:
        state["entities"][entity_key] = {
            "phases_completed": [],
            "official_website": None,
            "website_source": None,
            "finance_page": None,
            "finance_method": None,
            "acfr_url": None,
            "acfr_confidence": 0.0,
            "acfr_fiscal_year": None,
            "acfr_file_size": None,
            "download_status": None,
            "download_path": None,
            "error_log": [],
        }
    return state["entities"][entity_key]


# ============================================================================
# Section F: Access Path Logging
# ============================================================================

def load_access_log():
    """Load access path log from disk."""
    if os.path.exists(ACCESS_LOG_FILE):
        try:
            with open(ACCESS_LOG_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {"entities": {}}


def save_access_log(access_log):
    """Save access path log atomically."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    tmp = ACCESS_LOG_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(access_log, f, indent=2)
    os.replace(tmp, ACCESS_LOG_FILE)


def log_access_step(access_log, entity_key, phase, action, input_val,
                    output_val, details="", status="ok"):
    """Record one step in an entity's access path."""
    if entity_key not in access_log["entities"]:
        access_log["entities"][entity_key] = []
    access_log["entities"][entity_key].append({
        "phase": phase,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "action": action,
        "input": str(input_val)[:500] if input_val else "",
        "output": str(output_val)[:500] if output_val else "",
        "details": str(details)[:500],
        "status": status,
    })


def summarize_access_path(access_log, entity_key):
    """Generate a summary string of the entity's access path."""
    steps = access_log.get("entities", {}).get(entity_key, [])
    if not steps:
        return "no steps recorded"
    actions = [s["action"] for s in steps if s["status"] == "ok"]
    return " -> ".join(actions) if actions else "all steps failed"

# ============================================================================
# Section G: Phase 1 — Website Discovery
# ============================================================================

def search_duckduckgo(query):
    """Search DuckDuckGo HTML. Returns list of (title, url) tuples.

    Note: DDG HTML endpoint now serves bot-detection challenges to automated
    requests.  This function tries the HTML endpoint first; if it gets a
    challenge page it returns [].  Callers should not rely on DDG and should
    have direct-probe fallbacks.
    """
    encoded = urllib.parse.quote_plus(query)
    search_url = "https://html.duckduckgo.com/html/?q=%s" % encoded

    text = fetch_text(search_url, timeout=20)
    if not text:
        return []

    # Detect bot challenge page
    if "anomaly" in text[:3000] or "bots use DuckDuckGo" in text[:3000]:
        vlog("DDG returned bot challenge — search unavailable")
        return []

    results = []
    for m in re.finditer(
        r'<a\s+rel="nofollow"\s+class="result__a"\s+href="([^"]+)"[^>]*>(.*?)</a>',
        text, re.DOTALL
    ):
        url = m.group(1)
        title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        um = re.search(r"uddg=([^&]+)", url)
        if um:
            url = urllib.parse.unquote(um.group(1))
        if url.startswith("http"):
            results.append((title, url))

    return results[:10]


# Hard-coded URLs for well-known entities whose domains don't follow patterns
_KNOWN_ENTITY_URLS = {
    ("Washington", "DC"): "https://dc.gov",
    ("Arlington", "VA"): "https://www.arlingtonva.us",
    ("New York", "NY"): "https://www.nyc.gov",
    ("Los Angeles", "CA"): "https://www.lacity.gov",
    ("Chicago", "IL"): "https://www.chicago.gov",
    ("Houston", "TX"): "https://www.houstontx.gov",
    ("Philadelphia", "PA"): "https://www.phila.gov",
    ("San Antonio", "TX"): "https://www.sanantonio.gov",
    ("San Diego", "CA"): "https://www.sandiego.gov",
    ("Dallas", "TX"): "https://www.dallascityhall.com",
    ("San Jose", "CA"): "https://www.sanjoseca.gov",
    ("Austin", "TX"): "https://www.austintexas.gov",
    ("Jacksonville", "FL"): "https://www.coj.net",
    ("Fort Worth", "TX"): "https://www.fortworthtexas.gov",
    ("San Francisco", "CA"): "https://sf.gov",
    ("Indianapolis", "IN"): "https://www.indy.gov",
    ("Columbus", "OH"): "https://www.columbus.gov",
    ("Charlotte", "NC"): "https://www.charlottenc.gov",
    ("Seattle", "WA"): "https://www.seattle.gov",
    ("Denver", "CO"): "https://www.denvergov.org",
    ("Nashville", "TN"): "https://www.nashville.gov",
    ("Oklahoma City", "OK"): "https://www.okc.gov",
    ("Portland", "OR"): "https://www.portland.gov",
    ("Las Vegas", "NV"): "https://www.lasvegasnevada.gov",
    ("Memphis", "TN"): "https://www.memphistn.gov",
    ("Louisville", "KY"): "https://louisvilleky.gov",
    ("Baltimore", "MD"): "https://www.baltimorecity.gov",
    ("Milwaukee", "WI"): "https://city.milwaukee.gov",
    ("Albuquerque", "NM"): "https://www.cabq.gov",
    ("Tucson", "AZ"): "https://www.tucsonaz.gov",
    ("Fresno", "CA"): "https://www.fresno.gov",
    ("Sacramento", "CA"): "https://www.cityofsacramento.org",
    ("Kansas City", "MO"): "https://www.kcmo.gov",
    ("Atlanta", "GA"): "https://www.atlantaga.gov",
    ("Omaha", "NE"): "https://www.cityofomaha.org",
    ("Miami", "FL"): "https://www.miamigov.com",
    ("Minneapolis", "MN"): "https://www.minneapolismn.gov",
    ("New Orleans", "LA"): "https://www.nola.gov",
    ("Tampa", "FL"): "https://www.tampa.gov",
    ("Orlando", "FL"): "https://www.orlando.gov",
    ("St. Louis", "MO"): "https://www.stlouis-mo.gov",
    ("Pittsburgh", "PA"): "https://pittsburghpa.gov",
    ("Cincinnati", "OH"): "https://www.cincinnati-oh.gov",
    ("Cleveland", "OH"): "https://www.clevelandohio.gov",
    ("Raleigh", "NC"): "https://raleighnc.gov",
    ("St. Paul", "MN"): "https://www.stpaul.gov",
    ("Honolulu", "HI"): "https://www.honolulu.gov",
    ("Richmond", "VA"): "https://www.rva.gov",
    ("Boise", "ID"): "https://www.cityofboise.org",
    ("Salt Lake City", "UT"): "https://www.slc.gov",
    ("Birmingham", "AL"): "https://www.birminghamal.gov",
    ("Buffalo", "NY"): "https://www.buffalony.gov",
    ("Rochester", "NY"): "https://www.cityofrochester.gov",
    ("Boston", "MA"): "https://www.boston.gov",
    ("Phoenix", "AZ"): "https://www.phoenix.gov",
    ("Detroit", "MI"): "https://detroitmi.gov",
}

# Well-known government URL patterns for US municipalities
_GOV_URL_TEMPLATES = [
    "https://www.{city}{st}.gov",
    "https://www.cityof{city}.com",
    "https://www.cityof{city}.org",
    "https://www.{city}{st}.us",
    "https://{city}{st}.gov",
    "https://www.{city}.gov",
    "https://www.{city}city.gov",
    "https://www.{city}city.com",
    "https://www.{city}city.org",
    "https://www.cityof{city}.gov",
    "https://www.{city}-{st}.gov",
    "https://www.{city}county.gov",
    "https://www.co.{city}.{st}.us",
    "https://www.{city}.{st}.us",
    "https://www.{city}township.com",
    "https://www.{city}township.org",
    "https://www.{city}borough.org",
    "https://www.townof{city}.com",
    "https://www.townof{city}.org",
    "https://www.villageof{city}.org",
    "https://www.villageof{city}.com",
    "https://www.{city}village.org",
]


def try_common_gov_urls(entity_name, state_code, entity_type="city"):
    """Probe well-known government URL patterns. Returns first reachable,
    validated URL or None.  Only accepts .gov/.us domains, or .org/.com
    domains whose page content mentions the entity name."""
    # Check hard-coded known URLs first
    known = _KNOWN_ENTITY_URLS.get((entity_name, state_code))
    if known:
        RATE_LIMITER.wait(known)
        text = fetch_text_bypass(known, timeout=15)
        if text and len(text) > 500:
            vlog("known entity URL hit: %s" % known)
            return known

    city = re.sub(r'[^a-z]', '', entity_name.lower())
    st = state_code.lower()

    # Prioritize patterns based on entity type
    templates = list(_GOV_URL_TEMPLATES)
    if entity_type == "county":
        county_pats = [t for t in templates if "county" in t or "co." in t]
        templates = county_pats + [t for t in templates if t not in county_pats]
    elif entity_type in ("town", "township"):
        town_pats = [t for t in templates if "town" in t]
        templates = town_pats + [t for t in templates if t not in town_pats]
    elif entity_type in ("village",):
        village_pats = [t for t in templates if "village" in t]
        templates = village_pats + [t for t in templates if t not in village_pats]

    tried = set()
    for tmpl in templates:
        url = tmpl.format(city=city, st=st)
        if url in tried:
            continue
        tried.add(url)
        RATE_LIMITER.wait(url)
        # Try GET first (some sites 403 on HEAD but serve GET)
        text = fetch_text(url, timeout=12)
        if text and len(text) > 500:
            domain = extract_domain(url)
            is_gov = domain.endswith(".gov") or domain.endswith(".us")

            # For .gov/.us — accept if the page rendered
            if is_gov:
                vlog("gov URL pattern hit: %s (.gov domain)" % url)
                return url

            # For non-.gov — verify the entity name appears on the page
            name_clean = entity_name.lower()
            for sfx in [" city", " county", " town", " village", " borough"]:
                name_clean = name_clean.replace(sfx, "")
            if name_clean in text.lower():
                vlog("gov URL pattern hit: %s (name verified)" % url)
                return url
            else:
                vlog("gov URL pattern skip: %s (name '%s' not on page)" % (url, name_clean))
    return None


def validate_entity_url(url, entity_name):
    """Check if URL looks like an official municipal website."""
    parsed = urllib.parse.urlparse(url)
    domain = parsed.netloc.lower()
    is_gov = domain.endswith(".gov") or domain.endswith(".us")

    code = fetch_head(url)
    if not code or code >= 400:
        return False, "unreachable (HTTP %s)" % code

    text = fetch_text(url, timeout=15)
    if text:
        name_lower = entity_name.lower()
        for suffix in [" city", " county", " town", " village", " borough", " township"]:
            name_lower = name_lower.replace(suffix, "")
        if name_lower in text.lower():
            return True, "name found on page"
        elif is_gov:
            return True, "gov domain (name not confirmed)"

    if is_gov:
        return True, "gov domain"

    return False, "not gov domain and name not found"


def phase_website_discovery(seed, state, access_log, census_lookup,
                            dry_run=False, max_entities=None):
    """Phase 1: Discover/verify official website URLs for all entities."""
    log("=" * 60)
    log("PHASE 1: Website Discovery")
    log("=" * 60)

    found = 0
    failed = 0
    skipped = 0
    count = 0

    for msa in seed["msas"]:
        msa_slug = make_msa_slug(msa["msa_name"])
        for ent in msa["entities"]:
            if max_entities and count >= max_entities:
                return found, failed, skipped
            count += 1

            entity_key = "%s/%s" % (msa_slug, make_entity_slug(ent["name"], ent["state"]))
            es = get_entity_state(state, entity_key)

            if "website" in es["phases_completed"]:
                vlog("skip %s — already discovered" % entity_key)
                skipped += 1
                continue

            name = ent["name"]
            st = ent["state"]
            log("  [%d] %s, %s" % (count, name, st))

            if dry_run:
                log("    [dry-run] would probe")
                skipped += 1
                continue

            # Strategy 1: known_website from seed
            url = ent.get("known_website")
            if url:
                vlog("trying known_website: %s" % url)
                RATE_LIMITER.wait(url)
                code = fetch_head(url)
                if code and code < 400:
                    log("    OK (seed): %s" % url)
                    es["official_website"] = url
                    es["website_source"] = "seed"
                    es["phases_completed"].append("website")
                    log_access_step(access_log, entity_key, "website",
                                    "seed_known_website", url, url,
                                    "HTTP %s" % code)
                    save_state(state)
                    save_access_log(access_log)
                    found += 1
                    continue
                elif code == 403 or code is None:
                    # Some sites block HEAD or plain urllib — try bypass
                    vlog("HEAD returned %s, trying bypass: %s" % (code, url))
                    text = fetch_text_bypass(url, timeout=15)
                    if text and len(text) > 500:
                        log("    OK (seed, bypass): %s" % url)
                        es["official_website"] = url
                        es["website_source"] = "seed"
                        es["phases_completed"].append("website")
                        log_access_step(access_log, entity_key, "website",
                                        "seed_known_website", url, url,
                                        "HEAD %s, bypass ok" % code)
                        save_state(state)
                        save_access_log(access_log)
                        found += 1
                        continue
                    else:
                        vlog("seed URL failed: HEAD %s and bypass failed too" % code)
                else:
                    vlog("seed URL failed: HTTP %s" % code)

            # Strategy 2: Census GMAF cross-reference
            census_url = census_lookup.get((name.lower(), st))
            if census_url and census_url != url:
                vlog("trying census URL: %s" % census_url)
                RATE_LIMITER.wait(census_url)
                code = fetch_head(census_url)
                if code and code < 400:
                    log("    OK (census): %s" % census_url)
                    es["official_website"] = census_url
                    es["website_source"] = "census_gmaf"
                    es["phases_completed"].append("website")
                    log_access_step(access_log, entity_key, "website",
                                    "census_gmaf", name, census_url,
                                    "HTTP %s" % code)
                    save_state(state)
                    save_access_log(access_log)
                    found += 1
                    continue

            # Strategy 3: Probe common government URL patterns
            entity_type = ent.get("entity_type", "city")
            vlog("probing common gov URL patterns...")
            gov_url = try_common_gov_urls(name, st, entity_type)
            if gov_url:
                log("    FOUND (gov pattern): %s" % gov_url)
                es["official_website"] = gov_url
                es["website_source"] = "gov_pattern"
                es["phases_completed"].append("website")
                log_access_step(access_log, entity_key, "website",
                                "gov_pattern_probe", name, gov_url)
                save_state(state)
                save_access_log(access_log)
                found += 1
                continue

            # Strategy 4: DuckDuckGo search (may fail due to bot detection)
            query = '"%s" %s %s official website' % (name, entity_type, st)
            vlog("DDG search: %s" % query)
            time.sleep(SEARCH_DELAY)
            results = search_duckduckgo(query)
            log_access_step(access_log, entity_key, "website",
                            "duckduckgo_search", query,
                            "%d results" % len(results))

            search_found = False
            for title, result_url in results:
                if is_gov_domain(result_url):
                    RATE_LIMITER.wait(result_url)
                    valid, reason = validate_entity_url(result_url, name)
                    if valid:
                        log("    FOUND (search, .gov): %s" % result_url)
                        es["official_website"] = result_url
                        es["website_source"] = "search_gov"
                        es["phases_completed"].append("website")
                        log_access_step(access_log, entity_key, "website",
                                        "search_validate", result_url,
                                        result_url, reason)
                        save_state(state)
                        save_access_log(access_log)
                        found += 1
                        search_found = True
                        break

            if not search_found:
                for title, result_url in results:
                    domain = extract_domain(result_url)
                    if domain.endswith(".org"):
                        RATE_LIMITER.wait(result_url)
                        valid, reason = validate_entity_url(result_url, name)
                        if valid:
                            log("    FOUND (search, .org): %s" % result_url)
                            es["official_website"] = result_url
                            es["website_source"] = "search_org"
                            es["phases_completed"].append("website")
                            log_access_step(access_log, entity_key, "website",
                                            "search_validate_org", result_url,
                                            result_url, reason)
                            save_state(state)
                            save_access_log(access_log)
                            found += 1
                            search_found = True
                            break

            if not search_found:
                log("    NOT FOUND")
                es["error_log"].append("website: no official URL found")
                es["phases_completed"].append("website")
                log_access_step(access_log, entity_key, "website",
                                "not_found", name, None,
                                status="fail")
                save_state(state)
                save_access_log(access_log)
                failed += 1

    log("\nPhase 1 complete: %d found, %d failed, %d skipped" %
        (found, failed, skipped))
    return found, failed, skipped


# ============================================================================
# Section H: Phase 2 — Finance Page Discovery
# ============================================================================

def try_known_finance_paths(base_url):
    """Probe common finance page paths. Returns first valid URL or None."""
    parsed = urllib.parse.urlparse(base_url)
    base = "%s://%s" % (parsed.scheme, parsed.netloc)

    for path in FINANCE_PATHS:
        url = base + path
        RATE_LIMITER.wait(url)
        code = fetch_head(url)
        if code and code < 400:
            vlog("finance path hit: %s (HTTP %d)" % (path, code))
            return url
        time.sleep(0.3)
    return None


def search_sitemap_for_finance(base_url):
    """Parse sitemap.xml looking for finance/budget/ACFR pages."""
    parsed = urllib.parse.urlparse(base_url)
    sitemap_url = "%s://%s/sitemap.xml" % (parsed.scheme, parsed.netloc)

    RATE_LIMITER.wait(sitemap_url)
    text = fetch_text(sitemap_url, timeout=15)
    if not text:
        return None

    urls, sub_sitemaps = parse_sitemap_xml(text, sitemap_url)

    # Also check sub-sitemaps (up to 3)
    for sub_url in sub_sitemaps[:3]:
        RATE_LIMITER.wait(sub_url)
        sub_text = fetch_text(sub_url, timeout=15)
        if sub_text:
            sub_urls, _ = parse_sitemap_xml(sub_text, sub_url)
            urls.extend(sub_urls)

    # Filter for finance-related URLs
    finance_re = re.compile(
        r'finance|budget|fiscal|acfr|cafr|audit|financial|treasurer|comptroller',
        re.IGNORECASE)
    finance_urls = [u for u in urls if finance_re.search(u)]

    if finance_urls:
        # Prefer ACFR-specific, then finance, then budget
        for pattern in [r'acfr|cafr', r'financial.report', r'finance', r'budget', r'audit']:
            for u in finance_urls:
                if re.search(pattern, u, re.IGNORECASE):
                    return u
        return finance_urls[0]
    return None


def parse_sitemap_xml(xml_text, base_url):
    """Parse sitemap XML and return (urls, sub_sitemaps)."""
    urls = []
    sub_sitemaps = []
    try:
        xml_text = re.sub(r'\s+xmlns\s*=\s*"[^"]*"', '', xml_text, count=1)
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return urls, sub_sitemaps

    for sitemap_elem in root.iter("sitemap"):
        loc_elem = sitemap_elem.find("loc")
        if loc_elem is not None and loc_elem.text:
            sub_sitemaps.append(urllib.parse.urljoin(base_url, loc_elem.text.strip()))

    for url_elem in root.iter("url"):
        loc_elem = url_elem.find("loc")
        if loc_elem is not None and loc_elem.text:
            urls.append(urllib.parse.urljoin(base_url, loc_elem.text.strip()))

    return urls, sub_sitemaps


def crawl_homepage_for_finance_links(base_url):
    """Fetch homepage and extract links with finance/budget/ACFR text."""
    RATE_LIMITER.wait(base_url)
    html = fetch_text_bypass(base_url)
    if not html:
        return None

    finance_re = re.compile(
        r'finance|budget|fiscal|financial|treasurer|comptroller|acfr|cafr|audit',
        re.IGNORECASE)

    candidates = []
    for m in re.finditer(
        r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>', html, re.IGNORECASE | re.DOTALL
    ):
        href = m.group(1)
        link_text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        full_url = urllib.parse.urljoin(base_url, href)

        # Must be same domain or .gov
        link_domain = extract_domain(full_url)
        base_domain = extract_domain(base_url)
        if link_domain != base_domain and not link_domain.endswith(".gov"):
            continue

        if finance_re.search(link_text) or finance_re.search(href):
            # Score: ACFR/CAFR > finance > budget > audit
            score = 0
            combined = (link_text + " " + href).lower()
            if "acfr" in combined or "cafr" in combined:
                score = 10
            elif "financial report" in combined or "annual report" in combined:
                score = 8
            elif "finance" in combined:
                score = 6
            elif "budget" in combined:
                score = 4
            elif "audit" in combined:
                score = 3
            elif "treasurer" in combined or "comptroller" in combined:
                score = 5
            candidates.append((score, full_url, link_text))

    if candidates:
        candidates.sort(key=lambda x: -x[0])
        return candidates[0][1]
    return None


def phase_finance_discovery(seed, state, access_log, dry_run=False,
                            max_entities=None):
    """Phase 2: Find finance/budget landing pages for entities with websites."""
    log("=" * 60)
    log("PHASE 2: Finance Page Discovery")
    log("=" * 60)

    found = 0
    failed = 0
    skipped = 0
    count = 0

    for msa in seed["msas"]:
        msa_slug = make_msa_slug(msa["msa_name"])
        for ent in msa["entities"]:
            if max_entities and count >= max_entities:
                return found, failed, skipped
            count += 1

            entity_key = "%s/%s" % (msa_slug, make_entity_slug(ent["name"], ent["state"]))
            es = get_entity_state(state, entity_key)

            if "finance" in es["phases_completed"]:
                skipped += 1
                continue

            if not es.get("official_website"):
                vlog("skip %s — no website" % entity_key)
                es["phases_completed"].append("finance")
                save_state(state)
                skipped += 1
                continue

            base_url = es["official_website"]
            name = ent["name"]
            log("  [%d] %s, %s -> %s" % (count, name, ent["state"], base_url[:60]))

            if dry_run:
                skipped += 1
                continue

            # Strategy 1: Probe known finance paths
            vlog("trying known finance paths...")
            finance_url = try_known_finance_paths(base_url)
            if finance_url:
                log("    FOUND (path probe): %s" % finance_url)
                es["finance_page"] = finance_url
                es["finance_method"] = "path_probe"
                es["phases_completed"].append("finance")
                log_access_step(access_log, entity_key, "finance",
                                "path_probe", base_url, finance_url)
                save_state(state)
                save_access_log(access_log)
                found += 1
                continue

            # Strategy 2: Sitemap search
            vlog("trying sitemap...")
            finance_url = search_sitemap_for_finance(base_url)
            if finance_url:
                log("    FOUND (sitemap): %s" % finance_url)
                es["finance_page"] = finance_url
                es["finance_method"] = "sitemap"
                es["phases_completed"].append("finance")
                log_access_step(access_log, entity_key, "finance",
                                "sitemap_search", base_url, finance_url)
                save_state(state)
                save_access_log(access_log)
                found += 1
                continue

            # Strategy 3: Homepage link crawl
            vlog("crawling homepage for finance links...")
            finance_url = crawl_homepage_for_finance_links(base_url)
            if finance_url:
                log("    FOUND (homepage link): %s" % finance_url)
                es["finance_page"] = finance_url
                es["finance_method"] = "homepage_link"
                es["phases_completed"].append("finance")
                log_access_step(access_log, entity_key, "finance",
                                "homepage_link", base_url, finance_url)
                save_state(state)
                save_access_log(access_log)
                found += 1
                continue

            # Strategy 4: DuckDuckGo fallback
            domain = extract_domain(base_url)
            query = "site:%s ACFR OR CAFR OR annual financial report" % domain
            vlog("DDG fallback: %s" % query)
            time.sleep(SEARCH_DELAY)
            results = search_duckduckgo(query)
            if results:
                finance_url = results[0][1]
                log("    FOUND (DDG site search): %s" % finance_url)
                es["finance_page"] = finance_url
                es["finance_method"] = "duckduckgo_site"
                es["phases_completed"].append("finance")
                log_access_step(access_log, entity_key, "finance",
                                "duckduckgo_site", query, finance_url)
                save_state(state)
                save_access_log(access_log)
                found += 1
                continue

            # No finance page found
            log("    NOT FOUND")
            es["error_log"].append("finance: no finance page found")
            es["phases_completed"].append("finance")
            log_access_step(access_log, entity_key, "finance",
                            "not_found", base_url, None, status="fail")
            save_state(state)
            save_access_log(access_log)
            failed += 1

    log("\nPhase 2 complete: %d found, %d failed, %d skipped" %
        (found, failed, skipped))
    return found, failed, skipped

# ============================================================================
# Section I: Phase 3 — ACFR Discovery
# ============================================================================

def extract_pdf_links(html, base_url):
    """Extract PDF links from HTML with link text context."""
    pdfs = []
    seen = set()
    for m in re.finditer(
        r'<a\s[^>]*href="([^"]*\.pdf[^"]*)"[^>]*>(.*?)</a>',
        html, re.IGNORECASE | re.DOTALL
    ):
        href = m.group(1)
        full_url = urllib.parse.urljoin(base_url, href)
        normalized = normalize_url(full_url)
        if normalized not in seen:
            seen.add(normalized)
            link_text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
            pdfs.append({"url": full_url, "link_text": link_text})
    return pdfs


def extract_acfr_links(html, base_url):
    """Find PDF links that look like ACFRs. Returns scored list."""
    pdfs = extract_pdf_links(html, base_url)
    acfr_candidates = []

    for pdf in pdfs:
        url = pdf["url"]
        text = pdf["link_text"]
        combined = (url + " " + text).lower()
        score = classify_acfr_confidence(url, text, combined)
        if score > 0.1:
            fy = detect_fiscal_year(url, text)
            acfr_candidates.append({
                "url": url,
                "link_text": text,
                "confidence": score,
                "fiscal_year": fy,
            })

    # Sort by: fiscal year (most recent first), then confidence
    acfr_candidates.sort(key=lambda x: (
        -(x["fiscal_year"] or 0),
        -x["confidence"]
    ))
    return acfr_candidates


def classify_acfr_confidence(url, link_text, combined=None):
    """Score 0.0-1.0 how likely this PDF is an ACFR."""
    if combined is None:
        combined = (url + " " + link_text).lower()
    score = 0.0

    # Strong signals
    if re.search(r'\bacfr\b', combined):
        score += 0.5
    if re.search(r'\bcafr\b', combined):
        score += 0.5
    if re.search(r'annual\s+comprehensive\s+financial\s+report', combined):
        score += 0.5
    if re.search(r'comprehensive\s+annual\s+financial\s+report', combined):
        score += 0.5

    # Medium signals
    if re.search(r'audited?\s+financial', combined):
        score += 0.3
    if re.search(r'annual\s+financial\s+report', combined):
        score += 0.3
    if re.search(r'financial\s+statement', combined):
        score += 0.2
    if re.search(r'independent\s+auditor', combined):
        score += 0.2

    # Weak signals
    if re.search(r'financial\s+report', combined):
        score += 0.15
    if re.search(r'\baudit\b', combined):
        score += 0.1

    # Negative signals — not an ACFR
    if re.search(r'budget|adopted|proposed|recommended|amendment', combined):
        score -= 0.2
    if re.search(r'popular\s+annual|citizen|pafr', combined):
        score -= 0.3  # Popular Annual Financial Report ≠ ACFR
    if re.search(r'single\s+audit|compliance', combined):
        score -= 0.1
    if re.search(r'interim|quarterly|monthly', combined):
        score -= 0.3

    # Bonus for .gov domain
    if is_gov_domain(url):
        score += 0.05

    return max(0.0, min(1.0, score))


def detect_fiscal_year(url, link_text):
    """Extract fiscal year from URL and/or link text. Returns int year or None."""
    combined = url + " " + link_text

    # Try FY patterns
    for m in re.finditer(FISCAL_YEAR_RE, combined):
        for g in m.groups():
            if g and g.isdigit():
                year = int(g)
                if 2015 <= year <= 2027:
                    return year

    # Try bare 4-digit year in URL path
    for m in re.finditer(r'[/._-](20[12]\d)[/._-]', url):
        year = int(m.group(1))
        if 2015 <= year <= 2027:
            return year

    return None


def search_document_center(base_url, entity_name):
    """Search CivicPlus DocumentCenter for ACFR documents."""
    parsed = urllib.parse.urlparse(base_url)
    doc_center_url = "%s://%s/DocumentCenter/Index/" % (parsed.scheme, parsed.netloc)

    RATE_LIMITER.wait(doc_center_url)
    html = fetch_text_bypass(doc_center_url)
    if not html:
        return []

    # Look for finance/ACFR categories
    acfr_links = extract_acfr_links(html, doc_center_url)
    return acfr_links


def detect_opengov_portal(html, base_url):
    """Detect if the page uses OpenGov or ClearGov embeds."""
    if not html:
        return None

    # OpenGov embed pattern
    opengov_m = re.search(r'https?://[^"]*opengov\.com[^"]*', html)
    if opengov_m:
        return opengov_m.group(0)

    # ClearGov embed pattern
    cleargov_m = re.search(r'https?://[^"]*cleargov\.com[^"]*', html)
    if cleargov_m:
        return cleargov_m.group(0)

    return None


def probe_state_aggregator(state_code, city_name):
    """Try to find ACFR via state comptroller/auditor aggregator site."""
    agg_url = STATE_ACFR_AGGREGATORS.get(state_code)
    if not agg_url:
        return None

    # Strategy A: Directly fetch the aggregator page and look for the city
    vlog("checking state aggregator page: %s" % agg_url)
    RATE_LIMITER.wait(agg_url)
    html = fetch_text(agg_url, timeout=20)
    if html:
        city_lower = city_name.lower()
        # Look for PDF links mentioning this city
        for m_link in re.finditer(
            r'<a\s[^>]*href="([^"]*\.pdf[^"]*)"[^>]*>(.*?)</a>',
            html, re.IGNORECASE | re.DOTALL
        ):
            href = m_link.group(1)
            link_text = re.sub(r"<[^>]+>", "", m_link.group(2)).strip()
            combined = (href + " " + link_text).lower()
            if city_lower in combined:
                full_url = urllib.parse.urljoin(agg_url, href)
                conf = classify_acfr_confidence(full_url, link_text)
                if conf > 0.1:
                    fy = detect_fiscal_year(full_url, link_text)
                    return {"url": full_url, "link_text": link_text,
                            "confidence": conf, "fiscal_year": fy,
                            "source": "state_aggregator"}

    # Strategy B: Search the aggregator site via DuckDuckGo (may fail)
    domain = extract_domain(agg_url)
    query = 'site:%s "%s" ACFR OR CAFR OR "annual financial"' % (domain, city_name)
    vlog("state aggregator DDG search: %s" % query)
    time.sleep(SEARCH_DELAY)
    results = search_duckduckgo(query)

    if results:
        for title, result_url in results[:3]:
            if result_url.lower().endswith(".pdf"):
                conf = classify_acfr_confidence(result_url, title)
                if conf > 0.2:
                    fy = detect_fiscal_year(result_url, title)
                    return {"url": result_url, "link_text": title,
                            "confidence": conf, "fiscal_year": fy,
                            "source": "state_aggregator"}

            RATE_LIMITER.wait(result_url)
            rhtml = fetch_text(result_url, timeout=15)
            if rhtml:
                candidates = extract_acfr_links(rhtml, result_url)
                city_candidates = [c for c in candidates
                                   if city_lower in (c["url"] + c["link_text"]).lower()]
                if city_candidates:
                    best = city_candidates[0]
                    best["source"] = "state_aggregator"
                    return best

    return None


def phase_acfr_discovery(seed, state, access_log, dry_run=False,
                         max_entities=None):
    """Phase 3: Find ACFR PDF links for entities with finance pages."""
    log("=" * 60)
    log("PHASE 3: ACFR Discovery")
    log("=" * 60)

    found = 0
    failed = 0
    skipped = 0
    count = 0

    for msa in seed["msas"]:
        msa_slug = make_msa_slug(msa["msa_name"])
        for ent in msa["entities"]:
            if max_entities and count >= max_entities:
                return found, failed, skipped
            count += 1

            entity_key = "%s/%s" % (msa_slug, make_entity_slug(ent["name"], ent["state"]))
            es = get_entity_state(state, entity_key)

            if "acfr" in es["phases_completed"]:
                skipped += 1
                continue

            finance_page = es.get("finance_page")
            website = es.get("official_website")

            if not finance_page and not website:
                vlog("skip %s — no finance page or website" % entity_key)
                es["phases_completed"].append("acfr")
                save_state(state)
                skipped += 1
                continue

            name = ent["name"]
            st = ent["state"]
            log("  [%d] %s, %s" % (count, name, st))

            if dry_run:
                skipped += 1
                continue

            best_candidate = None

            # Strategy 1: Extract ACFR links from finance page
            if finance_page:
                vlog("checking finance page: %s" % finance_page)
                RATE_LIMITER.wait(finance_page)
                html = fetch_text_bypass(finance_page)
                if html:
                    candidates = extract_acfr_links(html, finance_page)
                    if candidates:
                        best_candidate = candidates[0]
                        best_candidate["method"] = "finance_page_extraction"
                        log_access_step(access_log, entity_key, "acfr",
                                        "finance_page_extraction", finance_page,
                                        best_candidate["url"],
                                        "confidence=%.2f fy=%s" % (
                                            best_candidate["confidence"],
                                            best_candidate.get("fiscal_year")))
                    else:
                        # Follow ACFR/financial-report links from the finance page
                        vlog("no direct PDFs, following sub-links...")
                        for m_link in re.finditer(
                            r'<a\s[^>]*href="([^"]*)"[^>]*>(.*?)</a>',
                            html, re.IGNORECASE | re.DOTALL
                        ):
                            href = m_link.group(1)
                            link_text = re.sub(r"<[^>]+>", "", m_link.group(2)).strip().lower()
                            if not ACFR_LINK_TEXT_RE.search(link_text + " " + href):
                                continue
                            sub_url = urllib.parse.urljoin(finance_page, href)
                            if sub_url == finance_page:
                                continue
                            vlog("following ACFR sub-link: %s" % sub_url[:80])
                            RATE_LIMITER.wait(sub_url)
                            sub_html = fetch_text_bypass(sub_url)
                            if sub_html:
                                sub_candidates = extract_acfr_links(sub_html, sub_url)
                                if sub_candidates:
                                    best_candidate = sub_candidates[0]
                                    best_candidate["method"] = "finance_subpage"
                                    log_access_step(access_log, entity_key, "acfr",
                                                    "finance_subpage", sub_url,
                                                    best_candidate["url"])
                                    break

            # Strategy 2: Direct ACFR path probing on the website
            if not best_candidate and website:
                vlog("probing direct ACFR paths...")
                parsed_ws = urllib.parse.urlparse(website)
                base_ws = "%s://%s" % (parsed_ws.scheme, parsed_ws.netloc)
                acfr_paths = [
                    "/acfr", "/ACFR", "/cafr", "/CAFR",
                    "/finance/acfr", "/finance/cafr",
                    "/finance/annual-comprehensive-financial-report",
                    "/finance/comprehensive-annual-financial-report",
                    "/departments/finance/acfr",
                    "/departments/finance/cafr",
                    "/financial-reports/acfr",
                    "/comprehensive-annual-financial-report",
                    "/annual-comprehensive-financial-report",
                    "/government/finance/acfr",
                ]
                for apath in acfr_paths:
                    aurl = base_ws + apath
                    RATE_LIMITER.wait(aurl)
                    code = fetch_head(aurl)
                    if code and 200 <= code < 400:
                        vlog("ACFR path hit: %s" % apath)
                        RATE_LIMITER.wait(aurl)
                        ahtml = fetch_text_bypass(aurl)
                        if ahtml:
                            acandidates = extract_acfr_links(ahtml, aurl)
                            if acandidates:
                                best_candidate = acandidates[0]
                                best_candidate["method"] = "acfr_path_probe"
                                log_access_step(access_log, entity_key, "acfr",
                                                "acfr_path_probe", aurl,
                                                best_candidate["url"])
                                break
                    time.sleep(0.3)

            # Strategy 3: Check website homepage directly
            if not best_candidate and website:
                vlog("checking website homepage: %s" % website)
                RATE_LIMITER.wait(website)
                html = fetch_text_bypass(website)
                if html:
                    candidates = extract_acfr_links(html, website)
                    if candidates:
                        best_candidate = candidates[0]
                        best_candidate["method"] = "homepage_extraction"
                        log_access_step(access_log, entity_key, "acfr",
                                        "homepage_extraction", website,
                                        best_candidate["url"])

            # Strategy 4: DocumentCenter (CivicPlus sites)
            if not best_candidate and website:
                vlog("trying DocumentCenter...")
                candidates = search_document_center(website, name)
                if candidates:
                    best_candidate = candidates[0]
                    best_candidate["method"] = "document_center"
                    log_access_step(access_log, entity_key, "acfr",
                                    "document_center", website,
                                    best_candidate["url"])

            # Strategy 5: DuckDuckGo direct ACFR search
            if not best_candidate:
                query = '"%s" %s ACFR OR CAFR filetype:pdf' % (name, st)
                vlog("DDG ACFR search: %s" % query)
                time.sleep(SEARCH_DELAY)
                results = search_duckduckgo(query)
                for title, result_url in results:
                    if result_url.lower().endswith(".pdf"):
                        conf = classify_acfr_confidence(result_url, title)
                        if conf > 0.2:
                            fy = detect_fiscal_year(result_url, title)
                            best_candidate = {
                                "url": result_url, "link_text": title,
                                "confidence": conf, "fiscal_year": fy,
                                "method": "duckduckgo_pdf"
                            }
                            log_access_step(access_log, entity_key, "acfr",
                                            "duckduckgo_pdf", query,
                                            result_url)
                            break

            # Strategy 6: State aggregator fallback
            if not best_candidate:
                vlog("trying state aggregator for %s..." % st)
                agg_result = probe_state_aggregator(st, name)
                if agg_result:
                    best_candidate = agg_result
                    best_candidate["method"] = "state_aggregator"
                    best_candidate.setdefault("link_text", "")
                    log_access_step(access_log, entity_key, "acfr",
                                    "state_aggregator", st,
                                    agg_result["url"])

            # Record result
            if best_candidate:
                acfr_url = best_candidate["url"]
                log("    FOUND: %s (conf=%.2f, FY=%s, via %s)" % (
                    acfr_url[:80],
                    best_candidate.get("confidence", 0),
                    best_candidate.get("fiscal_year", "?"),
                    best_candidate.get("method", "?")))

                # HEAD request for file size
                RATE_LIMITER.wait(acfr_url)
                size_code, size_headers, _ = fetch_url(acfr_url, method="HEAD", timeout=15)
                file_size = None
                if size_headers:
                    cl = size_headers.get("Content-Length") or size_headers.get("content-length")
                    if cl:
                        try:
                            file_size = int(cl)
                        except ValueError:
                            pass

                es["acfr_url"] = acfr_url
                es["acfr_confidence"] = best_candidate.get("confidence", 0)
                es["acfr_fiscal_year"] = best_candidate.get("fiscal_year")
                es["acfr_file_size"] = file_size
                es["phases_completed"].append("acfr")
                save_state(state)
                save_access_log(access_log)
                found += 1
            else:
                log("    NOT FOUND")
                es["error_log"].append("acfr: no ACFR found")
                es["phases_completed"].append("acfr")
                log_access_step(access_log, entity_key, "acfr",
                                "not_found", name, None, status="fail")
                save_state(state)
                save_access_log(access_log)
                failed += 1

    log("\nPhase 3 complete: %d found, %d failed, %d skipped" %
        (found, failed, skipped))
    return found, failed, skipped

# ============================================================================
# Section J: Phase 4 — Download
# ============================================================================

def phase_download(seed, state, access_log, dry_run=False, max_entities=None):
    """Phase 4: Download discovered ACFR PDFs."""
    log("=" * 60)
    log("PHASE 4: ACFR Download")
    log("=" * 60)

    downloaded = 0
    failed = 0
    skipped = 0
    count = 0

    for msa in seed["msas"]:
        msa_slug = make_msa_slug(msa["msa_name"])
        for ent in msa["entities"]:
            if max_entities and count >= max_entities:
                return downloaded, failed, skipped
            count += 1

            entity_slug = make_entity_slug(ent["name"], ent["state"])
            entity_key = "%s/%s" % (msa_slug, entity_slug)
            es = get_entity_state(state, entity_key)

            if "download" in es["phases_completed"]:
                skipped += 1
                continue

            acfr_url = es.get("acfr_url")
            if not acfr_url:
                es["phases_completed"].append("download")
                save_state(state)
                skipped += 1
                continue

            name = ent["name"]
            log("  [%d] %s, %s -> %s" % (count, name, ent["state"], acfr_url[:60]))

            if dry_run:
                skipped += 1
                continue

            # Check file size limit
            file_size = es.get("acfr_file_size")
            if file_size and file_size > MAX_PDF_SIZE:
                log("    SKIP: file too large (%s)" % fmt_size(file_size))
                es["download_status"] = "skipped_too_large"
                es["error_log"].append("download: file too large (%s)" % fmt_size(file_size))
                es["phases_completed"].append("download")
                log_access_step(access_log, entity_key, "download",
                                "skipped_too_large", acfr_url, None,
                                fmt_size(file_size), status="skip")
                save_state(state)
                save_access_log(access_log)
                skipped += 1
                continue

            # Construct local path
            pdf_dir = os.path.join(CACHE_DIR, msa_slug, entity_slug, "pdfs")
            os.makedirs(pdf_dir, exist_ok=True)

            # Build filename from URL
            url_path = urllib.parse.urlparse(acfr_url).path
            url_filename = os.path.basename(url_path)
            if not url_filename or not url_filename.lower().endswith(".pdf"):
                fy = es.get("acfr_fiscal_year") or "unknown"
                url_filename = "acfr-%s-%s.pdf" % (entity_slug, fy)
            url_filename = sanitize_filename(url_filename)
            local_path = os.path.join(pdf_dir, url_filename)

            # Skip if already downloaded
            if os.path.exists(local_path) and os.path.getsize(local_path) > 0:
                log("    already downloaded: %s" % url_filename)
                es["download_status"] = "complete"
                es["download_path"] = local_path
                es["phases_completed"].append("download")
                save_state(state)
                skipped += 1
                continue

            # Download
            RATE_LIMITER.wait(acfr_url)
            log("    downloading %s..." % url_filename)
            size = download_file(acfr_url, local_path, timeout=DOWNLOAD_TIMEOUT)

            if size:
                log("    OK: %s (%s)" % (url_filename, fmt_size(size)))
                es["download_status"] = "complete"
                es["download_path"] = local_path
                es["acfr_file_size"] = size
                es["phases_completed"].append("download")
                log_access_step(access_log, entity_key, "download",
                                "download_complete", acfr_url, local_path,
                                fmt_size(size))
                save_state(state)
                save_access_log(access_log)
                downloaded += 1
            else:
                log("    FAILED to download")
                es["download_status"] = "failed"
                es["error_log"].append("download: failed to download %s" % acfr_url[:100])
                es["phases_completed"].append("download")
                log_access_step(access_log, entity_key, "download",
                                "download_failed", acfr_url, None,
                                status="fail")
                save_state(state)
                save_access_log(access_log)
                failed += 1

    log("\nPhase 4 complete: %d downloaded, %d failed, %d skipped" %
        (downloaded, failed, skipped))
    return downloaded, failed, skipped

# ============================================================================
# Section K: HTML Diagnostic Report
# ============================================================================

def generate_report(seed, state, access_log):
    """Generate self-contained HTML diagnostic report."""
    log("Generating diagnostic report: %s" % REPORT_FILE)

    entities_data = []
    msa_summary = {}

    for msa in seed["msas"]:
        msa_slug = make_msa_slug(msa["msa_name"])
        msa_name = msa["msa_name"]
        msa_rank = msa["rank"]
        msa_pop = msa["msa_population"]

        if msa_name not in msa_summary:
            msa_summary[msa_name] = {
                "rank": msa_rank, "population": msa_pop,
                "total": 0, "websites": 0, "finance_pages": 0,
                "acfrs_found": 0, "downloaded": 0, "failed": 0,
            }

        for ent in msa["entities"]:
            entity_slug = make_entity_slug(ent["name"], ent["state"])
            entity_key = "%s/%s" % (msa_slug, entity_slug)
            es = state.get("entities", {}).get(entity_key, {})

            status = "pending"
            if es.get("download_status") == "complete":
                status = "downloaded"
            elif es.get("acfr_url"):
                status = "acfr_found"
            elif es.get("finance_page"):
                status = "finance_found"
            elif es.get("official_website"):
                status = "website_found"
            elif "website" in es.get("phases_completed", []):
                status = "no_website"

            ms = msa_summary[msa_name]
            ms["total"] += 1
            if es.get("official_website"):
                ms["websites"] += 1
            if es.get("finance_page"):
                ms["finance_pages"] += 1
            if es.get("acfr_url"):
                ms["acfrs_found"] += 1
            if es.get("download_status") == "complete":
                ms["downloaded"] += 1
            if es.get("download_status") == "failed":
                ms["failed"] += 1

            path_summary = summarize_access_path(access_log, entity_key)
            steps = access_log.get("entities", {}).get(entity_key, [])

            entities_data.append({
                "msa_name": msa_name, "msa_rank": msa_rank,
                "name": ent["name"], "state": ent["state"],
                "entity_type": ent.get("entity_type", ""),
                "population": ent.get("population"),
                "website": es.get("official_website"),
                "website_source": es.get("website_source"),
                "finance_page": es.get("finance_page"),
                "finance_method": es.get("finance_method"),
                "acfr_url": es.get("acfr_url"),
                "acfr_confidence": es.get("acfr_confidence"),
                "fiscal_year": es.get("acfr_fiscal_year"),
                "file_size": es.get("acfr_file_size"),
                "download_status": es.get("download_status"),
                "download_path": es.get("download_path"),
                "status": status,
                "path_summary": path_summary,
                "steps": steps,
                "errors": es.get("error_log", []),
            })

    # Totals
    total_entities = len(entities_data)
    total_websites = sum(1 for e in entities_data if e["website"])
    total_finance = sum(1 for e in entities_data if e["finance_page"])
    total_acfrs = sum(1 for e in entities_data if e["acfr_url"])
    total_downloaded = sum(1 for e in entities_data if e["download_status"] == "complete")
    total_failed_dl = sum(1 for e in entities_data if e["download_status"] == "failed")
    total_no_website = sum(1 for e in entities_data if e["status"] == "no_website")
    total_msas_probed = len(msa_summary)

    success_rate = (total_acfrs / total_entities * 100) if total_entities else 0

    # Status distribution for bar chart
    status_counts = {
        "downloaded": total_downloaded,
        "acfr_found": total_acfrs - total_downloaded,
        "finance_found": total_finance - total_acfrs,
        "website_found": total_websites - total_finance,
        "no_website": total_no_website,
        "pending": total_entities - total_websites - total_no_website,
    }

    # Failure analysis
    failure_modes = {}
    for e in entities_data:
        for err in e.get("errors", []):
            mode = err.split(":")[0] if ":" in err else "unknown"
            failure_modes[mode] = failure_modes.get(mode, 0) + 1

    html = []
    w = html.append

    w("<!DOCTYPE html>")
    w('<html lang="en">')
    w("<head>")
    w('<meta charset="UTF-8">')
    w('<meta name="viewport" content="width=device-width, initial-scale=1.0">')
    w("<title>National ACFR Probe — Diagnostic Report</title>")
    w("<style>")
    w("""
:root {
    --bg: #f8fafc; --card: #ffffff; --border: #e2e8f0;
    --text: #1e293b; --muted: #64748b; --accent: #1e40af;
    --green: #059669; --red: #dc2626; --blue: #3b82f6;
    --amber: #d97706; --purple: #7c3aed;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5; padding: 2rem 1rem;
}
.container { max-width: 1500px; margin: 0 auto; }
h1 { font-size: 1.75rem; color: var(--accent); margin-bottom: 0.25rem; }
h2 { font-size: 1.35rem; color: var(--accent); margin: 2rem 0 1rem;
     padding-bottom: 0.5rem; border-bottom: 2px solid var(--border); }
.subtitle { color: var(--muted); font-size: 0.9rem; margin-bottom: 1.5rem; }
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
         gap: 1rem; margin: 1.5rem 0; }
.stat-card { background: var(--card); border: 1px solid var(--border);
             border-radius: 8px; padding: 1.25rem; text-align: center; }
.stat-card .number { font-size: 1.75rem; font-weight: 700; color: var(--accent); }
.stat-card .label { font-size: 0.75rem; color: var(--muted);
                    text-transform: uppercase; letter-spacing: 0.05em; margin-top: 0.25rem; }
.stat-card.green .number { color: var(--green); }
.stat-card.red .number { color: var(--red); }
table { width: 100%; border-collapse: collapse; background: var(--card);
        border: 1px solid var(--border); border-radius: 8px; overflow: hidden;
        font-size: 0.8rem; margin-bottom: 1.5rem; }
th { background: #f1f5f9; padding: 0.5rem 0.6rem; text-align: left;
     font-weight: 600; border-bottom: 2px solid var(--border);
     position: sticky; top: 0; cursor: pointer; white-space: nowrap; user-select: none; }
th:hover { background: #e2e8f0; }
th.num, td.num { text-align: right; }
td { padding: 0.4rem 0.6rem; border-bottom: 1px solid var(--border); }
tr:hover td { background: #f8fafc; }
.badge { display: inline-block; padding: 0.15rem 0.5rem; border-radius: 10px;
         font-size: 0.7rem; font-weight: 600; }
.badge-green { background: #d1fae5; color: #065f46; }
.badge-blue { background: #dbeafe; color: #1e40af; }
.badge-amber { background: #fef3c7; color: #92400e; }
.badge-red { background: #fee2e2; color: #991b1b; }
.badge-gray { background: #f1f5f9; color: #64748b; }
.badge-purple { background: #ede9fe; color: #5b21b6; }
.bar-chart { display: flex; height: 32px; border-radius: 6px; overflow: hidden;
             margin: 1rem 0; }
.bar-segment { display: flex; align-items: center; justify-content: center;
               font-size: 0.7rem; font-weight: 600; color: white; min-width: 20px; }
.legend { display: flex; flex-wrap: wrap; gap: 1rem; margin: 0.5rem 0 1rem;
          font-size: 0.8rem; color: var(--muted); }
.legend-item { display: flex; align-items: center; gap: 0.3rem; }
.legend-dot { width: 12px; height: 12px; border-radius: 3px; }
details { margin: 0.3rem 0; }
summary { cursor: pointer; color: var(--accent); font-size: 0.8rem; }
.access-step { font-size: 0.75rem; color: var(--muted); padding: 0.1rem 0;
               border-bottom: 1px dashed var(--border); }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
.truncate { max-width: 250px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
footer { margin-top: 3rem; padding-top: 1rem; border-top: 1px solid var(--border);
         color: var(--muted); font-size: 0.8rem; }
@media (max-width: 1200px) { table { font-size: 0.7rem; } td, th { padding: 0.3rem 0.4rem; } }
""")
    w("</style>")
    w("</head>")
    w("<body>")
    w('<div class="container">')

    # Header
    w("<h1>National ACFR Probe &mdash; Diagnostic Report</h1>")
    w('<div class="subtitle">Generated %s &middot; '
      'Top %d US Metro Areas &middot; %d Entities Probed</div>' % (
          datetime.now().strftime("%B %d, %Y"), total_msas_probed, total_entities))

    # Summary cards
    w('<div class="stats">')
    w('<div class="stat-card"><div class="number">%d</div>'
      '<div class="label">MSAs Probed</div></div>' % total_msas_probed)
    w('<div class="stat-card"><div class="number">%d</div>'
      '<div class="label">Entities Probed</div></div>' % total_entities)
    w('<div class="stat-card"><div class="number">%d</div>'
      '<div class="label">Websites Found</div></div>' % total_websites)
    w('<div class="stat-card"><div class="number">%d</div>'
      '<div class="label">Finance Pages</div></div>' % total_finance)
    w('<div class="stat-card green"><div class="number">%d</div>'
      '<div class="label">ACFRs Found</div></div>' % total_acfrs)
    w('<div class="stat-card green"><div class="number">%d</div>'
      '<div class="label">Downloaded</div></div>' % total_downloaded)
    w('<div class="stat-card red"><div class="number">%d</div>'
      '<div class="label">Download Failed</div></div>' % total_failed_dl)
    w('<div class="stat-card"><div class="number">%.0f%%</div>'
      '<div class="label">ACFR Success Rate</div></div>' % success_rate)
    w("</div>")

    # Status bar chart
    colors = {"downloaded": "#059669", "acfr_found": "#3b82f6",
              "finance_found": "#7c3aed", "website_found": "#d97706",
              "no_website": "#dc2626", "pending": "#94a3b8"}
    labels = {"downloaded": "Downloaded", "acfr_found": "ACFR Found",
              "finance_found": "Finance Only", "website_found": "Website Only",
              "no_website": "No Website", "pending": "Pending"}
    w("<h2>Status Distribution</h2>")
    w('<div class="bar-chart">')
    for status_key in ["downloaded", "acfr_found", "finance_found",
                       "website_found", "no_website", "pending"]:
        cnt = status_counts.get(status_key, 0)
        if cnt <= 0:
            continue
        pct = cnt / total_entities * 100 if total_entities else 0
        w('<div class="bar-segment" style="width:%.1f%%;background:%s;" title="%s: %d">%d</div>' % (
            pct, colors[status_key], labels[status_key], cnt, cnt))
    w("</div>")
    w('<div class="legend">')
    for sk in ["downloaded", "acfr_found", "finance_found",
               "website_found", "no_website", "pending"]:
        w('<span class="legend-item"><span class="legend-dot" style="background:%s;"></span>%s (%d)</span>' % (
            colors[sk], labels[sk], status_counts.get(sk, 0)))
    w("</div>")

    # MSA summary table
    w("<h2>MSA Summary</h2>")
    w('<table id="msaTable"><thead><tr>')
    w('<th class="num">Rank</th><th>MSA</th>')
    w('<th class="num">Population</th><th class="num">Entities</th>')
    w('<th class="num">Websites</th><th class="num">Finance</th>')
    w('<th class="num">ACFRs</th><th class="num">Downloaded</th>')
    w('<th class="num">Rate</th>')
    w("</tr></thead><tbody>")
    for msa_name, ms in sorted(msa_summary.items(), key=lambda x: x[1]["rank"]):
        rate = (ms["acfrs_found"] / ms["total"] * 100) if ms["total"] else 0
        w('<tr><td class="num">%d</td><td>%s</td>' % (ms["rank"], h(msa_name)))
        w('<td class="num">%s</td><td class="num">%d</td>' % (fmt_pop(ms["population"]), ms["total"]))
        w('<td class="num">%d</td><td class="num">%d</td>' % (ms["websites"], ms["finance_pages"]))
        w('<td class="num">%d</td><td class="num">%d</td>' % (ms["acfrs_found"], ms["downloaded"]))
        w('<td class="num">%.0f%%</td></tr>' % rate)
    w("</tbody></table>")

    # Entity detail table
    w("<h2>Entity Details</h2>")
    w('<table id="entityTable"><thead><tr>')
    w("<th>MSA</th><th>Entity</th><th>Type</th><th>State</th>")
    w('<th class="num">Pop</th><th>Website</th><th>Finance</th>')
    w("<th>ACFR</th><th>FY</th>")
    w('<th class="num">Size</th><th>Status</th><th>Path</th>')
    w("</tr></thead><tbody>")

    status_badge = {
        "downloaded": "badge-green", "acfr_found": "badge-blue",
        "finance_found": "badge-purple", "website_found": "badge-amber",
        "no_website": "badge-red", "pending": "badge-gray",
    }
    status_label = {
        "downloaded": "Downloaded", "acfr_found": "ACFR Found",
        "finance_found": "Finance", "website_found": "Website",
        "no_website": "No Website", "pending": "Pending",
    }

    for e in entities_data:
        badge_cls = status_badge.get(e["status"], "badge-gray")
        badge_lbl = status_label.get(e["status"], e["status"])
        web_cell = ('<a href="%s" class="truncate" title="%s">%s</a>' % (
            h(e["website"]), h(e["website"]), h(extract_domain(e["website"])))) if e["website"] else '<span class="badge badge-gray">N/A</span>'
        fin_cell = ('<a href="%s" class="truncate" title="%s">%s</a>' % (
            h(e["finance_page"]), h(e["finance_page"]),
            h(e.get("finance_method", "link")))) if e["finance_page"] else "&mdash;"
        acfr_cell = ('<a href="%s" class="truncate" title="%s">PDF</a>' % (
            h(e["acfr_url"]), h(e["acfr_url"]))) if e["acfr_url"] else "&mdash;"
        fy_cell = str(e["fiscal_year"]) if e["fiscal_year"] else "&mdash;"
        size_cell = fmt_size(e["file_size"]) if e["file_size"] else "&mdash;"

        # Access path expandable
        path_cell = ""
        if e["steps"]:
            path_cell = "<details><summary>%s</summary>" % h(e["path_summary"][:60])
            for step in e["steps"]:
                path_cell += '<div class="access-step">%s: %s &rarr; %s %s</div>' % (
                    h(step["action"]), h(step.get("input", "")[:40]),
                    h(step.get("output", "")[:40]),
                    '&#10004;' if step["status"] == "ok" else '&#10008;')
            path_cell += "</details>"
        else:
            path_cell = '<span class="badge badge-gray">none</span>'

        w("<tr>")
        w("<td>%s</td>" % h(e["msa_name"][:30]))
        w("<td><strong>%s</strong></td>" % h(e["name"]))
        w("<td>%s</td>" % h(e["entity_type"]))
        w("<td>%s</td>" % h(e["state"]))
        w('<td class="num">%s</td>' % fmt_pop(e["population"]))
        w("<td>%s</td>" % web_cell)
        w("<td>%s</td>" % fin_cell)
        w("<td>%s</td>" % acfr_cell)
        w("<td>%s</td>" % fy_cell)
        w('<td class="num">%s</td>' % size_cell)
        w('<td><span class="badge %s">%s</span></td>' % (badge_cls, badge_lbl))
        w("<td>%s</td>" % path_cell)
        w("</tr>")

    w("</tbody></table>")

    # Failure analysis
    if failure_modes:
        w("<h2>Failure Analysis</h2>")
        w("<table><thead><tr><th>Failure Mode</th><th class=\"num\">Count</th></tr></thead><tbody>")
        for mode, cnt in sorted(failure_modes.items(), key=lambda x: -x[1]):
            w("<tr><td>%s</td><td class=\"num\">%d</td></tr>" % (h(mode), cnt))
        w("</tbody></table>")

    # JavaScript for sorting
    w("<script>")
    w("""
document.querySelectorAll('th').forEach(th => {
    th.addEventListener('click', () => {
        const table = th.closest('table');
        const tbody = table.querySelector('tbody');
        const rows = Array.from(tbody.querySelectorAll('tr'));
        const idx = Array.from(th.parentNode.children).indexOf(th);
        const isNum = th.classList.contains('num');
        const asc = th.dataset.sort !== 'asc';
        th.parentNode.querySelectorAll('th').forEach(t => delete t.dataset.sort);
        th.dataset.sort = asc ? 'asc' : 'desc';
        rows.sort((a, b) => {
            let va = a.children[idx].getAttribute('data-val') || a.children[idx].textContent.trim();
            let vb = b.children[idx].getAttribute('data-val') || b.children[idx].textContent.trim();
            if (isNum) {
                va = parseFloat(va.replace(/[^0-9.-]/g, '')) || 0;
                vb = parseFloat(vb.replace(/[^0-9.-]/g, '')) || 0;
            }
            if (va < vb) return asc ? -1 : 1;
            if (va > vb) return asc ? 1 : -1;
            return 0;
        });
        rows.forEach(r => tbody.appendChild(r));
    });
});
""")
    w("</script>")

    # Footer
    w('<footer>Generated by probe-national-acfr.py &middot; '
      'WeCanVote Civic Transparency Project &middot; %s</footer>' %
      datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    w("</div></body></html>")

    with open(REPORT_FILE, "w") as f:
        f.write("\n".join(html))
    log("Report written: %s" % REPORT_FILE)

# ============================================================================
# Section L: CLI & Main
# ============================================================================

def main():
    global VERBOSE

    parser = argparse.ArgumentParser(
        description="National ACFR Probe — discover and download ACFRs for top 100 US metro areas",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                          # probe all MSAs
  %(prog)s --msa "Chicago"          # single MSA
  %(prog)s --msa "New York" -v      # verbose, single MSA
  %(prog)s --resume                  # resume interrupted run
  %(prog)s --phase discovery         # website discovery only
  %(prog)s --phase finance           # finance page discovery only
  %(prog)s --phase acfr              # ACFR discovery only
  %(prog)s --phase download          # download only
  %(prog)s --report-only             # regenerate HTML report from state
  %(prog)s --dry-run                 # preview without fetching
  %(prog)s --max-entities 50         # limit scope
""")

    parser.add_argument("--msa", type=str, default=None,
                        help="Filter to a single MSA (partial name match)")
    parser.add_argument("--resume", action="store_true",
                        help="Resume interrupted run (skip completed entities)")
    parser.add_argument("--phase", type=str, default=None,
                        choices=["discovery", "finance", "acfr", "download"],
                        help="Run a single phase only")
    parser.add_argument("--report-only", action="store_true",
                        help="Regenerate HTML report from existing state (no fetching)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview what would be done without fetching")
    parser.add_argument("--max-entities", type=int, default=None,
                        help="Maximum number of entities to process")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Verbose output")

    args = parser.parse_args()
    VERBOSE = args.verbose

    # Load seed data
    if args.msa:
        seed = load_seed_for_msa(args.msa)
        log("Filtered to %d MSA(s) matching '%s'" % (len(seed["msas"]), args.msa))
    else:
        seed = load_seed()
        log("Loaded %d MSAs, %d entities" % (
            len(seed["msas"]),
            sum(len(m["entities"]) for m in seed["msas"])))

    # Load state (always, for resume support)
    state = load_state()
    access_log = load_access_log()

    # Report-only mode
    if args.report_only:
        generate_report(seed, state, access_log)
        return

    # Census lookup for website cross-reference
    census_lookup = load_census_websites()
    log("Census website lookup: %d entries" % len(census_lookup))

    # Determine which phases to run
    phases_to_run = []
    if args.phase:
        phases_to_run = [args.phase]
    else:
        phases_to_run = ["discovery", "finance", "acfr", "download"]

    log("Phases: %s" % ", ".join(phases_to_run))
    if args.dry_run:
        log("DRY RUN — no HTTP requests will be made")
    log("")

    start_time = time.time()

    # Run phases
    if "discovery" in phases_to_run:
        phase_website_discovery(seed, state, access_log, census_lookup,
                                dry_run=args.dry_run,
                                max_entities=args.max_entities)
        log("")

    if "finance" in phases_to_run:
        phase_finance_discovery(seed, state, access_log,
                                dry_run=args.dry_run,
                                max_entities=args.max_entities)
        log("")

    if "acfr" in phases_to_run:
        phase_acfr_discovery(seed, state, access_log,
                             dry_run=args.dry_run,
                             max_entities=args.max_entities)
        log("")

    if "download" in phases_to_run:
        phase_download(seed, state, access_log,
                       dry_run=args.dry_run,
                       max_entities=args.max_entities)
        log("")

    # Always generate report at end
    generate_report(seed, state, access_log)

    elapsed = time.time() - start_time
    hours = int(elapsed // 3600)
    mins = int((elapsed % 3600) // 60)
    secs = int(elapsed % 60)
    log("\nComplete. Elapsed: %dh %dm %ds" % (hours, mins, secs))

    # Summary
    total = len(state.get("entities", {}))
    with_acfr = sum(1 for e in state.get("entities", {}).values() if e.get("acfr_url"))
    downloaded = sum(1 for e in state.get("entities", {}).values()
                     if e.get("download_status") == "complete")
    log("Entities: %d | ACFRs found: %d | Downloaded: %d" % (total, with_acfr, downloaded))


if __name__ == "__main__":
    main()
