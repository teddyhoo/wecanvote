#!/usr/bin/env python3
"""Reclassify documents in existing manifests using the v2.0 ontology.

Reads all entity manifest.json files under crawl-results/zoning-crawl/,
re-runs the classifier on documents tagged as 'unknown' or 'other_zoning',
writes updated manifests back, and prints a before/after distribution report.

Usage:
    python scripts/reclassify_documents.py [--crawl-dir PATH] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

# Ensure the crawler package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from crawler.zoning_crawl.document_harvester import classify_zoning_document


def find_manifests(crawl_dir: Path) -> list[Path]:
    """Find all manifest.json files under the crawl directory."""
    return sorted(crawl_dir.rglob("manifest.json"))


def reclassify_manifest(
    manifest_path: Path,
    *,
    dry_run: bool = False,
) -> tuple[Counter, Counter]:
    """Reclassify unknown/other_zoning docs in a single manifest.

    Returns (before_counts, after_counts) for classification distribution.
    """
    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)

    documents = manifest.get("documents", [])
    before_counts: Counter = Counter()
    after_counts: Counter = Counter()
    changed = 0

    for doc in documents:
        old_cls = doc.get("classification", "unknown")
        before_counts[old_cls] += 1

        if old_cls in ("unknown", "other_zoning"):
            url = doc.get("url", "")
            link_text = doc.get("link_text", "")
            new_cls = classify_zoning_document(url, link_text)
            if new_cls != old_cls:
                doc["classification"] = new_cls
                changed += 1
            after_counts[new_cls] += 1
        else:
            after_counts[old_cls] += 1

    if changed > 0 and not dry_run:
        # Rebuild by_classification summary
        cls_counts: dict[str, int] = {}
        for doc in documents:
            cls = doc.get("classification", "unknown")
            cls_counts[cls] = cls_counts.get(cls, 0) + 1
        manifest["by_classification"] = cls_counts

        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

    return before_counts, after_counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Reclassify zoning documents using v2.0 ontology")
    parser.add_argument(
        "--crawl-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent.parent / "crawl-results" / "zoning-crawl",
        help="Root directory containing crawl results (default: crawl-results/zoning-crawl/)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Report changes without writing updated manifests",
    )
    args = parser.parse_args()

    crawl_dir = args.crawl_dir.resolve()
    if not crawl_dir.is_dir():
        print(f"Error: crawl directory not found: {crawl_dir}", file=sys.stderr)
        sys.exit(1)

    manifests = find_manifests(crawl_dir)
    if not manifests:
        print(f"No manifest.json files found under {crawl_dir}", file=sys.stderr)
        sys.exit(1)

    print(f"Found {len(manifests)} manifests under {crawl_dir}")
    if args.dry_run:
        print("DRY RUN — no files will be modified\n")

    total_before: Counter = Counter()
    total_after: Counter = Counter()
    total_docs = 0
    entities_changed = 0

    for manifest_path in manifests:
        entity = manifest_path.parent.name
        state = manifest_path.parent.parent.name
        before, after = reclassify_manifest(manifest_path, dry_run=args.dry_run)
        total_before += before
        total_after += after
        docs_in_entity = sum(before.values())
        total_docs += docs_in_entity

        entity_changed = before != after
        if entity_changed:
            entities_changed += 1
            before_unk = before.get("unknown", 0) + before.get("other_zoning", 0)
            after_unk = after.get("unknown", 0) + after.get("other_zoning", 0)
            recaptured = before_unk - after_unk
            print(f"  {state}/{entity}: {docs_in_entity} docs, {recaptured} reclassified")

    # ── Summary report ───────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("RECLASSIFICATION REPORT")
    print("=" * 70)
    print(f"Total documents:    {total_docs:,}")
    print(f"Entities processed: {len(manifests)}")
    print(f"Entities changed:   {entities_changed}")
    print()

    # Before / After comparison
    all_types = sorted(set(total_before.keys()) | set(total_after.keys()))

    print(f"{'Classification':<30} {'Before':>8} {'After':>8} {'Change':>8}")
    print("-" * 60)

    for cls_type in all_types:
        b = total_before[cls_type]
        a = total_after[cls_type]
        diff = a - b
        sign = "+" if diff > 0 else ""
        print(f"  {cls_type:<28} {b:>8,} {a:>8,} {sign}{diff:>7,}")

    print("-" * 60)

    # Key metrics
    before_unclassified = total_before["unknown"] + total_before["other_zoning"]
    after_unclassified = total_after["unknown"] + total_after["other_zoning"]

    if total_docs > 0:
        before_pct = before_unclassified / total_docs * 100
        after_pct = after_unclassified / total_docs * 100
    else:
        before_pct = after_pct = 0.0

    print(f"\nUnclassified (unknown + other_zoning):")
    print(f"  Before: {before_unclassified:,} ({before_pct:.1f}%)")
    print(f"  After:  {after_unclassified:,} ({after_pct:.1f}%)")
    print(f"  Recaptured: {before_unclassified - after_unclassified:,} documents")

    if args.dry_run:
        print("\n(DRY RUN — no files were modified)")


if __name__ == "__main__":
    main()
