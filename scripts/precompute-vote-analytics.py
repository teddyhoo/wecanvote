#!/usr/bin/env python3
"""
Precompute voting analytics from Virginia GA voting records.

Reads:
  - data/source/virginia-ga-voting-records.json (190MB)
  - data/officeholders-ga.json (party affiliations)

Outputs:
  - data/vote-summaries.json    (member aggregate stats with party)
  - data/party-deviations.json  (deviation analysis)
  - data/legislators-party-lookup.json (member_no -> party mapping)
"""
import json
import re
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
VOTING_FILE = os.path.join(BASE_DIR, 'data', 'source', 'virginia-ga-voting-records.json')
OFFICEHOLDERS_FILE = os.path.join(BASE_DIR, 'data', 'officeholders-ga.json')
DATA_DIR = os.path.join(BASE_DIR, 'data')

PARTY_LINE_THRESHOLD = 0.80

# Hardcoded party affiliations for former members not in current officeholders file.
FORMER_MEMBER_PARTIES = {
    "H0073": "R", "H0076": "D", "H0115": "R", "H0139": "R", "H0181": "R",
    "H0216": "R", "H0222": "D", "H0229": "D", "H0230": "R", "H0235": "R",
    "H0237": "R", "H0244": "R", "H0252": "R", "H0255": "R", "H0257": "R",
    "H0261": "R", "H0271": "D", "H0273": "D", "H0286": "D", "H0288": "D",
    "H0289": "D", "H0291": "R", "H0296": "D", "H0297": "D", "H0300": "R",
    "H0303": "D", "H0307": "D", "H0309": "R", "H0312": "R", "H0318": "D",
    "H0319": "D", "H0324": "D", "H0326": "R", "H0331": "D", "H0332": "R",
    "H0338": "R", "H0339": "R", "H0341": "R", "H0150": "R", "H0172": "D",
    "H0206": "R", "H0279": "R", "H0313": "R", "H0315": "R", "H0330": "D",
    "H0337": "R", "H0340": "D", "H0346": "R", "H0350": "R", "H0352": "R",
    "H0358": "R", "H0359": "R", "H0363": "R", "H0367": "R", "H0372": "D",
    "H0373": "R", "H0376": "R", "H0379": "R", "S0108": "D", "S0117": "D",
    "S0130": "D", "S0017": "D", "S0026": "R", "S0032": "D", "S0045": "D",
    "S0046": "R", "S0047": "R", "S0059": "R", "S0071": "D", "S0076": "D",
    "S0079": "R", "S0085": "D", "S0088": "R", "S0090": "R", "S0092": "D",
    "S0095": "R", "S0097": "R", "S0099": "R", "S0102": "D", "S0103": "D",
    "S0104": "D", "S0107": "D", "S0109": "R", "S0110": "D", "S0123": "R",
    "S0128": "D",
    # 2025-2027 session members
    "H0259": "R", "H0262": "R", "H0269": "D", "H0284": "D", "H0342": "R",
    "H0360": "D", "H0385": "D", "H0386": "D", "H0387": "D", "H0388": "D",
    "H0389": "D", "H0390": "R", "H0391": "D", "H0392": "D", "H0393": "D",
    "H0394": "R", "H0395": "D", "H0396": "D", "H0397": "D", "H0398": "R",
    "H0399": "D", "H0400": "D", "H0401": "R", "H0402": "D", "H0403": "D",
    "H0404": "D", "H0405": "D", "H0406": "D", "H0407": "R",
    "S0132": "R", "S0133": "D", "S0134": "D", "S0135": "D",
}


def normalize_session_code(code):
    """Convert 5-digit blob session codes to 3-digit legacy format.
    e.g. '20251' -> '251', '20262' -> '262'. 3-digit codes pass through."""
    code = str(code)
    if len(code) == 5 and code[:2] == '20':
        return code[2:]  # 20251 -> 251, 20261 -> 261, 20262 -> 262
    return code


def sanitize_str(s):
    if not isinstance(s, str):
        return s
    return s.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ').strip()


def normalize_name_key(last, first):
    last = re.sub(r'[^a-z ]', '', last.lower()).strip()
    first = re.sub(r'[^a-z]', '', first.lower()).strip()
    return f"{last} {first}"


