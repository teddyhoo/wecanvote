"""In-memory voting data index and search service.

Loads the 190MB virginia-ga-voting-records.json at startup and builds
indices for fast lookups by member, bill, roll call, and text search.
"""
import json
import re
from pathlib import Path


def _norm_session(code):
    """Convert 5-digit blob session codes to 3-digit legacy format."""
    code = str(code)
    if len(code) == 5 and code[:2] == '20':
        return code[2:]
    return code


class VotingService:
    def __init__(self):
        self.members = {}           # member_no -> member summary
        self.member_votes = {}      # member_no -> list of votes
        self.roll_calls = {}        # "session:vote_ref_id" -> roll call details
        self.bills = {}             # "session:bill_id" -> list of roll call keys
        self.bill_index = []        # sorted list for text search
        self.party_lookup = {}      # member_no -> party
        self.summary = {}           # aggregate stats from JSON
        self.sessions_covered = []

    def load(self, voting_path: str, party_path: str):
        """Load voting records and party lookup, build indices."""
        voting_path = Path(voting_path)
        party_path = Path(party_path)

        # Load party lookup
        if party_path.exists():
            with open(party_path) as f:
                self.party_lookup = json.load(f)

        # Load voting records
        with open(voting_path) as f:
            data = json.load(f)

        self.summary = data.get("summary", {})
        self.sessions_covered = data.get("sessions_covered", [])

        for member in data.get("members", []):
            mno = member["member_no"]
            name = member["name"]
            chamber = member["chamber"]
            vs = member.get("voting_summary", {})
            party = self.party_lookup.get(mno, "?")

            self.members[mno] = {
                "member_no": mno,
                "name": name,
                "chamber": chamber,
                "party": party,
                "sessions": [_norm_session(s) for s in member.get("sessions", [])],
                "total_roll_calls": vs.get("total_roll_calls", 0),
                "yea": vs.get("yea", 0),
                "nay": vs.get("nay", 0),
                "abstain": vs.get("abstain", 0),
                "not_voting": vs.get("not_voting", 0),
                "participation_rate": vs.get("participation_rate", 0),
            }

            votes = member.get("votes", [])
            # Normalize session codes from 5-digit to 3-digit
            for vote in votes:
                vote["session"] = _norm_session(vote["session"])
            self.member_votes[mno] = votes

            for vote in votes:
                session = vote["session"]
                vref = vote["vote_ref_id"]
                rc_key = f"{session}:{vref}"

                if rc_key not in self.roll_calls:
                    bill_id = vote.get("bill_id", "")
                    self.roll_calls[rc_key] = {
                        "session": session,
                        "vote_ref_id": vref,
                        "bill_id": bill_id,
                        "bill_description": vote.get("bill_description", ""),
                        "date": vote.get("date", ""),
                        "action": vote.get("action", ""),
                        "votes": {},
                    }
                    # Index by bill
                    bill_key = f"{session}:{bill_id}"
                    if bill_key not in self.bills:
                        self.bills[bill_key] = []
                    self.bills[bill_key].append(rc_key)

                self.roll_calls[rc_key]["votes"][mno] = vote["vote"]

        # Build text search index
        seen_bills = set()
        for bill_key, rc_keys in self.bills.items():
            session, bill_id = bill_key.split(":", 1)
            if not bill_id:
                continue
            rc = self.roll_calls[rc_keys[0]]
            entry_key = f"{session}:{bill_id}"
            if entry_key in seen_bills:
                continue
            seen_bills.add(entry_key)
            self.bill_index.append({
                "bill_id": bill_id,
                "session": session,
                "description": rc["bill_description"],
                "date": rc["date"],
                "search_text": f"{bill_id} {rc['bill_description']}".lower(),
            })
        self.bill_index.sort(key=lambda x: (x["session"], x["bill_id"]))

    def get_stats(self) -> dict:
        return {
            "total_members": len(self.members),
            "total_roll_calls": len(self.roll_calls),
            "total_bills": len(self.bill_index),
            "sessions_covered": self.sessions_covered,
            **self.summary,
        }

    def list_members(self) -> list:
        return sorted(self.members.values(), key=lambda m: m["name"])

    def get_member(self, member_no: str) -> dict | None:
        return self.members.get(member_no)

    def get_member_votes(self, member_no: str, session: str | None = None,
                         page: int = 1, per_page: int = 50) -> dict:
        votes = self.member_votes.get(member_no, [])
        if session:
            votes = [v for v in votes if v["session"] == session]

        total = len(votes)
        start = (page - 1) * per_page
        end = start + per_page
        page_votes = votes[start:end]

        # Enrich with party data
        results = []
        for v in page_votes:
            results.append({
                "session": v["session"],
                "vote_ref_id": v["vote_ref_id"],
                "bill_id": v.get("bill_id", ""),
                "bill_description": v.get("bill_description", ""),
                "date": v.get("date", ""),
                "action": v.get("action", ""),
                "vote": v["vote"],
            })

        return {
            "total": total,
            "page": page,
            "per_page": per_page,
            "results": results,
        }

    def search_bills(self, q: str | None = None, session: str | None = None,
                     page: int = 1, per_page: int = 50) -> dict:
        results = self.bill_index

        if session:
            results = [b for b in results if b["session"] == session]

        if q:
            q_lower = q.lower()
            results = [b for b in results if q_lower in b["search_text"]]

        total = len(results)
        start = (page - 1) * per_page
        end = start + per_page
        page_results = results[start:end]

        enriched = []
        for b in page_results:
            bill_key = f"{b['session']}:{b['bill_id']}"
            rc_keys = self.bills.get(bill_key, [])
            # Use first roll call for summary stats
            if rc_keys:
                rc = self.roll_calls[rc_keys[0]]
                ry, rn, dy, dn, total_y, total_n = 0, 0, 0, 0, 0, 0
                for mno, vote in rc["votes"].items():
                    party = self.party_lookup.get(mno, "?")
                    if vote == "Y":
                        total_y += 1
                        if party == "R": ry += 1
                        elif party == "D": dy += 1
                    elif vote == "N":
                        total_n += 1
                        if party == "R": rn += 1
                        elif party == "D": dn += 1
                enriched.append({
                    "bill_id": b["bill_id"],
                    "session": b["session"],
                    "description": b["description"],
                    "date": b["date"],
                    "action": rc["action"],
                    "yea": total_y,
                    "nay": total_n,
                    "r_yea": ry, "r_nay": rn,
                    "d_yea": dy, "d_nay": dn,
                    "roll_calls": len(rc_keys),
                })

        return {
            "total": total,
            "page": page,
            "per_page": per_page,
            "results": enriched,
        }

    def get_bill_detail(self, session: str, bill_id: str) -> dict | None:
        bill_key = f"{session}:{bill_id}"
        rc_keys = self.bills.get(bill_key)
        if not rc_keys:
            return None

        roll_calls = []
        for rc_key in rc_keys:
            rc = self.roll_calls[rc_key]
            member_votes = []
            ry, rn, dy, dn = 0, 0, 0, 0
            for mno, vote in rc["votes"].items():
                party = self.party_lookup.get(mno, "?")
                name = self.members.get(mno, {}).get("name", mno)
                chamber = self.members.get(mno, {}).get("chamber", "")
                member_votes.append({
                    "member_no": mno,
                    "name": name,
                    "party": party,
                    "chamber": chamber,
                    "vote": vote,
                })
                if vote == "Y":
                    if party == "R": ry += 1
                    elif party == "D": dy += 1
                elif vote == "N":
                    if party == "R": rn += 1
                    elif party == "D": dn += 1

            member_votes.sort(key=lambda x: x["name"])
            roll_calls.append({
                "vote_ref_id": rc["vote_ref_id"],
                "date": rc["date"],
                "action": rc["action"],
                "r_yea": ry, "r_nay": rn,
                "d_yea": dy, "d_nay": dn,
                "member_votes": member_votes,
            })

        return {
            "bill_id": bill_id,
            "session": session,
            "description": roll_calls[0]["action"] if roll_calls else "",
            "roll_calls": roll_calls,
        }

    def get_roll_call(self, session: str, vote_ref_id: str) -> dict | None:
        rc_key = f"{session}:{vote_ref_id}"
        rc = self.roll_calls.get(rc_key)
        if not rc:
            return None

        member_votes = []
        for mno, vote in rc["votes"].items():
            party = self.party_lookup.get(mno, "?")
            name = self.members.get(mno, {}).get("name", mno)
            chamber = self.members.get(mno, {}).get("chamber", "")
            member_votes.append({
                "member_no": mno,
                "name": name,
                "party": party,
                "chamber": chamber,
                "vote": vote,
            })
        member_votes.sort(key=lambda x: x["name"])

        return {
            "vote_ref_id": vote_ref_id,
            "session": session,
            "bill_id": rc["bill_id"],
            "bill_description": rc["bill_description"],
            "date": rc["date"],
            "action": rc["action"],
            "member_votes": member_votes,
        }
