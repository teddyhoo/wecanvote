#!/usr/bin/env python3
"""Zoning Analysis CLI — download, parse, extract, and build timelines.

Usage:
    # Full pipeline for all VA entities with zoning documents
    python3 zoning-analysis.py --state VA

    # Specific entity
    python3 zoning-analysis.py --entity "COUNTY OF BUCKINGHAM"

    # Download only / parse only
    python3 zoning-analysis.py --state VA --download-only
    python3 zoning-analysis.py --state VA --parse-only

    # Run enhanced discovery first
    python3 zoning-analysis.py --state VA --enhanced-crawl
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

# Project root is the directory containing this script
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from crawler.config import CrawlConfig
from crawler.data.entity import EntityTarget
from crawler.zoning.downloader import ZoningDownloader
from crawler.zoning.pdf_parser import parse_pdf
from crawler.zoning.matter_extractor import extract_matter
from crawler.zoning.timeline_builder import TimelineBuilder

log = logging.getLogger("zoning-analysis")


def setup_logging(verbose: bool = False) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def load_entities(
    config: CrawlConfig,
    *,
    state: str | None = None,
    entity_name: str | None = None,
) -> list[EntityTarget]:
    """Load entities from the unified targets file."""
    targets_file = config.targets_file
    if not targets_file.exists():
        log.error("Targets file not found: %s", targets_file)
        return []

    with open(targets_file, "r", encoding="utf-8") as f:
        raw = json.load(f)

    entities = []
    items = raw if isinstance(raw, list) else raw.get("entities", [])
    for entry in items:
        et = EntityTarget.from_dict(entry)
        if state and et.state_code != state.upper():
            continue
        if entity_name and et.name != entity_name:
            continue
        entities.append(et)

    log.info("Loaded %d entities", len(entities))
    return entities


def load_probe_inventory(config: CrawlConfig, entity: EntityTarget) -> list[dict]:
    """Load document inventory from probe state for an entity."""
    state_dir = config.state_dir
    # Check all probe state files
    for state_file in sorted(state_dir.glob("probe_state_*.json"), reverse=True):
        try:
            with open(state_file, "r", encoding="utf-8") as f:
                state_data = json.load(f)
            # State may nest entities under "entities" key or at top level
            entities_map = state_data.get("entities", state_data)
            if not isinstance(entities_map, dict):
                continue
            entity_state = entities_map.get(entity.census_id, {})
            if not isinstance(entity_state, dict):
                continue
            docs = entity_state.get("document_inventory", [])
            if docs:
                return docs
        except (json.JSONDecodeError, OSError):
            continue
    return []


def run_download(
    config: CrawlConfig,
    entities: list[EntityTarget],
) -> dict[str, list[dict]]:
    """Download zoning PDFs for all entities."""
    downloader = ZoningDownloader(
        config.cache_dir,
        user_agent=config.user_agent,
        download_timeout=config.download_timeout,
        min_size=config.min_pdf_size,
    )

    results: dict[str, list[dict]] = {}
    for entity in entities:
        inventory = load_probe_inventory(config, entity)
        if not inventory:
            log.info("No probe inventory for %s — skipping", entity.name)
            continue

        manifest = downloader.download_for_entity(
            entity.slug, inventory,
        )
        results[entity.slug] = manifest

    return results


def run_parse(
    config: CrawlConfig,
    entities: list[EntityTarget],
) -> dict[str, list]:
    """Parse downloaded zoning PDFs."""
    results: dict[str, list] = {}

    for entity in entities:
        pdf_dir = config.cache_dir / entity.slug / "zoning-pdfs"
        if not pdf_dir.is_dir():
            continue

        manifest_path = pdf_dir / "manifest.json"
        if not manifest_path.exists():
            continue

        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = json.load(f)

        parsed_docs = []
        for url, entry in manifest.items():
            if entry.get("status") != "ok":
                continue
            local_path = entry.get("local_path", "")
            if not local_path or not Path(local_path).exists():
                continue

            parsed = parse_pdf(local_path, source_url=url)
            if parsed.parse_error:
                log.warning("  Parse error for %s: %s", url, parsed.parse_error)
            elif parsed.is_image_only:
                log.warning("  Image-only PDF (no text): %s", url)
            else:
                log.info(
                    "  Parsed: %s (%d pages, %d sections, %d tables)",
                    Path(local_path).name,
                    parsed.page_count,
                    len(parsed.sections),
                    len(parsed.tables),
                )
            parsed_docs.append((entry, parsed))

        results[entity.slug] = parsed_docs
        log.info("Parsed %d PDFs for %s", len(parsed_docs), entity.name)

    return results


def run_extract_and_timeline(
    config: CrawlConfig,
    entities: list[EntityTarget],
    parsed_results: dict[str, list],
) -> dict[str, list[dict]]:
    """Extract matters and build timelines."""
    timeline_results: dict[str, list[dict]] = {}

    for entity in entities:
        slug = entity.slug
        parsed_docs = parsed_results.get(slug, [])
        if not parsed_docs:
            continue

        # Load meetings data for cross-referencing
        meetings = _load_meetings(config, entity)

        matters = []
        for entry, parsed in parsed_docs:
            if parsed.parse_error or parsed.is_image_only:
                continue

            matter = extract_matter(
                parsed,
                entity_name=entity.name,
                entity_state=entity.state_code,
                entity_census_id=entity.census_id,
                source_meeting_date=entry.get("source_meeting_date", ""),
                source_body=entry.get("source_body", ""),
            )
            if matter:
                matters.append(matter)

        log.info("Extracted %d matters for %s", len(matters), entity.name)

        if matters:
            builder = TimelineBuilder(config.output_dir, state_code=entity.state_code)
            timeline = builder.build_entity_timeline(slug, matters, meetings)
            timeline_results[slug] = timeline

    return timeline_results


def _load_meetings(config: CrawlConfig, entity: EntityTarget) -> dict[str, list[dict]]:
    """Load meetings from probe state for cross-referencing."""
    state_dir = config.state_dir
    for state_file in sorted(state_dir.glob("probe_state_*.json"), reverse=True):
        try:
            with open(state_file, "r", encoding="utf-8") as f:
                state_data = json.load(f)
            entities_map = state_data.get("entities", state_data)
            if not isinstance(entities_map, dict):
                continue
            entity_state = entities_map.get(entity.census_id, {})
            if not isinstance(entity_state, dict):
                continue
            meetings = entity_state.get("meetings", {})
            if meetings:
                return meetings
        except (json.JSONDecodeError, OSError):
            continue
    return {}


def run_enhanced_crawl(
    config: CrawlConfig,
    entities: list[EntityTarget],
) -> None:
    """Run enhanced crawl strategies for entities with no documents."""
    from crawler.probe.probe_pipeline import ProbeConfig, DeepCrawlProbe

    probe_config = ProbeConfig(
        crawl_config=config,
        download=True,
        run_id="zoning-enhanced",
    )
    probe = DeepCrawlProbe(probe_config)

    try:
        # Filter to entities that might need enhanced crawling
        targets = [e for e in entities if e.has_web]
        if targets:
            probe.probe_entities(targets)
    finally:
        probe.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Zoning Analysis — download, parse, extract, and build timelines",
    )
    parser.add_argument("--state", type=str, default="VA", help="State code (default: VA)")
    parser.add_argument("--entity", type=str, default=None, help="Specific entity name")
    parser.add_argument("--download-only", action="store_true", help="Only download PDFs")
    parser.add_argument("--parse-only", action="store_true", help="Only parse already-downloaded PDFs")
    parser.add_argument("--enhanced-crawl", action="store_true", help="Run enhanced crawl first")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose logging")

    args = parser.parse_args()
    setup_logging(args.verbose)

    config = CrawlConfig()
    entities = load_entities(config, state=args.state, entity_name=args.entity)

    if not entities:
        log.error("No entities found for state=%s entity=%s", args.state, args.entity)
        sys.exit(1)

    log.info("=" * 60)
    log.info("ZONING ANALYSIS PIPELINE")
    log.info("State: %s | Entities: %d", args.state, len(entities))
    log.info("=" * 60)

    # Step 0: Enhanced crawl (optional)
    if args.enhanced_crawl:
        log.info("Step 0: Running enhanced crawl strategies...")
        run_enhanced_crawl(config, entities)

    # Step 1: Download
    if not args.parse_only:
        log.info("Step 1: Downloading zoning PDFs...")
        download_results = run_download(config, entities)
        total_downloaded = sum(
            len([e for e in m if e.get("status") == "ok"])
            for m in download_results.values()
        )
        log.info("Downloaded %d total PDFs", total_downloaded)

        if args.download_only:
            log.info("Download-only mode — stopping here.")
            return

    # Step 2: Parse
    log.info("Step 2: Parsing PDFs with pdfplumber...")
    parsed_results = run_parse(config, entities)
    total_parsed = sum(len(v) for v in parsed_results.values())
    log.info("Parsed %d total PDFs", total_parsed)

    if args.parse_only:
        log.info("Parse-only mode — stopping here.")
        return

    # Step 3: Extract + Timeline
    log.info("Step 3: Extracting matters and building timelines...")
    timeline_results = run_extract_and_timeline(config, entities, parsed_results)

    # Summary
    log.info("=" * 60)
    log.info("ZONING ANALYSIS COMPLETE")
    total_matters = sum(len(v) for v in timeline_results.values())
    log.info("Entities processed: %d", len(entities))
    log.info("Entities with matters: %d", len(timeline_results))
    log.info("Total matters extracted: %d", total_matters)
    log.info(
        "Output: %s/zoning-analysis/%s/",
        config.output_dir, args.state.lower(),
    )
    log.info("=" * 60)


if __name__ == "__main__":
    main()
