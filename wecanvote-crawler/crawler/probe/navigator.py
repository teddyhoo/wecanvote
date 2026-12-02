"""MeetingNavigator — meeting-centric page traversal.

For each governing body, enumerates meetings and their agenda items via
platform-specific APIs or generic HTML scraping.  Also provides
``probe_url_relevance_score()`` that wraps the existing scorer with
vocabulary-derived boosts.
"""
from __future__ import annotations

import logging
import re
import urllib.parse
from typing import Any, Optional, TYPE_CHECKING

from crawler.analysis.relevance import url_relevance_score
from crawler.analysis.html_extract import extract_links, extract_pdf_links
from crawler.probe.vocabulary import VocabularyStore

if TYPE_CHECKING:
    from crawler.fetching.http_client import TieredHttpClient

log = logging.getLogger(__name__)


# ── Vocabulary-augmented URL scoring ────────────────────────────────────────

def probe_url_relevance_score(
    url: str,
    vocab: Optional[VocabularyStore] = None,
) -> tuple[int, int]:
    """Wrap ``url_relevance_score()`` with vocabulary-derived boosts.

    Patterns seen 10+ times across entities get +2 bonus, 5+ get +1.
    """
    score, bonus = url_relevance_score(url)
    if vocab:
        bonus += vocab.url_pattern_boost(url)
    return (score, bonus)


# ── Navigator ───────────────────────────────────────────────────────────────

