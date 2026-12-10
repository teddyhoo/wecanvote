"""CLI entry point for the zoning deep crawl pipeline.

Usage:
    python3.14 -m crawler.zoning_crawl_cli --top-n 10
    python3.14 -m crawler.zoning_crawl_cli --state VA CA NY --top-n 10
    python3.14 -m crawler.zoning_crawl_cli --entity "Virginia Beach" "Norfolk"
    python3.14 -m crawler.zoning_crawl_cli --top-n 10 --dry-run
    python3.14 -m crawler.zoning_crawl_cli --top-n 10 --resume
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path

from crawler.config import CrawlConfig
from crawler.data.entity import EntityTarget
from crawler.fetching.http_client import TieredHttpClient
from crawler.fetching.rate_limiter import PerDomainRateLimiter
from crawler.fetching.request_logger import RequestLogger
from crawler.fetching.site_strategies import SiteStrategyRegistry

from crawler.zoning_crawl import ZoningPhase
from crawler.zoning_crawl.crawl_state import ZoningCrawlState
from crawler.zoning_crawl.document_harvester import (
    harvest_documents,
    write_entity_manifest,
)
from crawler.zoning_crawl.ordinance_finder import find_ordinances
from crawler.zoning_crawl.schemas import (
    SiteReconResult,
    ZoningCrawlResult,
    ZoningDocument,
)
from crawler.zoning_crawl.site_recon import run_site_recon
from crawler.zoning_crawl.target_selector import (
    select_top_cities,
    select_top_n_per_state,
    write_target_selection,
)
from crawler.zoning_crawl.zoning_navigator import navigate_zoning_pages

# Ensure adapter registration
import crawler.adapters.municode  # noqa: F401
import crawler.adapters.legistar  # noqa: F401

log = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zoning-crawl",
        description="Zoning Deep Crawl — focused zoning document discovery",
    )

    # Target selection
    parser.add_argument(
        "--top-n",
        type=int, default=10,
        help="Number of entities per state (default: 10)",
    )
    parser.add_argument(
        "--state", "-s",
        type=str, nargs="+",
        help="State code(s) to crawl (e.g., VA CA NY)",
    )
    parser.add_argument(
        "--entity", "-e",
        type=str, nargs="+",
        help="Entity name(s) to crawl (substring match)",
    )
    parser.add_argument(
        "--top-cities",
        type=int, default=0,
        help="Select top N cities globally by population (instead of per-state)",
    )

    # Crawl presets
    parser.add_argument(
        "--deep",
        action="store_true",
        help="Deep crawl preset: max-pages=150, max-depth=5, follow-threshold=1, max-docs=400",
    )
    parser.add_argument(
        "--google-fallback",
        action="store_true",
        help="Enable Google Search PDF discovery fallback for low-result entities",
    )

    # Pipeline control
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume a previous crawl run",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show selected entities without crawling",
    )
    parser.add_argument(
        "--run-id",
        type=str, default="zoning-default",
        help="Run identifier for state tracking",
    )

    # Crawl parameters
    parser.add_argument(
        "--max-pages",
        type=int, default=50,
        help="Max pages per entity in navigator BFS (default: 50)",
    )
    parser.add_argument(
        "--max-depth",
        type=int, default=3,
        help="Max BFS depth from seed URLs (default: 3)",
    )
    parser.add_argument(
        "--max-docs",
        type=int, default=200,
        help="Max documents to download per entity (default: 200)",
    )

    # HTTP settings
    parser.add_argument(
        "--max-tier",
        type=int, default=3, choices=[1, 2, 3],
        help="Maximum HTTP tier (1=requests, 2=tls_client, 3=playwright; default: 3)",
    )

    # Paths
    parser.add_argument(
        "--targets",
        type=Path,
        help="Path to unified-crawl-targets.json",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Output directory for crawl results",
    )

    # Retry / threshold
    parser.add_argument(
        "--retry-zeros",
        action="store_true",
        help="Retry only entities with pdfs_downloaded == 0 from crawl-manifest.json",
    )
    parser.add_argument(
        "--follow-threshold",
        type=int, default=2,
        help="Minimum relevance score to follow a link in navigator BFS (default: 2)",
    )

    # Misc
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose logging (DEBUG level)",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # Apply --deep preset (overrides defaults unless user explicitly provided them)
    if args.deep:
        raw_args = argv if argv is not None else sys.argv[1:]
        if "--max-pages" not in raw_args:
            args.max_pages = 150
        if "--max-depth" not in raw_args:
            args.max_depth = 5
        if "--follow-threshold" not in raw_args:
            args.follow_threshold = 1
        if "--max-docs" not in raw_args:
            args.max_docs = 400

    # Configure logging
    level = logging.DEBUG if args.verbose else logging.INFO
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S",
    ))
    handler.addFilter(type("Flush", (), {"filter": staticmethod(
        lambda record: (sys.stderr.flush() or True),
    )})())
    logging.basicConfig(level=level, handlers=[handler])

    # Build config
    config = CrawlConfig(
        states=args.state,
        entity_names=args.entity,
        resume=args.resume,
        dry_run=args.dry_run,
        verbose=args.verbose,
        max_tier=args.max_tier,
        max_pages_per_entity=args.max_pages,
        max_pdfs_per_entity=args.max_docs,
    )
    if args.targets:
        config.targets_file = args.targets
    if args.output_dir:
        config.output_dir = args.output_dir

    # Output directory for zoning crawl
    crawl_output = config.output_dir / "zoning-crawl"

    # ── Phase 1: TARGET_SELECT ───────────────────────────────────────

    log.info("=" * 60)
    log.info("ZONING DEEP CRAWL — Target Selection")
    log.info("=" * 60)

    if args.entity:
        # Specific entity mode — use load_targets directly
        from crawler.data.targets import load_targets
        entities = load_targets(
            config.targets_file,
            states=config.states,
            entity_types=["municipality", "county"],
            entity_names=config.entity_names,
            web_only=True,
            active_only=True,
        )
        # Build a fake selection dict for display
        selection: dict[str, list[EntityTarget]] = {}
        for e in entities:
            selection.setdefault(e.state_code, []).append(e)
    elif args.top_cities > 0:
        # Global top N cities by population (not per-state)
        selection = select_top_cities(
            config.targets_file,
            n=args.top_cities,
            states=config.states,
        )
        # Flatten for processing
        entities = []
        for state_entities in selection.values():
            entities.extend(state_entities)
        # Sort globally by population so highest-pop cities go first
        entities.sort(key=lambda e: e.population or 0, reverse=True)
    else:
        selection = select_top_n_per_state(
            config.targets_file,
            n=args.top_n,
            states=config.states,
        )
        # Flatten for processing
        entities = []
        for state_entities in selection.values():
            entities.extend(state_entities)

    if not entities:
        log.error("No entities match the given filters.")
        return 1

    # ── --retry-zeros: filter to entities with 0 PDFs downloaded ────
    if args.retry_zeros:
        manifest_path = crawl_output / "crawl-manifest.json"
        if not manifest_path.exists():
            log.error("--retry-zeros requires existing %s", manifest_path)
            return 1
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest_data = json.load(f)
        zero_ids = {
            e["census_id"]
            for e in manifest_data.get("entities", [])
            if e.get("pdfs_downloaded", 0) == 0
        }
        entities = [e for e in entities if e.census_id in zero_ids]
        log.info("--retry-zeros: filtered to %d entities with 0 PDFs", len(entities))
        if not entities:
            log.info("No zero-result entities found — nothing to retry.")
            return 0
        # Rebuild selection dict for display
        selection = {}
        for e in entities:
            selection.setdefault(e.state_code, []).append(e)

    # Write target selection summary
    write_target_selection(selection, crawl_output / "target-selection.json")

    total = len(entities)
    log.info(
        "Selected %d entities across %d states",
        total, len(selection),
    )

    # ── Dry run ──────────────────────────────────────────────────────

    if config.dry_run:
        for state_code in sorted(selection):
            state_entities = selection[state_code]
            log.info("  %s (%d entities):", state_code, len(state_entities))
            for e in state_entities:
                pop = f"pop={e.population:,}" if e.population else "pop=?"
                log.info("    %-30s  %s  %s", e.name, pop, e.web_address or "(no web)")
        log.info("Dry run: %d entities would be crawled", total)
        return 0

    # ── Initialize infrastructure ────────────────────────────────────

    state_mgr = ZoningCrawlState(config.state_dir, run_id=args.run_id)
    if args.retry_zeros:
        # Reset state for zero-result entities so all phases re-run
        for entity in entities:
            es = state_mgr.get_entity_state(entity.census_id)
            es["phases_completed"] = []
            es["skip"] = False
            es["skip_reason"] = ""
        state_mgr.save()
    elif not config.resume:
        state_mgr.reset()

    request_logger = RequestLogger(config.state_dir, job_id=args.run_id)
    rate_limiter = PerDomainRateLimiter(
        rpm=config.per_domain_rpm,
        default_delay=config.fetch_delay,
    )
    strategy_registry = SiteStrategyRegistry(config.strategy_file)

    results: list[ZoningCrawlResult] = []

    # ── Process each entity ──────────────────────────────────────────

    for idx, entity in enumerate(entities, 1):
        log.info(
            "─── [%d/%d] %s, %s ───",
            idx, total, entity.name, entity.state_code,
        )

        # Skip if already complete (resume mode)
        if config.resume and state_mgr.is_entity_complete(entity.census_id):
            log.info("  Skipping (already complete)")
            continue
        if state_mgr.should_skip(entity.census_id):
            log.info("  Skipping: %s", state_mgr.get_entity_state(entity.census_id).get("skip_reason", ""))
            continue

        # Entity output directory
        entity_dir = crawl_output / entity.state_code.lower() / entity.slug

        # Create HTTP client for this entity
        http = TieredHttpClient(
            request_logger=request_logger,
            rate_limiter=rate_limiter,
            entity=entity.name,
            max_tier=config.max_tier,
            phase="zoning_recon",
        )

        result = ZoningCrawlResult(
            entity_name=entity.name,
            census_id=entity.census_id,
            state_code=entity.state_code,
            population=entity.population or 0,
        )

        try:
            # ── Phase 2: SITE_RECON ──────────────────────────────────
            if not state_mgr.is_phase_complete(entity.census_id, ZoningPhase.SITE_RECON):
                http.set_phase("site_recon")
                recon = run_site_recon(entity, http)
                result.recon = recon

                # Save recon data
                state_mgr.store_recon(entity.census_id, recon.to_dict())
                _write_json(entity_dir / "recon.json", recon.to_dict())
                state_mgr.mark_phase_complete(entity.census_id, ZoningPhase.SITE_RECON)

                if recon.error:
                    log.warning("  Recon error: %s", recon.error)
                    if not recon.zoning_department_urls and not recon.code_hosting_urls:
                        state_mgr.set_skip(entity.census_id, f"recon failed: {recon.error}")
                        result.error = recon.error
                        results.append(result)
                        http.close()
                        continue
            else:
                # Load recon from state
                recon_data = state_mgr.get_recon(entity.census_id)
                recon = SiteReconResult.from_dict(recon_data)
                result.recon = recon

            # ── Phase 3: ZONING_CRAWL ────────────────────────────────
            all_documents: list[ZoningDocument] = []

            if not state_mgr.is_phase_complete(entity.census_id, ZoningPhase.ZONING_CRAWL):
                http.set_phase("zoning_crawl")

                # 3a. BFS from department pages
                nav_result = navigate_zoning_pages(
                    recon, http,
                    max_pages=args.max_pages,
                    max_depth=args.max_depth,
                    follow_threshold=args.follow_threshold,
                )
                result.pages_crawled = nav_result.pages_visited
                all_documents.extend(nav_result.pdf_docs)

                # 3b. Ordinance finder (code hosting platforms)
                ordinances, ord_docs = find_ordinances(
                    recon, http, entity.name,
                    state_code=entity.state_code,
                    google_fallback=args.google_fallback,
                )
                result.ordinances = ordinances
                all_documents.extend(ord_docs)

                # Save crawl data
                state_mgr.store_documents(
                    entity.census_id,
                    [d.to_dict() for d in all_documents],
                )
                state_mgr.store_crawl_data(
                    entity.census_id, "pages_crawled", nav_result.pages_visited,
                )
                state_mgr.store_crawl_data(
                    entity.census_id, "ordinances",
                    [o.to_dict() for o in ordinances],
                )
                state_mgr.mark_phase_complete(entity.census_id, ZoningPhase.ZONING_CRAWL)
            else:
                # Load from state
                doc_dicts = state_mgr.get_documents(entity.census_id)
                all_documents = [ZoningDocument.from_dict(d) for d in doc_dicts]
                result.pages_crawled = state_mgr.get_crawl_data(
                    entity.census_id, "pages_crawled", 0,
                )

            # ── Phase 4: DOWNLOAD_CATALOG ────────────────────────────
            if not state_mgr.is_phase_complete(entity.census_id, ZoningPhase.DOWNLOAD_CATALOG):
                http.set_phase("download")

                harvested = harvest_documents(
                    all_documents,
                    entity_dir,
                    max_per_entity=args.max_docs,
                    fetch_delay=config.fetch_delay,
                    download_timeout=config.download_timeout,
                    user_agent=config.user_agent,
                    min_pdf_size=config.min_pdf_size,
                    http_client=http,
                    strategy_registry=strategy_registry,
                )

                result.documents = harvested
                result.pdfs_downloaded = sum(1 for d in harvested if d.local_path)
                result.total_bytes = sum(d.file_size for d in harvested if d.local_path)
                result.success = True

                # Write per-entity manifest
                write_entity_manifest(
                    harvested, entity_dir, entity.name,
                    census_id=entity.census_id,
                    state_code=entity.state_code,
                    population=entity.population,
                    pages_crawled=result.pages_crawled,
                    ordinances=[o.to_dict() for o in result.ordinances],
                )

                state_mgr.mark_phase_complete(entity.census_id, ZoningPhase.DOWNLOAD_CATALOG)
            else:
                result.success = True

        except Exception as exc:
            log.exception("  Entity %s failed: %s", entity.name, exc)
            result.error = str(exc)
        finally:
            http.close()

        results.append(result)

        log.info(
            "  Result: %d pages, %d docs found, %d downloaded (%.1f MB)",
            result.pages_crawled,
            len(result.documents),
            result.pdfs_downloaded,
            result.total_bytes / 1_048_576 if result.total_bytes else 0,
        )

    # ── Save strategy registry ──────────────────────────────────────

    strategy_registry.save()

    # ── Write global manifest ────────────────────────────────────────

    _write_global_manifest(crawl_output, results)

    # ── Summary ──────────────────────────────────────────────────────

    successes = sum(1 for r in results if r.success)
    failures = len(results) - successes
    total_docs = sum(len(r.documents) for r in results)
    total_downloaded = sum(r.pdfs_downloaded for r in results)
    total_bytes = sum(r.total_bytes for r in results)

    log.info("=" * 60)
    log.info("ZONING CRAWL COMPLETE")
    log.info("  Entities: %d success, %d failed", successes, failures)
    log.info("  Documents found: %d", total_docs)
    log.info("  PDFs downloaded: %d (%.1f MB)", total_downloaded, total_bytes / 1_048_576)
    log.info("  Output: %s", crawl_output)
    log.info("=" * 60)

    request_logger.close()

    return 0 if failures == 0 else 1


def _write_json(path: Path, data: dict) -> None:
    """Write JSON data to file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)


