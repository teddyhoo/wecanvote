"""CMS platform detection from HTML content.

Extracted from crawl-results/analyze.py with additional platforms
discovered during agent-based crawling.
"""
from __future__ import annotations
import re
from typing import Optional


def detect_cms(html: str, url: str = "") -> Optional[str]:
    """Detect the CMS platform from HTML content and URL.

    Returns a string identifying the CMS, or None if unknown.
    """
    html_lower = html.lower()

    # Check meta generator tag first (most reliable)
    gen = re.search(
        r'<meta[^>]*name=["\']generator["\'][^>]*content=["\']([^"\']+)["\']',
        html, re.I,
    )
    if not gen:
        gen = re.search(
            r'<meta[^>]*content=["\']([^"\']+)["\'][^>]*name=["\']generator["\']',
            html, re.I,
        )
    if gen:
        g = gen.group(1)
        gl = g.lower()
        if "drupal" in gl:
            return f"Drupal ({g})"
        if "wordpress" in gl:
            return f"WordPress ({g})"
        if "joomla" in gl:
            return f"Joomla ({g})"
        if "civicplus" in gl:
            return f"CivicPlus ({g})"
        if "typo3" in gl:
            return f"TYPO3 ({g})"
        if "kentico" in gl:
            return f"Kentico ({g})"
        if "hubspot" in gl:
            return f"HubSpot ({g})"
        return g

    url_lower = url.lower() if url else ""

    # --- Pattern-based detection (ordered by prevalence) ---

    # WordPress
    if "wp-content" in html_lower or "wp-includes" in html_lower:
        return "WordPress"

    # Drupal
    if "drupal" in html_lower and (
        "drupal-settings" in html_lower or "/sites/default/files" in html_lower
    ):
        return "Drupal"

    # CivicPlus
    if "civicplus" in html_lower or "civiccms" in html_lower:
        return "CivicPlus"

    # Granicus CivicEngage
    if "granicus" in html_lower and "civicengage" in html_lower:
        return "Granicus CivicEngage"

    # Squarespace
    if "squarespace" in html_lower:
        return "Squarespace"

    # Wix
    if "wix.com" in html_lower:
        return "Wix"

    # Weebly
    if "weebly" in html_lower:
        return "Weebly"

    # GoDaddy Website Builder
    if "godaddy" in html_lower and "website-builder" in html_lower:
        return "GoDaddy Website Builder"

    # Joomla
    if "/templates/" in html_lower and "joomla" in html_lower:
        return "Joomla"

    # Finalsite (school districts)
    if "finalsite" in html_lower:
        return "Finalsite"

    # Blackbaud
    if "blackbaud" in html_lower:
        return "Blackbaud"

    # GovOffice
    if "govoffice" in html_lower or "govoffice" in url_lower:
        return "GovOffice"

    # Revize / RevizeGov
    if "municipalonlinepayments" in html_lower or "revize" in html_lower:
        return "Revize"

    # CivicCMS
    if "civic-cms" in html_lower:
        return "CivicCMS"

    # CMS Made Simple
    if "cmsmadesimple" in html_lower:
        return "CMS Made Simple"

    # Virtual Towns & Schools
    if "virtual-towns" in html_lower or "vt-s.net" in html_lower:
        return "Virtual Towns & Schools"

    # Sitecore
    if "/sitecore/" in html_lower:
        return "Sitecore"

    # Kentico (pattern)
    if "kentico" in html_lower:
        return "Kentico"

    # TYPO3 (pattern)
    if "typo3" in html_lower:
        return "TYPO3"

    # HubSpot (pattern)
    if "hubspot" in html_lower:
        return "HubSpot"

    # Webflow
    if "webflow" in html_lower or "webflow.io" in html_lower:
        return "Webflow"

    # Duda
    if "duda" in html_lower and ("duda.co" in html_lower or "dudaone" in html_lower):
        return "Duda"

    # MunicipalCMS
    if "municipalcms" in html_lower:
        return "MunicipalCMS"

    # SchoolPointe
    if "schoolpointe" in html_lower or "schoolpointe" in url_lower:
        return "SchoolPointe"

    # --- Platforms discovered in agent crawls ---

    # EvoGov
    if "evogov" in html_lower:
        return "EvoGov"

    # Apptegy (Thrillshare)
    if "apptegy" in html_lower or "thrillshare" in html_lower:
        return "Apptegy"

    # OpenCities
    if "opencities" in html_lower:
        return "OpenCities"

    # DotNetNuke (DNN)
    if "dnn" in html_lower and ("dnnmodule" in html_lower or "/desktopmodules/" in html_lower):
        return "DotNetNuke"

    # SOCS
    if "socs" in html_lower and "school" in html_lower:
        return "SOCS"

    # Rural Water Inc
    if "ruralwater" in html_lower:
        return "Rural Water Inc"

    # Next.js (common for modern rebuilds)
    if "__next" in html_lower or "_next/static" in html_lower:
        return "Next.js"

    return None
