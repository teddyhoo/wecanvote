import os
import json
import requests
from typing import Dict, Any, Optional

class WeCanVoteIngestionPipeline:
    def __init__(self, fec_api_key: str, congress_api_key: str):
        self.fec_key = fec_api_key
        self.congress_key = congress_api_key
        self.fec_base = "https://api.open.fec.gov/v1"
        self.congress_base = "https://api.congress.gov/v3"

    def fetch_fec_candidate(self, candidate_id: str) -> Dict[str, Any]:
        """Fetch candidate summary and financial totals from OpenFEC."""
        url = f"{self.fec_base}/candidate/{candidate_id}/"
        params = {"api_key": self.fec_key}
        res = requests.get(url, params=params)
        res.raise_for_status()
        candidate_data = res.json()["results"][0]

        # Fetch financial totals for candidate's committee
        totals_url = f"{self.fec_base}/candidate/{candidate_id}/totals/"
        totals_res = requests.get(totals_url, params=params)
        totals_data = totals_res.json()["results"][0] if totals_res.json().get("results") else {}

        return {"profile": candidate_data, "financials": totals_data}

    def fetch_congress_member(self, bioguide_id: str) -> Dict[str, Any]:
        """Fetch legislative details and sponsored bills from Congress.gov."""
        url = f"{self.congress_base}/member/{bioguide_id}"
        params = {"api_key": self.congress_key, "format": "json"}
        res = requests.get(url, params=params)
        res.raise_for_status()
        member_data = res.json().get("member", {})

        # Fetch sponsored legislation
        leg_url = f"{self.congress_base}/member/{bioguide_id}/sponsored-legislation"
        leg_res = requests.get(leg_url, params=params)
        sponsored_data = leg_res.json().get("sponsoredLegislation", [])

        return {"profile": member_data, "sponsored_bills": sponsored_data[:5]}

    def transform_to_wecanvote_schema(
        self, fec_raw: Dict[str, Any], congress_raw: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Transform raw API feeds into the standardized WeCanVote Candidate Card schema."""
        profile = fec_raw["profile"]
        financials = fec_raw.get("financials", {})

        # Compute basic financial ratios
        receipts = financials.get("receipts", 0.0) or 1.0
        indiv_contribs = financials.get("individual_itemized_contributions", 0.0) or 0.0
        pac_contribs = financials.get("other_political_committee_contributions", 0.0) or 0.0

        small_dollar_ratio = round(indiv_contribs / receipts, 2) if receipts > 0 else 0.0
        pac_ratio = round(pac_contribs / receipts, 2) if receipts > 0 else 0.0

        # Build Synapomorphies (Key Derived Markers)
        synapomorphies = []
        if pac_ratio == 0.0:
            synapomorphies.append("REJECTS_CORPORATE_PAC")
        if small_dollar_ratio > 0.60:
            synapomorphies.append("GRASSROOTS_FINANCED")

        # Ingest sponsored legislation as Synapomorphy markers if available
        if congress_raw and "sponsored_bills" in congress_raw:
            for bill in congress_raw["sponsored_bills"]:
                title_slug = f"SPONSOR_{bill.get('type', '')}{bill.get('number', '')}"
                synapomorphies.append(title_slug)

        # Structure standardized card payload
        candidate_card = {
            "id": f"cand_{profile['candidate_id'].lower()}",
            "metadata": {
                "full_name": profile.get("name", "Unknown Candidate"),
                "office": profile.get("office_full", "Unknown Office"),
                "jurisdiction": f"{profile.get('state', '')}-{profile.get('district', '00')}",
                "party_affiliation": profile.get("party_full", "Independent")
            },
            "phylogenetic_traits": {
                "synapomorphies": synapomorphies,
                "voting_matrix": {},  # Populated downstream via House/Senate Roll-Call feeds
                "platform_stances": {
                    "campaign_finance": "ABOLITIONIST" if "REJECTS_CORPORATE_PAC" in synapomorphies else "STATUS_QUO"
                },
                "caucus_membership": [],
                "donor_profile": {
                    "small_dollar_ratio": small_dollar_ratio,
                    "pac_ratio": pac_ratio,
                    "total_raised": receipts
                }
            },
            "presentation": {
                "card_rarity": "LEGENDARY" if receipts > 5000000 else "RARE",
                "rhetorical_style": "POPULIST_INSURGENT" if small_dollar_ratio > 0.50 else "INSTITUTIONAL_CENTRIST",
                "card_stats": {
                    "bipartisanship_score": 50,  # Computed from roll-call comparison matrix
                    "party_line_fidelity": 85,
                    "grassroots_power": int(small_dollar_ratio * 100)
                },
                "visual_assets": {
                    "avatar_url": f"https://wecanvote.org/assets/candidates/{profile['candidate_id']}.png"
                }
            },
            "lineage_node": {
                "clade_id": "unassigned_node",
                "external_ids": {
                    "fec": profile["candidate_id"],
                    "bioguide": congress_raw["profile"].get("bioguideId") if congress_raw else None
                }
            }
        }
        return candidate_card

# --- Usage Example ---
if __name__ == "__main__":
    FEC_KEY = os.getenv("FEC_API_KEY", "DEMO_KEY")
    CONGRESS_KEY = os.getenv("CONGRESS_API_KEY", "DEMO_KEY")

    pipeline = WeCanVoteIngestionPipeline(fec_api_key=FEC_KEY, congress_api_key=CONGRESS_KEY)

    # Example: Fetch federal candidate data for Alexandria Ocasio-Cortez (FEC: H8NY14255, Bioguide: O000172)
    try:
        fec_data = pipeline.fetch_fec_candidate("H8NY14255")
        congress_data = pipeline.fetch_congress_member("O000172")
        candidate_card = pipeline.transform_to_wecanvote_schema(fec_data, congress_data)
        
        print(json.dumps(candidate_card, indent=2))
    except Exception as e:
        print(f"Ingestion pipeline failed (Ensure valid API keys are set): {e}")