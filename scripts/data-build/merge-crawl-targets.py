#!/usr/bin/env python3
"""
merge-crawl-targets.py
Merge tier1-sample-set.json and tier2-special-districts-sample.json
into a single unified-crawl-targets.json file.
"""

import json
from datetime import datetime, timezone
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
TIER1_PATH = str(ROOT / "tier1-sample-set.json")
TIER2_PATH = str(ROOT / "tier2-special-districts-sample.json")
OUTPUT_PATH = str(ROOT / "unified-crawl-targets.json")

# Map tier-2 function codes to normalised entity_type values
FUNCTION_TO_TYPE = {
    "52 - LIBRARIES":                       "library_district",
    "91 - WATER SUPPLY UTILITY":            "water_utility",
    "80 - SEWERAGE":                        "sewer_district",
    "98 - SEWERAGE AND WATER SUPPLY":       "water_sewer",
    "94 - PUBLIC MASS TRANSIT UTILITY":     "transit_authority",
    "61 - PARKS AND RECREATION":            "parks_recreation",
    "24 - LOCAL FIRE PROTECTION":           "fire_district",
    "50 - HOUSING AND COMMUNITY DEVELOPMENT": "housing_authority",
    "32 - HEALTH":                          "health_district",
    "40 - HOSPITALS":                       "hospital_district",
    "01 - AIR TRANSPORTATION":              "airport_authority",
    "87 - SEA AND INLAND PORT FACILITIES":  "port_authority",
}

# State code -> state name lookup (built from tier-1 data)
STATE_NAMES: dict[str, str] = {}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _has_web(entity: dict) -> bool:
    """Return True if the entity has a non-empty web_address."""
    addr = entity.get("web_address")
    return addr is not None and addr != "" and addr != "null"


def normalise_tier1(entity: dict) -> dict:
    """Return a copy of a tier-1 entity with a consistent key set."""
    return {
        "census_id":      entity.get("census_id"),
        "name":           entity.get("name"),
        "entity_type":    entity.get("entity_type"),
        "selection_role":  entity.get("selection_role"),
        "state_code":     entity.get("state_code"),
        "state_name":     entity.get("state_name"),
        "county_area":    entity.get("county_area"),
        "web_address":    entity.get("web_address"),
        "population":     entity.get("population"),
        "active":         entity.get("active", True),
        "source_tier":    1,
    }


def flatten_tier2_special(state_code: str, function_key: str, entity: dict) -> dict:
    """Convert one tier-2 special-district record into a unified entity."""
    entity_type = FUNCTION_TO_TYPE.get(function_key)
    if entity_type is None:
        # Fallback: slugify the function name
        entity_type = function_key.split(" - ", 1)[-1].lower().replace(" ", "_")

    return {
        "census_id":      entity.get("census_id"),
        "name":           entity.get("name"),
        "entity_type":    entity_type,
        "selection_role":  function_key,
        "state_code":     state_code,
        "state_name":     STATE_NAMES.get(state_code, state_code),
        "county_area":    entity.get("county_area"),
        "web_address":    entity.get("web_address"),
        "population":     None,
        "active":         entity.get("active") in (True, "Y", "y", 1, "1"),
        "source_tier":    2,
    }