def build_party_lookup(officeholders_data):
    party_by_name = {}
    ga = officeholders_data.get('general_assembly', {})
    for chamber_key in ['senate', 'house_of_delegates']:
        chamber = ga.get(chamber_key, {})
        for member in chamber.get('members', []):
            name = member['name']
            party = member['party']
            words = name.strip().split()
            if len(words) < 2:
                continue
            suffixes = {'jr', 'jr.', 'sr', 'sr.', 'iii', 'ii', 'iv', 'v'}
            last_idx = len(words) - 1
            while last_idx > 0 and words[last_idx].lower().rstrip('.') in suffixes:
                last_idx -= 1
            last = words[last_idx]
            first = words[0]
            key = normalize_name_key(last, first)
            party_by_name[key] = party
            last_clean = re.sub(r'[^a-z]', '', last.lower())
            if 'last:' + last_clean not in party_by_name:
                party_by_name['last:' + last_clean] = party
            else:
                existing = party_by_name.get('last:' + last_clean)
                if existing and existing != party:
                    party_by_name['last:' + last_clean] = None
    return party_by_name


def match_member_party(member_no, member_name, party_by_name):
    if member_no in FORMER_MEMBER_PARTIES:
        return FORMER_MEMBER_PARTIES[member_no]
    parts = member_name.split(',')
    if len(parts) < 2:
        return None
    last = parts[0].strip()
    first_parts = parts[1].strip().split()
    first = first_parts[0] if first_parts else ''
    key = normalize_name_key(last, first)
    if key in party_by_name:
        return party_by_name[key]
    last_clean = re.sub(r'[^a-z]', '', last.lower())
    result = party_by_name.get('last:' + last_clean)
    if result:
        return result
    return None


