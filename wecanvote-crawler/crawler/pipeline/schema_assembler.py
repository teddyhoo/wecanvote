"""Schema assembler: maps crawl data to 14-section schema output."""
from __future__ import annotations
from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

from crawler.data.entity import EntityTarget
from crawler.data.schema import build_empty_scaffold


def deep_merge(base: dict, overlay: dict) -> dict:
    """Recursively merge overlay into base, preferring overlay values.

    - dicts are merged recursively
    - lists are concatenated (deduplicated by str representation)
    - scalars from overlay overwrite base
    - None in overlay does NOT overwrite existing values in base
    """
    result = deepcopy(base)
    for key, value in overlay.items():
        if value is None:
            continue
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        elif key in result and isinstance(result[key], list) and isinstance(value, list):
            # Concatenate and deduplicate
            seen = {str(item) for item in result[key]}
            for item in value:
                if str(item) not in seen:
                    result[key].append(item)
                    seen.add(str(item))
        else:
            result[key] = deepcopy(value)
    return result


class SchemaAssembler:
    """Assemble crawl results into schema-compliant output.

    Takes an EntityTarget and a list of adapter result dicts,
    deep-merges them into a scaffold, and returns the final entity output.
    """

    def __init__(self, schema: dict):
        self.schema = schema

    def assemble(
        self,
        entity: EntityTarget,
        adapter_results: list[dict[str, Any]],
        *,
        crawl_notes: str = "",
    ) -> dict:
        """Build the final schema-compliant dict for one entity.

        Args:
            entity: The entity being crawled.
            adapter_results: List of partial dicts from adapters.
            crawl_notes: Free-text notes about the crawl.

        Returns:
            Complete dict matching the municipal-crawl-schema.json.
        """
        # Start with empty scaffold
        output = build_empty_scaffold(self.schema)

        # Set entity identity from target data
        output["entity_identity"] = {
            "census_id": entity.census_id,
            "name": entity.name,
            "state": entity.state_code,
            "state_name": entity.state_name,
            "entity_type": entity.entity_type,
            "entity_subtype": None,
            "population": entity.population,
            "web_address": entity.web_address,
            "fips_state": None,
            "fips_county": None,
            "fips_place": None,
            "county_area": entity.county_area,
            "selection_role": entity.selection_role,
            "function_code": None,
        }

        # Set crawl metadata
        output.setdefault("site_metadata", {})["last_crawled"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        output.setdefault("site_metadata", {})["ssl_enabled"] = (
            entity.web_address.startswith("https://") if entity.web_address else False
        )

        # Deep-merge all adapter results
        for result in adapter_results:
            output = deep_merge(output, result)

        # Set crawl notes
        if crawl_notes:
            output["crawl_notes"] = crawl_notes

        return output