class MeetingNavigator:
    """Enumerate meetings and agenda items for governing bodies."""

    def __init__(
        self,
        http_client: "TieredHttpClient",
        vocab: VocabularyStore,
        *,
        max_meetings: int = 200,
        max_pages_per_body: int = 20,
        max_items_per_meeting: int = 0,
        skip_attachments: bool = False,
        start_date: str = "",
    ):
        self.http = http_client
        self.vocab = vocab
        self.max_meetings = max_meetings
        self.max_pages_per_body = max_pages_per_body
        self.max_items_per_meeting = max_items_per_meeting  # 0 = unlimited
        self.skip_attachments = skip_attachments
        self.start_date = start_date
        # Cache matter attachments to avoid duplicate fetches across meetings
        self._attachment_cache: dict[str, list[str]] = {}

    def navigate(
        self,
        bodies: list[dict[str, Any]],
        platforms: list[str],
        legistar_client: str = "",
    ) -> dict[str, list[dict[str, Any]]]:
        """Navigate meetings for all bodies.

        Returns::

            {
                "City Council": [
                    {
                        "date": "2024-01-15",
                        "title": "Regular Meeting",
                        "url": "https://...",
                        "has_agenda": True,
                        "has_minutes": False,
                        "attachments_discovered": 5,
                        "agenda_items": [...]
                    },
                    ...
                ],
            }
        """
        result: dict[str, list[dict[str, Any]]] = {}
        self._attachment_cache.clear()

        for body in bodies:
            name = body["name"]
            log.info("Navigating meetings for: %s", name)

            meetings: list[dict[str, Any]] = []

            if "Legistar" in platforms and legistar_client and body.get("platform_id"):
                meetings = self._navigate_legistar(
                    legistar_client, body["platform_id"]
                )
            elif "CivicClerk" in platforms and body.get("platform_id"):
                meetings = self._navigate_civicclerk(
                    body["meeting_page_url"], body["platform_id"]
                )
            else:
                meetings = self._navigate_generic(
                    body["meeting_page_url"],
                    body["name"],
                )

            result[name] = meetings[:self.max_meetings]
            log.info("  %s: %d meetings found", name, len(result[name]))

        return result

    # ── Legistar ────────────────────────────────────────────────────────

    def _navigate_legistar(
        self,
        client: str,
        body_id: str,
    ) -> list[dict[str, Any]]:
        """Enumerate meetings via Legistar Events API."""
        api_base = f"https://webapi.legistar.com/v1/{client}"
        meetings: list[dict[str, Any]] = []

        # Fetch events for this body
        params: dict[str, Any] = {
            "$filter": f"EventBodyId eq {body_id}",
            "$orderby": "EventDate desc",
            "$top": min(self.max_meetings, 500),
        }
        if self.start_date:
            params["$filter"] += f" and EventDate ge datetime'{self.start_date}'"

        try:
            resp = self.http.get(f"{api_base}/Events", params=params, timeout=30)
            if resp.status_code != 200:
                return []
            events = resp.json()
        except Exception as exc:
            log.debug("Legistar Events failed: %s", exc)
            return []

        for event in events:
            event_id = event.get("EventId")
            date = (event.get("EventDate") or "")[:10]
            title = event.get("EventBodyName", "") or event.get("EventComment", "")

            meeting: dict[str, Any] = {
                "date": date,
                "title": title,
                "url": f"https://{client}.legistar.com/MeetingDetail.aspx?ID={event_id}",
                "has_agenda": bool(event.get("EventAgendaFile")),
                "has_minutes": bool(event.get("EventMinutesFile")),
                "attachments_discovered": 0,
                "agenda_items": [],
            }

            # Count attachments from agenda/minutes files
            if event.get("EventAgendaFile"):
                meeting["attachments_discovered"] += 1
            if event.get("EventMinutesFile"):
                meeting["attachments_discovered"] += 1

            # Fetch agenda items for this event
            agenda_items = self._fetch_legistar_items(api_base, event_id)
            meeting["agenda_items"] = agenda_items
            meeting["attachments_discovered"] += sum(
                item.get("attachment_count", 0) for item in agenda_items
            )

            meetings.append(meeting)

        return meetings

    def _fetch_legistar_items(
        self,
        api_base: str,
        event_id: int | str,
    ) -> list[dict[str, Any]]:
        """Fetch agenda items for a Legistar event."""
        try:
            resp = self.http.get(
                f"{api_base}/Events/{event_id}/EventItems",
                params={"AgendaNote": 1, "MinutesNote": 1},
                timeout=20,
            )
            if resp.status_code != 200:
                return []
            raw_items = resp.json()
        except Exception:
            return []

        # Apply item cap if configured
        if self.max_items_per_meeting > 0:
            raw_items = raw_items[:self.max_items_per_meeting]

        items = []
        for ri in raw_items:
            matter_id = ri.get("EventItemMatterId")
            item: dict[str, Any] = {
                "title": ri.get("EventItemTitle", ""),
                "matter_id": str(matter_id) if matter_id else "",
                "matter_type": ri.get("EventItemMatterType", ""),
                "action_text": ri.get("EventItemActionText", ""),
                "attachment_count": 0,
                "attachment_urls": [],
            }

            # Fetch matter attachments if available (unless skipped)
            if matter_id and not self.skip_attachments:
                cache_key = f"{api_base}:{matter_id}"
                if cache_key in self._attachment_cache:
                    attachments = self._attachment_cache[cache_key]
                else:
                    attachments = self._fetch_legistar_attachments(api_base, matter_id)
                    self._attachment_cache[cache_key] = attachments
                item["attachment_count"] = len(attachments)
                item["attachment_urls"] = attachments

            items.append(item)

        return items

    def _fetch_legistar_attachments(
        self,
        api_base: str,
        matter_id: int | str,
    ) -> list[str]:
        """Fetch attachment URLs for a Legistar matter."""
        try:
            resp = self.http.get(
                f"{api_base}/Matters/{matter_id}/Attachments",
                timeout=15,
            )
            if resp.status_code != 200:
                return []
            attachments = resp.json()
            return [
                a["MatterAttachmentHyperlink"]
                for a in attachments
                if a.get("MatterAttachmentHyperlink")
            ]
        except Exception:
            return []

    # ── CivicClerk ──────────────────────────────────────────────────────

    def _navigate_civicclerk(
        self,
        base_url: str,
        meeting_type_id: str,
    ) -> list[dict[str, Any]]:
        """Enumerate meetings via CivicClerk API."""
        domain = urllib.parse.urlparse(base_url).netloc
        api_url = f"https://{domain}/api/v1/Events"
        params: dict[str, Any] = {
            "MeetingTypeId": meeting_type_id,
            "$orderby": "EventDate desc",
            "$top": min(self.max_meetings, 200),
        }

        try:
            resp = self.http.get(api_url, params=params, timeout=30)
            if resp.status_code != 200:
                return []
            events = resp.json()
        except Exception:
            return []

        meetings: list[dict[str, Any]] = []
        for event in (events if isinstance(events, list) else []):
            meetings.append({
                "date": (event.get("EventDate") or event.get("Date") or "")[:10],
                "title": event.get("Title") or event.get("Name") or "",
                "url": base_url,
                "has_agenda": bool(event.get("AgendaUrl") or event.get("HasAgenda")),
                "has_minutes": bool(event.get("MinutesUrl") or event.get("HasMinutes")),
                "attachments_discovered": len(event.get("Attachments", [])),
                "agenda_items": [],
            })
        return meetings

    # ── Generic HTML scraping ───────────────────────────────────────────

    def _navigate_generic(
        self,
        meeting_page_url: str,
        body_name: str,
    ) -> list[dict[str, Any]]:
        """Scrape meeting information from generic HTML pages.

        Looks for:
          - Links with date patterns in text or href
          - PDF links for agendas/minutes
          - CivicEngage AgendaCenter patterns
        """
        meetings: list[dict[str, Any]] = []
        pages_visited = 0

        urls_to_visit = [meeting_page_url]
        visited: set[str] = set()

        while urls_to_visit and pages_visited < self.max_pages_per_body:
            url = urls_to_visit.pop(0)
            if url in visited:
                continue

            # Skip URLs that are obviously binary downloads or document files
            url_lower = url.lower()
            if any(url_lower.endswith(ext) for ext in (
                ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
                ".zip", ".gz", ".tar", ".mp3", ".mp4", ".wav", ".avi",
                ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff",
            )):
                continue
            # Skip known document-serving URL patterns (no file extension)
            if any(pat in url_lower for pat in (
                "/agendacenter/viewfile/",
                "/archivecenter/viewfile/",
                "/documentcenter/view/",
            )):
                continue

            visited.add(url)
            pages_visited += 1

            try:
                resp = self.http.get(url, timeout=30)
                if resp.status_code != 200:
                    continue
                # Skip non-HTML responses (avoid parsing 28MB+ PDFs)
                ctype = resp.headers.get("content-type", "") if hasattr(resp.headers, "get") else ""
                if ctype and "text/html" not in ctype and "text/xml" not in ctype:
                    log.debug("Skipping non-HTML response (%s): %s", ctype.split(";")[0], url)
                    continue
                html = resp.text
            except Exception:
                continue

            # Extract meeting-like links
            page_meetings = self._extract_meetings_from_html(html, url, body_name)
            meetings.extend(page_meetings)

            # Look for pagination / archive links
            if pages_visited < self.max_pages_per_body:
                all_links = extract_links(html, url)
                for link in all_links:
                    if link in visited:
                        continue
                    link_lower = link.lower()
                    # Skip document-serving URLs (not navigable pages)
                    if any(pat in link_lower for pat in (
                        "/viewfile/", "/documentcenter/view/",
                        "/previousversions/",
                    )):
                        continue
                    # Follow links that look like meeting archives or pagination
                    if any(kw in link_lower for kw in [
                        "page=", "year=", "archive", "previous",
                        "agendacenter", "minutestraq",
                    ]):
                        score, bonus = probe_url_relevance_score(link, self.vocab)
                        if score > 0 or bonus > 0:
                            urls_to_visit.append(link)

        return meetings

    def _extract_meetings_from_html(
        self,
        html: str,
        page_url: str,
        body_name: str,
    ) -> list[dict[str, Any]]:
        """Extract individual meeting entries from an HTML page."""
        from bs4 import BeautifulSoup

        meetings: list[dict[str, Any]] = []
        soup = BeautifulSoup(html, "html.parser")

        # Pattern: date strings in link text or nearby text
        date_pattern = re.compile(
            r"(?:january|february|march|april|may|june|july|august|"
            r"september|october|november|december)\s+\d{1,2},?\s+\d{4}|"
            r"\d{1,2}/\d{1,2}/\d{4}|"
            r"\d{4}-\d{2}-\d{2}",
            re.IGNORECASE,
        )

        # Look for rows/blocks that contain meeting information
        # Common patterns: table rows, list items, divs with meeting class
        meeting_containers = (
            soup.find_all("tr")
            + soup.find_all("li")
            + soup.find_all("div", class_=re.compile(r"meeting|agenda|event", re.I))
        )

        seen_dates: set[str] = set()

        for container in meeting_containers:
            text = container.get_text(separator=" ", strip=True)
            if len(text) < 10 or len(text) > 1000:
                continue

            date_match = date_pattern.search(text)
            if not date_match:
                continue

            date_str = date_match.group(0)
            if date_str in seen_dates:
                continue
            seen_dates.add(date_str)

            # Find links within this container
            links = container.find_all("a", href=True)
            has_agenda = False
            has_minutes = False
            attachment_urls: list[str] = []

            for a in links:
                href = urllib.parse.urljoin(page_url, a["href"])
                link_text = a.get_text(strip=True).lower()
                href_lower = href.lower()

                if "agenda" in link_text or "agenda" in href_lower:
                    has_agenda = True
                if "minute" in link_text or "minute" in href_lower:
                    has_minutes = True

                # Capture document URLs: explicit PDFs + AgendaCenter ViewFile
                is_doc = (
                    href_lower.endswith(".pdf")
                    or "/agendacenter/viewfile/" in href_lower
                    or "/viewfile/" in href_lower and "agenda" in href_lower
                )
                if is_doc:
                    attachment_urls.append(href)

            meetings.append({
                "date": date_str,
                "title": f"{body_name} Meeting",
                "url": page_url,
                "has_agenda": has_agenda,
                "has_minutes": has_minutes,
                "attachments_discovered": len(attachment_urls),
                "agenda_items": [
                    {
                        "title": "",
                        "matter_id": "",
                        "matter_type": "",
                        "action_text": "",
                        "attachment_count": len(attachment_urls),
                        "attachment_urls": attachment_urls,
                    }
                ] if attachment_urls else [],
            })

        return meetings