def main():
    print("Loading voting records...")
    with open(VOTING_FILE, 'r') as f:
        voting_data = json.load(f)

    print("Loading officeholders...")
    with open(OFFICEHOLDERS_FILE, 'r') as f:
        officeholders = json.load(f)

    members = voting_data.get('members', [])
    print(f"Found {len(members)} members in voting records")

    # Build party lookup
    print("Building party lookup...")
    party_by_name = build_party_lookup(officeholders)

    # Assign parties and group votes
    member_parties = {}
    member_info = {}
    roll_calls = {}
    unmatched = []

    for member in members:
        mno = member['member_no']
        mname = member['name']
        chamber = member['chamber']
        member_info[mno] = {'name': mname, 'chamber': chamber}

        party = match_member_party(mno, mname, party_by_name)
        if party:
            member_parties[mno] = party
        else:
            unmatched.append((mno, mname))

        for vote in member.get('votes', []):
            rc_key = vote['session'] + ':' + vote['vote_ref_id']
            if rc_key not in roll_calls:
                roll_calls[rc_key] = {
                    'bill_id': vote.get('bill_id', ''),
                    'description': vote.get('bill_description', ''),
                    'date': vote.get('date', ''),
                    'action': vote.get('action', ''),
                    'session': vote['session'],
                    'vote_ref_id': vote['vote_ref_id'],
                    'votes': {}
                }
            roll_calls[rc_key]['votes'][mno] = vote['vote']

    print(f"Matched {len(member_parties)} members to parties, {len(unmatched)} unmatched")
    print(f"Reconstructed {len(roll_calls)} roll calls")

    # Output 1: legislators-party-lookup.json
    party_lookup_path = os.path.join(DATA_DIR, 'legislators-party-lookup.json')
    with open(party_lookup_path, 'w') as f:
        json.dump(member_parties, f, separators=(',', ':'))
    print(f"\nWrote {party_lookup_path} ({len(member_parties)} entries)")

    # Output 2: vote-summaries.json (same format as embedded VOTE_DATA)
    print("\nBuilding vote summaries...")
    vote_summaries = []
    for member in members:
        mno = member['member_no']
        vs = member.get('voting_summary', {})
        party = member_parties.get(mno, '?')
        vote_summaries.append({
            'nm': member['name'],
            'no': mno,
            'ch': 'H' if member['chamber'] == 'House' else 'S',
            's': [normalize_session_code(s) for s in member.get('sessions', [])],
            'y': vs.get('yea', 0),
            'n': vs.get('nay', 0),
            'x': vs.get('abstain', 0),
            'a': vs.get('not_voting', 0),
            't': vs.get('total_roll_calls', 0),
            'r': vs.get('participation_rate', 0),
            'p': party,
        })

    summaries_path = os.path.join(DATA_DIR, 'vote-summaries.json')
    with open(summaries_path, 'w') as f:
        json.dump(vote_summaries, f, separators=(',', ':'))
    print(f"Wrote {summaries_path} ({len(vote_summaries)} members, {os.path.getsize(summaries_path):,} bytes)")

    # Compute party breakdowns
    print("\nComputing party breakdowns...")
    rc_analysis = []
    for rc_key, rc in roll_calls.items():
        ry, rn, dy, dn = 0, 0, 0, 0
        total_y, total_n = 0, 0
        for mno, vote in rc['votes'].items():
            party = member_parties.get(mno)
            if vote == 'Y':
                total_y += 1
                if party == 'R': ry += 1
                elif party == 'D': dy += 1
            elif vote == 'N':
                total_n += 1
                if party == 'R': rn += 1
                elif party == 'D': dn += 1

        total_cast = total_y + total_n
        if total_cast < 10:
            continue

        r_total = ry + rn
        d_total = dy + dn
        r_cohesion = max(ry, rn) / r_total if r_total > 0 else 0
        d_cohesion = max(dy, dn) / d_total if d_total > 0 else 0
        r_position = 'Y' if ry >= rn else 'N'
        d_position = 'Y' if dy >= dn else 'N'

        is_party_line = (
            r_position != d_position and
            r_total >= 3 and d_total >= 3 and
            (r_cohesion >= PARTY_LINE_THRESHOLD or d_cohesion >= PARTY_LINE_THRESHOLD)
        )

        deviants = []
        if is_party_line:
            for mno, vote in rc['votes'].items():
                party = member_parties.get(mno)
                if vote not in ('Y', 'N'):
                    continue
                if party == 'R' and vote != r_position:
                    deviants.append({'m': mno, 'p': 'R', 'v': vote})
                elif party == 'D' and vote != d_position:
                    deviants.append({'m': mno, 'p': 'D', 'v': vote})

        rc_analysis.append({
            'rc_key': rc_key,
            'bill_id': rc['bill_id'],
            'session': rc['session'],
            'description': rc['description'],
            'date': rc['date'],
            'ry': ry, 'rn': rn, 'dy': dy, 'dn': dn,
            'is_party_line': is_party_line,
            'deviants': deviants,
            'deviant_count': len(deviants),
            'votes': rc['votes'],
        })

    # Output 3: party-deviations.json
    print("Computing deviation summaries...")
    party_line_votes = [r for r in rc_analysis if r['is_party_line']]
    print(f"Found {len(party_line_votes)} party-line votes")

    member_dev_counts = {}
    for r in party_line_votes:
        r_position = 'Y' if r['ry'] >= r['rn'] else 'N'
        d_position = 'Y' if r['dy'] >= r['dn'] else 'N'
        for mno, vote in r['votes'].items():
            party = member_parties.get(mno)
            if vote not in ('Y', 'N') or party not in ('R', 'D'):
                continue
            if mno not in member_dev_counts:
                member_dev_counts[mno] = {'dev': 0, 'tot': 0}
            member_dev_counts[mno]['tot'] += 1
            expected = r_position if party == 'R' else d_position
            if vote != expected:
                member_dev_counts[mno]['dev'] += 1

    dev_members = {}
    for mno, counts in member_dev_counts.items():
        if counts['tot'] < 10:
            continue
        info = member_info.get(mno, {})
        dev_members[mno] = {
            'nm': sanitize_str(info.get('name', '')),
            'p': member_parties.get(mno, '?'),
            'ch': 'H' if info.get('chamber') == 'House' else 'S',
            'dev': counts['dev'],
            'tot': counts['tot'],
        }

    dev_bills = []
    for r in sorted(party_line_votes, key=lambda x: -x['deviant_count'])[:100]:
        if r['deviant_count'] == 0:
            continue
        desc = sanitize_str(r['description'])
        if len(desc) > 100:
            desc = desc[:97] + '...'
        dev_bills.append({
            'b': sanitize_str(r['bill_id']),
            's': r['session'],
            'd': desc,
            'dt': r['date'],
            'ry': r['ry'], 'rn': r['rn'], 'dy': r['dy'], 'dn': r['dn'],
            'devs': r['deviants'],
        })

    deviant_data = {
        'members': dev_members,
        'bills': dev_bills,
        'stats': {
            'total_party_line_votes': len(party_line_votes),
            'members_with_deviations': len([m for m in dev_members.values() if m['dev'] > 0]),
            'threshold': PARTY_LINE_THRESHOLD,
        }
    }

    dev_path = os.path.join(DATA_DIR, 'party-deviations.json')
    with open(dev_path, 'w') as f:
        json.dump(deviant_data, f, separators=(',', ':'), ensure_ascii=True)
    print(f"Wrote {dev_path} ({os.path.getsize(dev_path):,} bytes)")
    print(f"  {len(dev_members)} members, {len(dev_bills)} bills")
    print(f"  {deviant_data['stats']['members_with_deviations']} members with deviations")

    print("\nDone!")


if __name__ == '__main__':
    main()
