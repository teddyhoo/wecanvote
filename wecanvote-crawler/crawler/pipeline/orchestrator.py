"""6-phase crawl pipeline orchestrator."""
from __future__ import annotations
import json
import logging
import ssl
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from crawler.config import CrawlConfig
from crawler.data.entity import EntityTarget
from crawler.data.schema import load_schema
from crawler.fetching.http_client import TieredHttpClient
from crawler.fetching.rate_limiter import PerDomainRateLimiter
from crawler.fetching.request_logger import RequestLogger
from crawler.fetching.sitemap import parse_sitemap_xml
from crawler.fetching.downloader import download_file
from crawler.analysis.cms_detect import detect_cms
from crawler.analysis.platform_detect import detect_third_party
from crawler.analysis.social_media import extract_social_media
from crawler.analysis.relevance import url_relevance_score
from crawler.analysis.classifier import classify_pdf
from crawler.analysis.html_extract import extract_links, extract_title, extract_visible_text
from crawler.adapters import auto_detect_platforms, ADAPTER_REGISTRY
from crawler.pipeline.schema_assembler import SchemaAssembler, deep_merge
from crawler.pipeline.bfs_crawler import BFSCrawler
from crawler.state.crawl_state import CrawlStateManager
from crawler.state.cache import CrawlCache

logger = logging.getLogger(__name__)

# Permissive SSL for .gov sites
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE

PHASES = ["discovery", "sitemap", "crawl", "platforms", "pdfs", "assemble"]