def _write_global_manifest(output_dir: Path, results: list[ZoningCrawlResult]) -> None:
    """Write global crawl manifest summarizing all entities."""
    manifest = {
        "total_entities": len(results),
        "successful": sum(1 for r in results if r.success),
        "failed": sum(1 for r in results if not r.success),
        "total_documents": sum(len(r.documents) for r in results),
        "total_downloaded": sum(r.pdfs_downloaded for r in results),
        "total_bytes": sum(r.total_bytes for r in results),
        "by_state": {},
        "entities": [],
    }

    for result in results:
        state = result.state_code
        if state not in manifest["by_state"]:
            manifest["by_state"][state] = {
                "entities": 0, "documents": 0, "downloaded": 0,
            }
        manifest["by_state"][state]["entities"] += 1
        manifest["by_state"][state]["documents"] += len(result.documents)
        manifest["by_state"][state]["downloaded"] += result.pdfs_downloaded

        manifest["entities"].append({
            "name": result.entity_name,
            "state_code": result.state_code,
            "census_id": result.census_id,
            "population": result.population,
            "success": result.success,
            "documents_found": len(result.documents),
            "pdfs_downloaded": result.pdfs_downloaded,
            "pages_crawled": result.pages_crawled,
            "ordinances_found": len(result.ordinances),
            "error": result.error,
        })

    _write_json(output_dir / "crawl-manifest.json", manifest)


if __name__ == "__main__":
    sys.exit(main())
