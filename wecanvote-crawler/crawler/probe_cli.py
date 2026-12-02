"""CLI entry point for the deep crawl probe (wecanvote-probe)."""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from crawler.config import CrawlConfig
from crawler.data.targets import load_targets
from crawler.probe.vocabulary import VocabularyStore
from crawler.probe.probe_pipeline import DeepCrawlProbe, ProbeConfig

# Ensure adapter registration happens at import time
import crawler.adapters.legistar  # noqa: F401
import crawler.adapters.socrata  # noqa: F401
import crawler.adapters.municode  # noqa: F401
import crawler.adapters.boarddocs  # noqa: F401
import crawler.adapters.granicus  # noqa: F401
import crawler.adapters.civicclerk  # noqa: F401
import crawler.adapters.opengov  # noqa: F401
import crawler.adapters.arcgis_hub  # noqa: F401
import crawler.adapters.govqa  # noqa: F401
import crawler.adapters.generic_scraper  # noqa: F401


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wecanvote-probe",
        description="Deep Crawl Probe — meeting-centric document discovery",
    )

    # Target selection
    parser.add_argument(
        "--state", "-s",
        type=str, nargs="+",
        help="State code(s) to probe (e.g., VA CA NY)",
    )
    parser.add_argument(
        "--entity", "-e",
        type=str, nargs="+",
        help="Entity name(s) to probe (substring match)",
    )
    parser.add_argument(
        "--entity-type",
        type=str, nargs="+",
        help="Entity type(s) to filter (municipality, county, ...)",
    )

    # Probe control
    parser.add_argument(
        "--body-type",
        type=str, nargs="+",
        help="Only probe specific body types (council, planning, zoning, budget, ...)",
    )
    parser.add_argument(
        "--start-date",
        type=str, default="",
        help="Only enumerate meetings after this date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--max-meetings",
        type=int, default=200,
        help="Maximum meetings per body (default: 200)",
    )
    parser.add_argument(
        "--max-bodies",
        type=int, default=50,
        help="Maximum bodies per entity (default: 50)",
    )
    parser.add_argument(
        "--max-items-per-meeting",
        type=int, default=0,
        help="Max agenda items per meeting to process (0=unlimited, default: 0)",
    )
    parser.add_argument(
        "--max-pages-per-body",
        type=int, default=20,
        help="Max HTML pages to crawl per body for generic scraping (default: 20)",
    )
    parser.add_argument(
        "--skip-attachments",
        action="store_true",
        help="Skip fetching matter attachments (much faster Legistar crawl)",
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Download priority documents (default: probe-only)",
    )
    parser.add_argument(
        "--download-only",
        action="store_true",
        help="Download ALL inventoried documents from a previous probe run (no re-probing)",
    )

    # Resume and state
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume a previous probe run, skipping completed entities",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be probed without fetching",
    )
    parser.add_argument(
        "--run-id",
        type=str, default="probe-default",
        help="Run identifier for state tracking",
    )

    # Vocabulary management
    parser.add_argument(
        "--vocabulary-stats",
        action="store_true",
        help="Show vocabulary statistics and exit",
    )
    parser.add_argument(
        "--reset-vocabulary",
        action="store_true",
        help="Reset vocabulary to seed data before probing",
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
        help="Output directory for probe reports",
    )

    # HTTP settings
    parser.add_argument(
        "--max-tier",
        type=int, default=2, choices=[1, 2, 3],
        help="Maximum HTTP tier (1=requests, 2=tls_client, 3=playwright)",
    )

    # HTML report generation
    parser.add_argument(
        "--html-report",
        type=str, metavar="ENTITY_SLUG",
        help="Generate HTML report from an existing probe JSON (e.g., richmond)",
    )
    parser.add_argument(
        "--html-output",
        type=Path, default=None,
        help="Output path for HTML report (default: <slug>-report.html)",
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

    # Configure logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    # Build base config
    crawl_config = CrawlConfig(
        states=args.state,
        entity_types=args.entity_type,
        entity_names=args.entity,
        resume=args.resume,
        dry_run=args.dry_run,
        verbose=args.verbose,
        max_tier=args.max_tier,
    )
    if args.targets:
        crawl_config.targets_file = args.targets
    if args.output_dir:
        crawl_config.output_dir = args.output_dir

    # --- HTML report mode ---
    if args.html_report:
        return _html_report(args, crawl_config)

    # --- Vocabulary stats mode ---
    if args.vocabulary_stats:
        return _vocabulary_stats(crawl_config)

    # --- Reset vocabulary ---
    if args.reset_vocabulary:
        vocab = VocabularyStore(crawl_config.state_dir)
        vocab.reset()
        logging.info("Vocabulary reset to seed data")

    # --- Build probe config ---
    probe_config = ProbeConfig(
        crawl_config=crawl_config,
        max_meetings=args.max_meetings,
        max_bodies=args.max_bodies,
        max_pages_per_body=args.max_pages_per_body,
        max_items_per_meeting=args.max_items_per_meeting,
        skip_attachments=args.skip_attachments,
        start_date=args.start_date,
        body_types=args.body_type or [],
        download=args.download,
        run_id=args.run_id,
    )

    # --- Load targets ---
    entities = load_targets(
        crawl_config.targets_file,
        states=crawl_config.states,
        entity_types=crawl_config.entity_types,
        entity_names=crawl_config.entity_names,
        web_only=True,
        active_only=True,
    )

    if not entities:
        logging.error("No entities match the given filters.")
        return 1

    logging.info("Loaded %d entities to probe", len(entities))

    # --- Dry run ---
    if crawl_config.dry_run:
        for e in entities:
            logging.info("  %s | %s | %s | %s",
                         e.state_code, e.entity_type, e.name,
                         e.web_address or "(no web)")
        logging.info("Dry run: %d entities would be probed", len(entities))
        return 0

    # --- Download-only mode ---
    if args.download_only:
        return _download_all(crawl_config, entities, probe_config.run_id)

    # --- Run probe ---
    probe = DeepCrawlProbe(probe_config)
    try:
        results = probe.probe_entities(entities)
    finally:
        probe.close()

    # Print summary
    successes = sum(1 for r in results if r.get("success"))
    failures = len(results) - successes
    total_docs = sum(r.get("documents_found", 0) for r in results)
    total_bodies = sum(r.get("bodies_found", 0) for r in results)
    total_meetings = sum(r.get("meetings_found", 0) for r in results)

    logging.info("=" * 60)
    logging.info("PROBE COMPLETE")
    logging.info("  Entities: %d success, %d failed", successes, failures)
    logging.info("  Bodies found: %d", total_bodies)
    logging.info("  Meetings found: %d", total_meetings)
    logging.info("  Documents inventoried: %d", total_docs)
    logging.info("=" * 60)

    return 0 if failures == 0 else 1


def _download_all(
    config: CrawlConfig,
    entities: list,
    run_id: str,
) -> int:
    """Download ALL inventoried documents from a previous probe run."""
    import hashlib
    import time
    from crawler.probe.probe_state import ProbeStateManager
    from crawler.fetching.downloader import download_file

    state_mgr = ProbeStateManager(config.state_dir, run_id=run_id)

    # Build census_id → entity mapping for slug lookup
    entity_map = {e.census_id: e for e in entities}

    # Collect all documents to download
    download_queue: list[tuple[str, dict]] = []  # (entity_slug, doc_dict)
    for census_id, entity in entity_map.items():
        entity_state = state_mgr.get_entity_state(census_id)
        docs = entity_state.get("document_inventory", [])
        for doc in docs:
            if doc.get("file_type") == "pdf" and doc.get("url"):
                download_queue.append((entity.slug, doc))

    if not download_queue:
        logging.error("No PDF documents found in probe state for the selected entities.")
        logging.error("Run the probe first: wecanvote-probe --state VA")
        return 1

    logging.info("=" * 60)
    logging.info("DOWNLOAD-ONLY MODE")
    logging.info("Documents to download: %d PDFs", len(download_queue))
    logging.info("=" * 60)

    # Download with rate limiting
    downloaded = 0
    skipped = 0
    failed = 0
    total_bytes = 0
    total = len(download_queue)

    for i, (slug, doc) in enumerate(download_queue, 1):
        url = doc["url"]
        url_hash = hashlib.md5(url.encode()).hexdigest()[:12]
        cache_dir = config.cache_dir / slug / "pdfs"
        cache_dir.mkdir(parents=True, exist_ok=True)
        local_path = cache_dir / f"{url_hash}.pdf"

        if local_path.exists() and local_path.stat().st_size >= config.min_pdf_size:
            skipped += 1
            if skipped % 100 == 0:
                logging.info(
                    "  [%d/%d] Skipped %d already-downloaded ...",
                    i, total, skipped,
                )
            continue

        size = download_file(
            url,
            local_path,
            timeout=config.download_timeout,
            user_agent=config.user_agent,
            min_size=config.min_pdf_size,
        )
        if size:
            downloaded += 1
            total_bytes += size
            if downloaded % 25 == 0:
                logging.info(
                    "  [%d/%d] Downloaded %d (%.1f MB this session) ...",
                    i, total, downloaded, total_bytes / 1_048_576,
                )
        else:
            failed += 1

        # Polite delay between downloads
        time.sleep(config.fetch_delay)

    logging.info("=" * 60)
    logging.info("DOWNLOAD COMPLETE")
    logging.info("  Downloaded: %d", downloaded)
    logging.info("  Skipped (already cached): %d", skipped)
    logging.info("  Failed: %d", failed)
    logging.info("  Total PDFs on disk: %d", downloaded + skipped)
    logging.info("  Cache: %s", config.cache_dir)
    logging.info("=" * 60)

    return 0


def _html_report(args: argparse.Namespace, config: CrawlConfig) -> int:
    """Generate an HTML report from an existing probe JSON."""
    from crawler.probe.html_report import generate_report

    slug = args.html_report.lower().strip()
    states = [s.lower() for s in args.state] if args.state else []

    # Search for the JSON file
    report_dir = config.output_dir / "probe-reports"
    candidates = []
    if states:
        for s in states:
            candidate = report_dir / s / f"{slug}.json"
            if candidate.exists():
                candidates.append(candidate)
    else:
        # Search all state directories
        if report_dir.exists():
            for state_dir in sorted(report_dir.iterdir()):
                if state_dir.is_dir():
                    candidate = state_dir / f"{slug}.json"
                    if candidate.exists():
                        candidates.append(candidate)

    if not candidates:
        logging.error(
            "No probe report found for '%s'. Searched in %s",
            slug, report_dir,
        )
        return 1

    json_path = candidates[0]
    if len(candidates) > 1:
        logging.warning(
            "Multiple matches found, using %s. Others: %s",
            json_path, ", ".join(str(c) for c in candidates[1:]),
        )

    logging.info("Generating HTML report from %s", json_path)
    try:
        out = generate_report(json_path, args.html_output)
        logging.info("HTML report written to %s (%d KB)",
                     out, out.stat().st_size // 1024)
        return 0
    except Exception:
        logging.exception("Failed to generate HTML report")
        return 1


def _vocabulary_stats(config: CrawlConfig) -> int:
    """Print vocabulary statistics and exit."""
    vocab = VocabularyStore(config.state_dir)
    stats = vocab.stats()

    print("Vocabulary Statistics")
    print("=" * 40)
    for key, value in stats.items():
        print(f"  {key}: {value}")
    print()

    for category in [
        "nav_link_patterns",
        "governing_body_names",
        "document_type_terms",
        "url_path_patterns",
    ]:
        print(f"Top 10 {category}:")
        for term, count in vocab.top_patterns(category, n=10):
            print(f"  {count:>4}x  {term}")
        print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