def flatten_tier2_school(state_code: str, size_key: str, entity: dict) -> dict:
    """Convert one tier-2 school-district record into a unified entity."""
    return {
        "census_id":      entity.get("census_id"),
        "name":           entity.get("name"),
        "entity_type":    "school_district",
        "selection_role":  f"{size_key}_school_district",
        "state_code":     state_code,
        "state_name":     STATE_NAMES.get(state_code, state_code),
        "county_area":    entity.get("county_area"),
        "web_address":    entity.get("web_address"),
        "population":     None,
        "enrollment":     entity.get("enrollment"),
        "active":         True,
        "source_tier":    2,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    # --- Load inputs -------------------------------------------------------
    with open(TIER1_PATH, "r", encoding="utf-8") as f:
        tier1_data = json.load(f)

    with open(TIER2_PATH, "r", encoding="utf-8") as f:
        tier2_data = json.load(f)

    # Build state_code -> state_name map from tier-1
    for ent in tier1_data["entities"]:
        sc = ent.get("state_code")
        sn = ent.get("state_name")
        if sc and sn:
            STATE_NAMES[sc] = sn

    # --- Flatten tier-1 ----------------------------------------------------
    tier1_entities = [normalise_tier1(e) for e in tier1_data["entities"]]
    tier1_count = len(tier1_entities)

    # --- Flatten tier-2 ----------------------------------------------------
    tier2_entities: list[dict] = []

    for state_code, state_data in tier2_data.get("states", {}).items():
        # Special districts
        for function_key, entity in state_data.get("special_districts", {}).items():
            if isinstance(entity, list):
                for e in entity:
                    tier2_entities.append(
                        flatten_tier2_special(state_code, function_key, e)
                    )
            else:
                tier2_entities.append(
                    flatten_tier2_special(state_code, function_key, entity)
                )

        # School districts
        for size_key, entity in state_data.get("school_districts", {}).items():
            if isinstance(entity, list):
                for e in entity:
                    tier2_entities.append(
                        flatten_tier2_school(state_code, size_key, e)
                    )
            else:
                tier2_entities.append(
                    flatten_tier2_school(state_code, size_key, entity)
                )

    tier2_count = len(tier2_entities)

    # --- Deduplicate on census_id (tier-1 wins) ----------------------------
    seen_ids: set[str] = set()
    deduped: list[dict] = []
    duplicates_removed = 0

    # Add tier-1 first so they take priority
    for ent in tier1_entities:
        cid = ent["census_id"]
        if cid not in seen_ids:
            seen_ids.add(cid)
            deduped.append(ent)
        else:
            duplicates_removed += 1

    # Then tier-2
    for ent in tier2_entities:
        cid = ent["census_id"]
        if cid not in seen_ids:
            seen_ids.add(cid)
            deduped.append(ent)
        else:
            duplicates_removed += 1

    # --- Sort: state_code, then entity_type --------------------------------
    deduped.sort(key=lambda e: (e["state_code"] or "", e["entity_type"] or ""))

    # --- Compute metadata --------------------------------------------------
    entities_by_state = dict(Counter(e["state_code"] for e in deduped).most_common())
    # Sort by state code alphabetically for readability
    entities_by_state = dict(sorted(entities_by_state.items()))

    entities_by_type = dict(Counter(e["entity_type"] for e in deduped).most_common())
    entities_by_type = dict(sorted(entities_by_type.items()))

    entities_with_web = sum(1 for e in deduped if _has_web(e))
    entities_without_web = len(deduped) - entities_with_web

    metadata = {
        "generated":           datetime.now(timezone.utc).isoformat(),
        "total_entities":      len(deduped),
        "tier1_count":         tier1_count,
        "tier2_count":         tier2_count,
        "duplicates_removed":  duplicates_removed,
        "entities_by_state":   entities_by_state,
        "entities_by_type":    entities_by_type,
        "entities_with_web":   entities_with_web,
        "entities_without_web": entities_without_web,
    }

    # --- Build output ------------------------------------------------------
    output = {
        "metadata": metadata,
        "entities": deduped,
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    # --- Print summary -----------------------------------------------------
    print("=" * 70)
    print("  UNIFIED CRAWL TARGETS -- MERGE SUMMARY")
    print("=" * 70)
    print(f"  Generated:              {metadata['generated']}")
    print(f"  Tier-1 entities (in):   {tier1_count}")
    print(f"  Tier-2 entities (in):   {tier2_count}")
    print(f"  Duplicates removed:     {duplicates_removed}")
    print(f"  Total (output):         {metadata['total_entities']}")
    print(f"  With web address:       {entities_with_web}")
    print(f"  Without web address:    {entities_without_web}")
    print()

    print("  ENTITIES BY STATE:")
    print("  " + "-" * 40)
    for sc in sorted(entities_by_state):
        print(f"    {sc}:  {entities_by_state[sc]:>4}")
    print()

    print("  ENTITIES BY TYPE:")
    print("  " + "-" * 40)
    for etype in sorted(entities_by_type):
        print(f"    {etype:<25} {entities_by_type[etype]:>4}")
    print()
    print(f"  Output written to: {OUTPUT_PATH}")
    print("=" * 70)


if __name__ == "__main__":
    main()