class CrawlOrchestrator:
    """6-phase pipeline for crawling a list of municipal entities.

    Phases:
        1. DISCOVERY  - Verify web_address via HEAD, DuckDuckGo fallback
        2. SITEMAP    - Fetch sitemaps, score URLs, build priority queue
        3. CRAWL      - BFS crawl top-N pages, detect CMS/platforms
        4. PLATFORMS   - Run detected adapter extract() methods
        5. PDFS       - Download and classify discovered PDFs
        6. ASSEMBLE   - Map all data into schema output
    """

    def __init__(self, config: CrawlConfig):
        self.config = config
        self.state = CrawlStateManager(config.state_dir)
        self.cache = CrawlCache(config.cache_dir)

        # Without --resume, start fresh
        if not config.resume:
            self.state.reset()

        # HTTP client setup
        self.rate_limiter = PerDomainRateLimiter(rpm=config.per_domain_rpm)
        self.request_logger = RequestLogger(config.state_dir)
        self.http = TieredHttpClient(
            request_logger=self.request_logger,
            rate_limiter=self.rate_limiter,
            max_tier=config.max_tier,
            user_agent=config.realistic_ua,
        )

        # Schema for assembly
        self.schema = load_schema(config.schema_file)
        self.assembler = SchemaAssembler(self.schema)

        # Determine which phases to run
        self.active_phases = config.phases or PHASES

    def crawl_entities(self, entities: list[EntityTarget]) -> dict[str, dict]:
        """Crawl a list of entities. Returns {census_id: result_dict}."""
        results = {}
        total = len(entities)
        for i, entity in enumerate(entities, 1):
            logger.info(f"[{i}/{total}] {entity.name} ({entity.state_code})")
            if self.config.resume and self.state.is_entity_complete(entity.census_id):
                logger.info(f"  Skipping (already complete)")
                continue
            if self.state.should_skip(entity.census_id):
                reason = self.state.get_entity_state(entity.census_id).get("skip_reason", "")
                logger.info(f"  Skipping: {reason}")
                continue

            self.http.set_entity(entity.slug)
            result = self._crawl_entity(entity)
            results[entity.census_id] = result

        self.http.close()
        self.request_logger.close()
        return results

    def _crawl_entity(self, entity: EntityTarget) -> dict:
        """Run all phases for a single entity."""
        adapter_results: list[dict] = []
        crawl_notes: list[str] = []

        if not entity.has_web:
            crawl_notes.append("No web address available")
            return self.assembler.assemble(entity, adapter_results, crawl_notes="; ".join(crawl_notes))

        # Phase 1: Discovery
        if "discovery" in self.active_phases:
            self._phase_discovery(entity, crawl_notes)

        # Phase 2: Sitemap
        if "sitemap" in self.active_phases:
            self._phase_sitemap(entity)

        # Phase 3: Crawl
        homepage_html = ""
        if "crawl" in self.active_phases:
            homepage_html = self._phase_crawl(entity, adapter_results, crawl_notes)

        # Phase 4: Platforms
        if "platforms" in self.active_phases:
            self._phase_platforms(entity, homepage_html, adapter_results)

        # Phase 5: PDFs
        if "pdfs" in self.active_phases:
            self._phase_pdfs(entity)

        # Inject crawl stats from state into adapter results
        crawl_stats = self._build_crawl_stats(entity)
        adapter_results.insert(0, crawl_stats)

        # Phase 6: Assemble
        result = self.assembler.assemble(
            entity, adapter_results, crawl_notes="; ".join(crawl_notes)
        )
        self.state.mark_phase_complete(entity.census_id, "assemble")
        return result

    def _phase_discovery(self, entity: EntityTarget, notes: list[str]) -> None:
        """Phase 1: Verify web address is reachable."""
        if self.state.is_phase_complete(entity.census_id, "discovery"):
            return

        if self.config.dry_run:
            logger.info(f"  [dry-run] Would verify: {entity.web_address}")
            self.state.mark_phase_complete(entity.census_id, "discovery")
            return

        logger.info(f"  Phase 1: Discovery - {entity.web_address}")
        try:
            resp = self.http.get(entity.web_address, timeout=self.config.head_timeout)
            if resp.status_code >= 400:
                notes.append(f"HTTP {resp.status_code} on homepage")
                logger.warning(f"  Homepage returned {resp.status_code}")
        except Exception as e:
            notes.append(f"Homepage unreachable: {e}")
            logger.warning(f"  Homepage unreachable: {e}")

        self.state.mark_phase_complete(entity.census_id, "discovery")

    def _phase_sitemap(self, entity: EntityTarget) -> None:
        """Phase 2: Fetch and parse sitemaps."""
        if self.state.is_phase_complete(entity.census_id, "sitemap"):
            return

        if self.config.dry_run:
            self.state.mark_phase_complete(entity.census_id, "sitemap")
            return

        logger.info(f"  Phase 2: Sitemap")
        parsed = urllib.parse.urlparse(entity.web_address)
        base = f"{parsed.scheme}://{parsed.netloc}"

        sitemap_paths = [
            "/sitemap.xml", "/sitemap_index.xml",
            "/sitemap/sitemap.xml", "/sitemaps/sitemap.xml",
        ]

        all_urls = []
        sitemap_found = False

        for spath in sitemap_paths:
            sitemap_url = base + spath
            try:
                resp = self.http.get(sitemap_url, timeout=20)
                if resp.status_code < 400 and resp.text and "<urlset" in resp.text[:500]:
                    urls, subs = parse_sitemap_xml(resp.text, base)
                    all_urls.extend(urls)
                    # Follow sub-sitemaps (1 level)
                    for sub_url in subs[:20]:
                        try:
                            sub_resp = self.http.get(sub_url, timeout=20)
                            if sub_resp.status_code < 400:
                                sub_urls, _ = parse_sitemap_xml(sub_resp.text, base)
                                all_urls.extend(sub_urls)
                        except Exception:
                            pass
                    sitemap_found = True
                    break
            except Exception:
                continue

        # Store discovered URLs
        if all_urls:
            scored = [(url_relevance_score(u), u) for u in set(all_urls)]
            scored.sort(key=lambda x: (-x[0][0], -x[0][1]))
            page_urls = [u for _, u in scored[:self.config.max_pages_per_entity]]
            self.state.store_crawl_data(entity.census_id, "seed_urls", page_urls)

        self.state.store_crawl_data(entity.census_id, "sitemap_found", sitemap_found)
        self.state.mark_phase_complete(entity.census_id, "sitemap")
        logger.info(f"  Sitemap: {len(all_urls)} URLs found, sitemap={sitemap_found}")

    def _phase_crawl(self, entity: EntityTarget, adapter_results: list[dict], notes: list[str]) -> str:
        """Phase 3: BFS crawl pages. Returns homepage HTML."""
        if self.state.is_phase_complete(entity.census_id, "crawl"):
            return ""

        if self.config.dry_run:
            self.state.mark_phase_complete(entity.census_id, "crawl")
            return ""

        logger.info(f"  Phase 3: Crawl")
        self.cache.ensure_dirs(entity.slug)

        seed_urls = self.state.get_crawl_data(entity.census_id, "seed_urls", [entity.web_address])
        crawler = BFSCrawler(
            self.http, self.cache, entity.slug,
            entity.web_address, self.config.max_pages_per_entity,
        )
        crawl_result = crawler.crawl(seed_urls)

        pages = crawl_result["pages"]
        pdf_links = crawl_result["pdf_links"]

        # Store PDF links for phase 5
        self.state.store_crawl_data(
            entity.census_id, "pdf_links",
            [p["url"] for p in pdf_links],
        )

        logger.info(f"  Crawled {len(pages)} pages, found {len(pdf_links)} PDFs")

        # Get homepage HTML for platform detection
        homepage_html = ""
        if pages:
            homepage_html = ""
            hp = self.cache.page_path(entity.slug, entity.web_address)
            if hp.exists():
                homepage_html = hp.read_text(encoding="utf-8", errors="replace")

        self.state.store_crawl_data(entity.census_id, "pages_crawled", len(pages))
        self.state.mark_phase_complete(entity.census_id, "crawl")
        return homepage_html

    def _phase_platforms(self, entity: EntityTarget, html: str, adapter_results: list[dict]) -> None:
        """Phase 4: Detect and run platform adapters."""
        if self.state.is_phase_complete(entity.census_id, "platforms"):
            return

        if self.config.dry_run:
            self.state.mark_phase_complete(entity.census_id, "platforms")
            return

        logger.info(f"  Phase 4: Platforms")

        # If we don't have homepage HTML, fetch it
        if not html and entity.has_web:
            try:
                resp = self.http.get(entity.web_address, timeout=30)
                html = resp.text if resp.status_code < 400 else ""
            except Exception:
                html = ""

        # Auto-detect platforms from HTML
        detected = auto_detect_platforms(html, entity.web_address or "")
        platform_names = [a.name for a in detected]
        logger.info(f"  Detected platforms: {platform_names}")

        # Run each adapter's extract()
        for adapter_cls in detected:
            try:
                adapter = adapter_cls(self.http, entity.name)
                result = adapter.extract(entity.web_address or "", html=html)
                adapter_results.append(result)
            except Exception as e:
                logger.warning(f"  Adapter {adapter_cls.name} failed: {e}")

        self.state.mark_phase_complete(entity.census_id, "platforms")

    def _phase_pdfs(self, entity: EntityTarget) -> None:
        """Phase 5: Download discovered PDFs."""
        if self.state.is_phase_complete(entity.census_id, "pdfs"):
            return

        if self.config.dry_run:
            self.state.mark_phase_complete(entity.census_id, "pdfs")
            return

        logger.info(f"  Phase 5: PDFs")
        pdf_urls = self.state.get_crawl_data(entity.census_id, "pdf_links", [])

        # Prioritize budget PDFs
        scored = []
        for url in pdf_urls:
            cats = classify_pdf(url)
            priority = 0
            if "budget" in cats:
                priority = 3
            elif "annual_report" in cats or "audit" in cats:
                priority = 2
            elif "meeting_minutes" in cats or "agenda" in cats:
                priority = 1
            scored.append((-priority, url))
        scored.sort()

        downloaded = 0
        failed = 0
        total_to_download = len(scored[:self.config.max_pdfs_per_entity])
        for i, (_, url) in enumerate(scored[:self.config.max_pdfs_per_entity], 1):
            if self.cache.is_cached(entity.slug, url, "pdf"):
                downloaded += 1
                continue
            path = self.cache.pdf_path(entity.slug, url)
            logger.debug(f"  PDF [{i}/{total_to_download}] {url[:100]}")
            size = download_file(
                url, path,
                timeout=min(self.config.download_timeout, 60),
                min_size=self.config.min_pdf_size,
            )
            if size:
                downloaded += 1
                logger.debug(f"    -> {size:,} bytes")
            else:
                failed += 1

        logger.info(f"  Downloaded {downloaded} PDFs ({failed} failed)")
        self.state.mark_phase_complete(entity.census_id, "pdfs")

    def _build_crawl_stats(self, entity: EntityTarget) -> dict:
        """Build a schema-compatible dict of crawl statistics from state."""
        pages_crawled = self.state.get_crawl_data(entity.census_id, "pages_crawled", 0)
        sitemap_found = self.state.get_crawl_data(entity.census_id, "sitemap_found", False)
        pdf_links = self.state.get_crawl_data(entity.census_id, "pdf_links", [])

        stats: dict = {
            "site_metadata": {
                "crawl_depth_achieved": pages_crawled,
                "has_sitemap": sitemap_found,
            }
        }

        return stats

    def write_state_results(self, results: dict[str, dict], entities: list[EntityTarget]) -> None:
        """Write results grouped by state to output JSON files."""
        by_state: dict[str, list[dict]] = {}
        for entity in entities:
            state = entity.state_code
            if entity.census_id in results:
                by_state.setdefault(state, []).append(results[entity.census_id])

        output_dir = self.config.output_dir
        output_dir.mkdir(parents=True, exist_ok=True)

        for state, state_results in sorted(by_state.items()):
            path = output_dir / f"{state}.json"

            # Merge with existing file if present
            existing = []
            if path.exists():
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    existing = data.get("entities", [])

            # Merge: replace entities by census_id
            existing_ids = {e.get("entity_identity", {}).get("census_id"): i for i, e in enumerate(existing)}
            for new_result in state_results:
                cid = new_result.get("entity_identity", {}).get("census_id")
                if cid in existing_ids:
                    existing[existing_ids[cid]] = new_result
                else:
                    existing.append(new_result)

            output = {
                "state": state,
                "crawled": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "entities": existing,
            }

            with open(path, "w", encoding="utf-8") as f:
                json.dump(output, f, indent=2, ensure_ascii=False)

            logger.info(f"Wrote {path} ({len(existing)} entities)")
