"""Command-line interface for the WECANVOTE municipal crawler."""
from __future__ import annotations
import argparse
import json
import logging
import sys
from pathlib import Path

from crawler.config import CrawlConfig
from crawler.data.targets import load_targets, load_metadata
from crawler.data.schema import load_schema, validate_result
from crawler.pipeline.orchestrator import CrawlOrchestrator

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
        prog="wecanvote-crawl",
        description="WECANVOTE National Municipal Crawler",
    )

    # Target selection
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
        "--entity-type",
        type=str, nargs="+",
        help="Entity type(s) to filter (municipality, county, school_district, ...)",
    )

    # Pipeline control
    parser.add_argument(
        "--phase",
        type=str, nargs="+",
        choices=["discovery", "sitemap", "crawl", "platforms", "pdfs", "assemble"],
        help="Run only specific phases",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from last checkpoint",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without crawling",
    )

    # Limits
    parser.add_argument(
        "--max-pages",
        type=int, default=200,
        help="Max pages per entity (default: 200)",
    )
    parser.add_argument(
        "--max-pdfs",
        type=int, default=100,
        help="Max PDFs per entity (default: 100)",
    )
    parser.add_argument(
        "--max-tier",
        type=int, default=2, choices=[1, 2, 3],
        help="Maximum HTTP tier (1=requests, 2=tls_client, 3=playwright)",
    )

    # Paths
    parser.add_argument(
        "--targets",
        type=Path,
        help="Path to unified-crawl-targets.json",
    )
    parser.add_argument(
        "--schema",
        type=Path,
        help="Path to municipal-crawl-schema.json",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Output directory for state JSON files",
    )

    # Misc
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose logging",
    )
    parser.add_argument(
        "--validate",
        type=Path,
        help="Validate a result JSON file against schema and exit",
    )
    parser.add_argument(
        "--list-states",
        action="store_true",
        help="List available states and entity counts, then exit",
    )

    return parser


def main(argv: list[str] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # Configure logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    # Build config
    config = CrawlConfig(
        states=args.state,
        entity_types=args.entity_type,
        entity_names=args.entity,
        phases=args.phase,
        resume=args.resume,
        dry_run=args.dry_run,
        verbose=args.verbose,
        max_pages_per_entity=args.max_pages,
        max_pdfs_per_entity=args.max_pdfs,
        max_tier=args.max_tier,
    )
    if args.targets:
        config.targets_file = args.targets
    if args.schema:
        config.schema_file = args.schema
    if args.output_dir:
        config.output_dir = args.output_dir

    # --- Validate mode ---
    if args.validate:
        return _validate(args.validate, config)

    # --- List states mode ---
    if args.list_states:
        return _list_states(config)

    # --- Main crawl ---
    entities = load_targets(
        config.targets_file,
        states=config.states,
        entity_types=config.entity_types,
        entity_names=config.entity_names,
        web_only=True,
        active_only=True,
    )

    if not entities:
        logging.error("No entities match the given filters.")
        return 1

    logging.info(f"Loaded {len(entities)} entities to crawl")
    if config.dry_run:
        for e in entities:
            logging.info(f"  {e.state_code} | {e.entity_type:<20} | {e.name}")
        logging.info(f"Dry run: {len(entities)} entities would be crawled")
        return 0

    orchestrator = CrawlOrchestrator(config)
    results = orchestrator.crawl_entities(entities)
    orchestrator.write_state_results(results, entities)

    logging.info(f"Crawl complete: {len(results)} entities processed")
    return 0


def _validate(path: Path, config: CrawlConfig) -> int:
    """Validate a result JSON file against the schema."""
    schema = load_schema(config.schema_file)
    with open(path, "r") as f:
        data = json.load(f)

    # Handle both single-entity and state-file formats
    entities = data.get("entities", [data])
    total_errors = 0
    for i, entity in enumerate(entities):
        name = entity.get("entity_identity", {}).get("name", f"entity[{i}]")
        errors = validate_result(entity, schema)
        if errors:
            total_errors += len(errors)
            for err in errors:
                logging.error(f"  {name}: {err}")
        else:
            logging.info(f"  {name}: VALID")

    if total_errors:
        logging.error(f"Validation failed: {total_errors} errors")
        return 1
    logging.info("Validation passed")
    return 0


def _list_states(config: CrawlConfig) -> int:
    """List available states and entity counts."""
    metadata = load_metadata(config.targets_file)
    by_state = metadata.get("entities_by_state", {})
    total = metadata.get("total_entities", 0)
    with_web = metadata.get("entities_with_web", 0)

    print(f"Total entities: {total}")
    print(f"With web address: {with_web}")
    print(f"States: {len(by_state)}")
    print()
    print(f"{'State':<8} {'Count':>5}")
    print("-" * 15)
    for state in sorted(by_state):
        print(f"{state:<8} {by_state[state]:>5}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
