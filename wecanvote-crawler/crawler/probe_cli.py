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
        "--download",
        action="store_true",
        help="Download priority documents (default: probe-only)",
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
