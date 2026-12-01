"""DeepCrawlProbe — 7-phase orchestrator.

Runs the meeting-centric probe pipeline for each entity:
  1. HOMEPAGE  — site structure analysis
  2. BODIES   — governing body enumeration
  3. MEETINGS — meeting page navigation
  4. INVENTORY — document discovery
  5. CLASSIFY — document classification (integrated into inventory)
  6. DOWNLOAD — priority document retrieval (optional)
  7. REPORT   — generate output + update vocabulary
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from crawler.config import CrawlConfig
from crawler.data.entity import EntityTarget
from crawler.fetching.http_client import TieredHttpClient
from crawler.fetching.rate_limiter import PerDomainRateLimiter
from crawler.fetching.request_logger import RequestLogger
from crawler.fetching.downloader import download_file
from crawler.analysis.html_extract import extract_title, extract_visible_text
from crawler.analysis.platform_detect import detect_third_party
from crawler.analysis.cms_detect import detect_cms
from crawler.adapters import auto_detect_platforms
from crawler.adapters.legistar import LegistarAdapter
from crawler.probe import ProbePhase
from crawler.probe.vocabulary import VocabularyStore
from crawler.probe.link_text_extractor import (
    extract_nav_links,
    filter_meeting_links,
    filter_budget_links,
)
from crawler.probe.body_enumerator import GoverningBodyEnumerator
from crawler.probe.navigator import MeetingNavigator
from crawler.probe.document_inventory import DocumentInventory
from crawler.probe.probe_state import ProbeStateManager
from crawler.probe.probe_report import ProbeReportWriter
from crawler.probe.enhanced_crawler import (
    EnhancedCrawler,
    load_entity_overrides,
    apply_entity_override,
)

log = logging.getLogger(__name__)


# ── ProbeConfig ─────────────────────────────────────────────────────────────

@dataclass
class ProbeConfig:
    """Configuration for a probe run, wrapping CrawlConfig."""

    crawl_config: CrawlConfig

    # Probe-specific overrides
    max_meetings: int = 200
    max_bodies: int = 50
    max_pages_per_body: int = 20
    max_items_per_meeting: int = 0  # 0 = unlimited
    skip_attachments: bool = False
    start_date: str = ""
    body_types: list[str] = field(default_factory=list)
    download: bool = False
    run_id: str = "probe-default"

    @property
    def output_dir(self) -> Path:
        return self.crawl_config.output_dir

    @property
    def state_dir(self) -> Path:
        return self.crawl_config.state_dir

    @property
    def cache_dir(self) -> Path:
        return self.crawl_config.cache_dir


# ── DeepCrawlProbe ──────────────────────────────────────────────────────────

class DeepCrawlProbe:
    """7-phase meeting-centric probe pipeline."""

    def __init__(self, config: ProbeConfig):
        self.config = config
        self.vocab = VocabularyStore(config.state_dir)
        self.state = ProbeStateManager(config.state_dir, run_id=config.run_id)
        self.report_writer = ProbeReportWriter(config.output_dir)

        # HTTP infrastructure
        self._rate_limiter = PerDomainRateLimiter(
            rpm=config.crawl_config.per_domain_rpm,
            default_delay=config.crawl_config.fetch_delay,
        )
        self._request_logger: Optional[RequestLogger] = None
        log_path = config.output_dir / "probe-requests.jsonl"
        try:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            self._request_logger = RequestLogger(output_file=log_path)
        except Exception:
            pass

        self._http_client: Optional[TieredHttpClient] = None

        # Load entity overrides
        overrides_dir = config.crawl_config.entity_configs_dir / "overrides"
        self._entity_overrides = load_entity_overrides(overrides_dir)

    def _get_http_client(self, entity_name: str = "") -> TieredHttpClient:
        """Get or create the HTTP client."""
        if self._http_client is None:
            self._http_client = TieredHttpClient(
                request_logger=self._request_logger,
                rate_limiter=self._rate_limiter,
                entity=entity_name,
                max_tier=self.config.crawl_config.max_tier,
                phase="probe",
                user_agent=self.config.crawl_config.user_agent,
            )
        else:
            self._http_client.set_entity(entity_name)
        return self._http_client

    def close(self) -> None:
        """Clean up resources."""
        if self._http_client:
            self._http_client.close()
            self._http_client = None
        if self._request_logger:
            self._request_logger.close()
            self._request_logger = None

    # ── Main entry point ────────────────────────────────────────────────

    def probe_entities(self, entities: list[EntityTarget]) -> list[dict[str, Any]]:
        """Run the probe pipeline on all entities.

        Returns list of per-entity result summaries.
        """
        results: list[dict[str, Any]] = []

        for i, entity in enumerate(entities, 1):
            log.info(
                "[%d/%d] Probing: %s (%s)",
                i, len(entities), entity.name, entity.state_code,
            )

            if not entity.has_web:
                log.warning("  Skipping %s — no web address", entity.name)
                self.state.set_skip(entity.census_id, "no_web_address")
                continue

            if self.config.crawl_config.resume and self.state.is_entity_complete(
                entity.census_id
            ):
                log.info("  Skipping %s — already complete", entity.name)
                continue

            if self.state.should_skip(entity.census_id):
                log.info("  Skipping %s — marked skip", entity.name)
                continue

            try:
                result = self._probe_one(entity)
                results.append(result)
            except Exception as exc:
                log.error("  Failed to probe %s: %s", entity.name, exc, exc_info=True)
                results.append({
                    "entity": entity.name,
                    "census_id": entity.census_id,
                    "success": False,
                    "error": str(exc),
                })

        # Write summary
        self.report_writer.write_summary_report(
            vocabulary_stats=self.vocab.stats(),
        )

        return results

    def _probe_one(self, entity: EntityTarget) -> dict[str, Any]:
        """Run all 7 phases on a single entity."""
        http = self._get_http_client(entity.name)
        census_id = entity.census_id
        url = entity.web_address

        # Phase 1: HOMEPAGE
        homepage_data = self._phase_homepage(entity, http, url)
        self.state.store_probe_data(census_id, "homepage", homepage_data)
        self.state.mark_phase_complete(census_id, ProbePhase.HOMEPAGE)

        # Phase 2: BODIES
        bodies = self._phase_bodies(entity, http, homepage_data)
        self.state.store_bodies(census_id, bodies)
        self.state.mark_phase_complete(census_id, ProbePhase.BODIES)

        # Phase 3: MEETINGS
        meetings = self._phase_meetings(entity, http, bodies, homepage_data)
        self.state.store_meetings(census_id, meetings)
        self.state.mark_phase_complete(census_id, ProbePhase.MEETINGS)

        # Phase 4 + 5: INVENTORY + CLASSIFY (classification is inline)
        documents = self._phase_inventory(entity, http, meetings, homepage_data)
        self.state.store_document_inventory(census_id, documents)
        self.state.mark_phase_complete(census_id, ProbePhase.INVENTORY)
        self.state.mark_phase_complete(census_id, ProbePhase.CLASSIFY)

        # Phase 6: DOWNLOAD (optional)
        if self.config.download:
            self._phase_download(entity, documents)
            self.state.mark_phase_complete(census_id, ProbePhase.DOWNLOAD)

        # Phase 7: REPORT + vocabulary learning
        vocab_contributions = self._phase_report(
            entity, homepage_data, bodies, meetings, documents,
        )
        self.state.mark_phase_complete(census_id, ProbePhase.REPORT)

        return {
            "entity": entity.name,
            "census_id": census_id,
            "success": True,
            "bodies_found": len(bodies),
            "meetings_found": sum(len(m) for m in meetings.values()),
            "documents_found": len(documents),
            "vocabulary_contributions": vocab_contributions,
        }

    # ── Phase 1: HOMEPAGE ───────────────────────────────────────────────

    def _phase_homepage(
        self,
        entity: EntityTarget,
        http: TieredHttpClient,
        url: str,
    ) -> dict[str, Any]:
        """Analyse the homepage for site structure."""
        log.info("  Phase 1: HOMEPAGE — %s", url)
        http.set_phase("homepage")

        try:
            resp = http.get(url, timeout=self.config.crawl_config.request_timeout)
            html = resp.text
        except Exception as exc:
            log.warning("  Homepage fetch failed: %s", exc)
            html = ""

        if not html:
            return {
                "html": "",
                "platforms_detected": [],
                "cms": None,
                "nav_links": [],
                "meeting_section_urls": [],
                "budget_section_urls": [],
            }

        # Detect platforms and CMS
        platform_names = detect_third_party(html)
        cms = detect_cms(html, url)
        adapter_classes = auto_detect_platforms(html, url)
        for ac in adapter_classes:
            if ac.name not in platform_names:
                platform_names.append(ac.name)

        # Extract nav links with DOM context
        nav_links = extract_nav_links(html, url)

        # Filter for meeting and budget links
        meeting_links = filter_meeting_links(nav_links, vocabulary=self.vocab)
        budget_links = filter_budget_links(nav_links, vocabulary=self.vocab)

        meeting_urls = [l["href"] for l in meeting_links]
        budget_urls = [l["href"] for l in budget_links]

        log.info(
            "  Detected platforms: %s | CMS: %s | Meeting URLs: %d | Budget URLs: %d",
            platform_names, cms, len(meeting_urls), len(budget_urls),
        )

        # Detect Legistar client slug
        legistar_client = ""
        if "Legistar" in platform_names or "legistar" in platform_names:
            legistar_client = LegistarAdapter._find_client_slug(html)
            if legistar_client:
                self.vocab.learn_platform_slug("legistar", entity.slug, legistar_client)
                log.info("  Legistar client: %s", legistar_client)

        result = {
            "html": html,
            "platforms_detected": platform_names,
            "cms": cms,
            "nav_links": nav_links,
            "meeting_section_urls": meeting_urls,
            "budget_section_urls": budget_urls,
            "legistar_client": legistar_client,
        }

        # Apply entity overrides if available
        override = self._entity_overrides.get(entity.name)
        if override:
            result = apply_entity_override(result, override, entity.name)

        # Run enhanced discovery if standard detection found nothing
        if not result["meeting_section_urls"] and not result["budget_section_urls"]:
            log.info("  Running enhanced crawl strategies for %s", entity.name)
            enhanced = EnhancedCrawler(http, request_timeout=self.config.crawl_config.request_timeout)
            discovery = enhanced.discover(
                url, nav_links, cms=cms,
            )
            if discovery["meeting_urls"]:
                result["meeting_section_urls"].extend(discovery["meeting_urls"])
                log.info("  Enhanced: found %d meeting URLs", len(discovery["meeting_urls"]))
            if discovery["budget_urls"]:
                result["budget_section_urls"].extend(discovery["budget_urls"])
                log.info("  Enhanced: found %d budget URLs", len(discovery["budget_urls"]))
            result["enhanced_discovery"] = discovery

        return result

    # ── Phase 2: BODIES ─────────────────────────────────────────────────

    def _phase_bodies(
        self,
        entity: EntityTarget,
        http: TieredHttpClient,
        homepage_data: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Enumerate governing bodies."""
        log.info("  Phase 2: BODIES")
        http.set_phase("bodies")

        enumerator = GoverningBodyEnumerator(
            http, self.vocab, max_bodies=self.config.max_bodies,
        )

        bodies = enumerator.enumerate(
            platforms=homepage_data.get("platforms_detected", []),
            legistar_client=homepage_data.get("legistar_client", ""),
            meeting_section_urls=homepage_data.get("meeting_section_urls"),
            homepage_html=homepage_data.get("html", ""),
            homepage_url=entity.web_address,
        )

        # Filter by body type if specified
        if self.config.body_types:
            bodies = [
                b for b in bodies
                if b.get("type") in self.config.body_types
            ]

        log.info("  Found %d governing bodies", len(bodies))
        for b in bodies:
            log.info("    - %s (%s)%s", b["name"], b["type"],
                     " [PRIMARY]" if b.get("is_primary") else "")
        return bodies

    # ── Phase 3: MEETINGS ───────────────────────────────────────────────

    def _phase_meetings(
        self,
        entity: EntityTarget,
        http: TieredHttpClient,
        bodies: list[dict[str, Any]],
        homepage_data: dict[str, Any],
    ) -> dict[str, list[dict[str, Any]]]:
        """Navigate meetings for each body."""
        log.info("  Phase 3: MEETINGS")
        http.set_phase("meetings")

        navigator = MeetingNavigator(
            http,
            self.vocab,
            max_meetings=self.config.max_meetings,
            max_pages_per_body=self.config.max_pages_per_body,
            max_items_per_meeting=self.config.max_items_per_meeting,
            skip_attachments=self.config.skip_attachments,
            start_date=self.config.start_date,
        )

        meetings = navigator.navigate(
            bodies,
            platforms=homepage_data.get("platforms_detected", []),
            legistar_client=homepage_data.get("legistar_client", ""),
        )

        total = sum(len(m) for m in meetings.values())
        log.info("  Found %d total meetings", total)
        return meetings

    # ── Phase 4+5: INVENTORY + CLASSIFY ─────────────────────────────────

    def _phase_inventory(
        self,
        entity: EntityTarget,
        http: TieredHttpClient,
        meetings: dict[str, list[dict[str, Any]]],
        homepage_data: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Collect and classify documents."""
        log.info("  Phase 4+5: INVENTORY + CLASSIFY")
        http.set_phase("inventory")

        inventory = DocumentInventory(http, self.vocab)
        documents = inventory.collect(
            meetings=meetings,
            budget_section_urls=homepage_data.get("budget_section_urls"),
            homepage_html=homepage_data.get("html", ""),
            homepage_url=entity.web_address,
        )

        # If no documents found, try enhanced document center + sitemap strategies
        if not documents:
            log.info("  No documents found — running enhanced discovery strategies")
            enhanced = EnhancedCrawler(http, request_timeout=self.config.crawl_config.request_timeout)
            discovery = enhanced.discover(
                entity.web_address,
                homepage_data.get("nav_links", []),
                cms=homepage_data.get("cms"),
                strategies=["document_center", "sitemap"],
            )
            for edoc in discovery.get("document_urls", []):
                from crawler.probe.document_inventory import _classify_document
                cats, priority = _classify_document(edoc["url"], edoc.get("link_text", ""), self.vocab)
                documents.append({
                    "url": edoc["url"],
                    "title": edoc.get("link_text", "") or edoc["url"].split("/")[-1],
                    "source_body": edoc.get("source", "enhanced_discovery"),
                    "source_meeting_date": "",
                    "source_agenda_item": "",
                    "file_type": "pdf",
                    "link_text": edoc.get("link_text", ""),
                    "classifications": cats,
                    "priority": priority,
                })

        # Log category breakdown
        from collections import Counter
        cats = Counter()
        for doc in documents:
            for c in doc.get("classifications", ["other"]):
                cats[c] += 1
        log.info("  Document inventory: %d total", len(documents))
        for cat, count in cats.most_common():
            log.info("    %s: %d", cat, count)

        return documents

    # ── Phase 6: DOWNLOAD ───────────────────────────────────────────────

    def _phase_download(
        self,
        entity: EntityTarget,
        documents: list[dict[str, Any]],
    ) -> int:
        """Download priority documents. Returns count of successful downloads."""
        log.info("  Phase 6: DOWNLOAD")

        # Sort by priority descending
        sorted_docs = sorted(
            documents,
            key=lambda d: d.get("priority", 0),
            reverse=True,
        )

        cache_dir = self.config.cache_dir / entity.slug / "probe-pdfs"
        cache_dir.mkdir(parents=True, exist_ok=True)

        downloaded = 0
        max_downloads = self.config.crawl_config.max_pdfs_per_entity

        for doc in sorted_docs:
            if downloaded >= max_downloads:
                break
            if doc.get("file_type") != "pdf":
                continue

            url = doc["url"]
            import hashlib
            url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
            local_path = cache_dir / f"{url_hash}.pdf"

            if local_path.exists():
                downloaded += 1
                continue

            size = download_file(
                url,
                local_path,
                timeout=self.config.crawl_config.download_timeout,
                user_agent=self.config.crawl_config.user_agent,
                min_size=self.config.crawl_config.min_pdf_size,
            )
            if size:
                downloaded += 1
                log.debug("  Downloaded: %s (%d bytes)", url, size)

        log.info("  Downloaded %d documents", downloaded)
        return downloaded

    # ── Phase 7: REPORT + vocabulary learning ───────────────────────────

    def _phase_report(
        self,
        entity: EntityTarget,
        homepage_data: dict[str, Any],
        bodies: list[dict[str, Any]],
        meetings: dict[str, list[dict[str, Any]]],
        documents: list[dict[str, Any]],
    ) -> dict[str, list[str]]:
        """Generate report and update vocabulary."""
        log.info("  Phase 7: REPORT")

        # Learn from this entity
        nav_links = homepage_data.get("nav_links", [])
        meeting_links = filter_meeting_links(nav_links, vocabulary=self.vocab)
        new_nav = self.vocab.learn_nav_links(meeting_links, entity.name)
        new_bodies = self.vocab.learn_governing_bodies(bodies, entity.name)

        # Learn document terms from inventory
        new_terms: list[str] = []
        for doc in documents:
            for cat in doc.get("classifications", []):
                if cat in ("zoning_permitting", "budget_finance"):
                    learned = self.vocab.learn_document_terms(
                        [{"term": doc.get("title", ""), "subcategory": cat}],
                        entity.name,
                    )
                    new_terms.extend(learned)

        # Learn URL patterns
        doc_urls = [d["url"] for d in documents if d.get("priority", 0) >= 4]
        new_urls = self.vocab.learn_url_patterns(doc_urls, entity.name)

        # Save vocabulary
        self.vocab.save()

        vocab_contributions = {
            "new_nav_patterns": new_nav,
            "new_body_names": new_bodies,
            "new_document_terms": new_terms,
            "new_url_patterns": new_urls,
        }

        # Write entity report
        self.report_writer.write_entity_report(
            entity,
            platforms_detected=homepage_data.get("platforms_detected", []),
            bodies=bodies,
            meetings=meetings,
            document_inventory=documents,
            vocabulary_contributions=vocab_contributions,
        )

        return vocab_contributions
