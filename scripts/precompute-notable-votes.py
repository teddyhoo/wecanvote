#!/usr/bin/env python3
"""
Precompute notable votes and party deviation data from Virginia GA voting records.

Reads:
  - virginia-ga-voting-records.json (190MB, 16K roll calls, 596K votes)
  - virginia-officeholders-statewide-ga.json (party affiliations)

Outputs:
  - Patches virginia-political-dashboard.html with:
    - Augmented VOTE_DATA (adds "p" party field per member)
    - NOTABLE_BILLS array (~200 most interesting bills)
    - DEVIANT_DATA object (member deviation summaries + party-split bills)
"""

import json
import re
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
VOTING_FILE = os.path.join(SCRIPT_DIR, 'virginia-ga-voting-records.json')
OFFICEHOLDERS_FILE = os.path.join(SCRIPT_DIR, 'virginia-officeholders-statewide-ga.json')
DASHBOARD_FILE = os.path.join(SCRIPT_DIR, 'virginia-political-dashboard.html')

PARTY_LINE_THRESHOLD = 0.80  # 80% cohesion = party-line vote

# Hardcoded party affiliations for former members not in current officeholders file.
# These members appear in voting records from 2022-2024 sessions but left office before
# the current assembly. Format: member_no -> party ("R" or "D")
FORMER_MEMBER_PARTIES = {
    # House members who left after 2021/2023 sessions
    "H0073": "R",  # Orrock, Robert D., Sr.
    "H0076": "D",  # Plum, Kenneth R.
    "H0115": "R",  # Byron, Kathy J.
    "H0139": "R",  # Bell, Robert B.
    "H0181": "R",  # Gilbert, C. Todd
    "H0216": "R",  # Edmunds, James E., II
    "H0222": "D",  # Kory, Kaye
    "H0229": "D",  # Filler-Corn, Eileen
    "H0230": "R",  # Robinson, Roxann L.
    "H0235": "R",  # Fariss, C. Matthew
    "H0237": "R",  # Head, Christopher T. (moved to Senate)
    "H0244": "R",  # Ransone, Margaret B.
    "H0252": "R",  # Adams, Les R.
    "H0255": "R",  # Campbell, Jeffrey L.
    "H0257": "R",  # Davis, Glenn R.
    "H0261": "R",  # LaRock, Dave A.
    "H0271": "D",  # Murphy, Kathleen
    "H0273": "D",  # Bagby, Lamont (moved to Senate)
    "H0286": "D",  # Mullin, Michael P.
    "H0288": "D",  # Bourne, Jeffrey M.
    "H0289": "D",  # Adams, Dawn M.
    "H0291": "R",  # Brewer, Emily M.
    "H0296": "D",  # Gooditis, Wendy W.
    "H0297": "D",  # Guzman, Elizabeth R. (returned to House later)
    "H0300": "R",  # McGuire, John J., III (moved to Senate then Congress)
    "H0303": "D",  # Roem, Danica A. (moved to Senate)
    "H0307": "D",  # VanValkenburg, Schuyler T. (moved to Senate)
    "H0309": "R",  # Campbell, Ronnie R.
    "H0312": "R",  # Avoli, G. "John"
    "H0318": "D",  # Hudson, Sally L.
    "H0319": "D",  # Jenkins, Clinton L.
    "H0324": "D",  # Subramanyam, Suhas (moved to Senate then Congress)
    "H0326": "R",  # Wampler, William C., III
    "H0331": "D",  # Williams Graves, Angelia (moved to Senate)
    "H0332": "R",  # Anderson, Timothy V.
    "H0338": "R",  # Durant, Tara A. (moved to Senate)
    "H0339": "R",  # Greenhalgh, Karen S.
    "H0341": "R",  # March, Marie E.
    # Members whose names don't fuzzy-match due to formatting
    "H0150": "R",  # Marshall, Daniel W., III
    "H0172": "D",  # Sickles, Mark D. (became Secretary of Finance)
    "H0206": "R",  # Knight, Barry D. (died Feb 2026)
    "H0279": "R",  # Freitas, Nicholas J.
    "H0313": "R",  # Batten, Amanda E.
    "H0315": "R",  # Coyner, Carrie E.
    "H0330": "D",  # Mundon King, Candi (became Secretary of Commonwealth)
    "H0337": "R",  # Cordoza, A.C.
    "H0340": "D",  # Maldonado, Michelle Lopes (resigned)
    "H0346": "R",  # Taylor, Kim A.
    "H0350": "R",  # Campbell, Ellen H. (now McLaughlin)
    "H0352": "R",  # Arnold, Jonathan, E. P.
    "H0358": "R",  # Earley, Mark L., Jr.
    "H0359": "R",  # Ennis, N. Baxter
    "H0363": "R",  # Green, W. Chad
    "H0367": "R",  # Higgins, Geary
    "H0372": "D",  # LeVere Bolling, Destiny
    "H0373": "R",  # Lovejoy, Ian T.
    "H0376": "R",  # Milde, Paul V.
    "H0379": "R",  # Owen, David
    "S0108": "D",  # Hashmi, Ghazala F. (became Lt. Governor)
    "S0117": "D",  # Carroll Foy, Jennifer D.
    "S0130": "D",  # Williams Graves, Angelia
    # Senate members who left
    "S0017": "D",  # Howell, Janet D.
    "S0026": "R",  # Norment, Thomas K., Jr.
    "S0032": "D",  # Saslaw, Richard L.
    "S0045": "D",  # Edwards, John S.
    "S0046": "R",  # Newman, Stephen D.
    "S0047": "R",  # Hanger, Emmett W., Jr.
    "S0059": "R",  # Ruff, Frank M., Jr.
    "S0071": "D",  # Barker, George L.
    "S0076": "D",  # Petersen, J. Chapman
    "S0079": "R",  # Vogel, Jill Holtzman
    "S0085": "D",  # Ebbin, Adam P.
    "S0088": "R",  # Reeves, Bryce E. (still serving but may have gap)
    "S0090": "R",  # Cosgrove, John A., Jr.
    "S0092": "D",  # Lewis, Lynwood W., Jr.
    "S0095": "R",  # Chase, Amanda F.
    "S0097": "R",  # Dunnavant, Siobhan S.
    "S0099": "R",  # Sturtevant, Glen H., Jr. (returned later)
    "S0102": "D",  # Mason, T. Montgomery "Monty"
    "S0103": "D",  # Spruill, Lionell, Sr.
    "S0104": "D",  # McClellan, Jennifer L.
    "S0107": "D",  # Bell, John J.
    "S0109": "R",  # Kiggans, Jennifer A. (went to Congress)
    "S0110": "D",  # Morrissey, Joseph D.
    "S0123": "R",  # McGuire, John J., III
    "S0128": "D",  # Subramanyam, Suhas (went to Congress)
}


def sanitize_str(s):
    """Remove newlines and other characters that would break inline JS strings."""
    if not isinstance(s, str):
        return s
    return s.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ').strip()


def normalize_name_key(last, first):
    """Create a normalized lookup key from last and first name."""
    last = re.sub(r'[^a-z ]', '', last.lower()).strip()
    first = re.sub(r'[^a-z]', '', first.lower()).strip()
    return f"{last} {first}"


def build_party_lookup(officeholders_data):
    """Build member_no -> party lookup from officeholders JSON + hardcoded former members."""
    party_by_name = {}  # normalized "last first" -> party

    ga = officeholders_data.get('general_assembly', {})

    for chamber_key in ['senate', 'house_of_delegates']:
        chamber = ga.get(chamber_key, {})
        for member in chamber.get('members', []):
            name = member['name']
            party = member['party']
            # Parse "First M. Last" or "First Last" format
            words = name.strip().split()
            if len(words) < 2:
                continue
            # Handle suffixes
            suffixes = {'jr', 'jr.', 'sr', 'sr.', 'iii', 'ii', 'iv', 'v'}
            last_idx = len(words) - 1
            while last_idx > 0 and words[last_idx].lower().rstrip('.') in {'jr', 'sr', 'iii', 'ii', 'iv', 'v'}:
                last_idx -= 1
            last = words[last_idx]
            first = words[0]
            key = normalize_name_key(last, first)
            party_by_name[key] = party

            # Also store by just last name for unique matching
            last_clean = re.sub(r'[^a-z]', '', last.lower())
            if last_clean not in party_by_name:
                party_by_name['last:' + last_clean] = party
            else:
                # If we have a key starting with 'last:', mark it ambiguous
                existing = party_by_name.get('last:' + last_clean)
                if existing and existing != party:
                    party_by_name['last:' + last_clean] = None

    return party_by_name


def match_member_party(member_no, member_name, party_by_name):
    """Match a voting record member to a party affiliation."""
    # Check hardcoded first
    if member_no in FORMER_MEMBER_PARTIES:
        return FORMER_MEMBER_PARTIES[member_no]

    # Parse "Last, First M." format from voting records
    parts = member_name.split(',')
    if len(parts) < 2:
        return None
    last = parts[0].strip()
    first_parts = parts[1].strip().split()
    first = first_parts[0] if first_parts else ''

    key = normalize_name_key(last, first)
    if key in party_by_name:
        return party_by_name[key]

    # Try last name only
    last_clean = re.sub(r'[^a-z]', '', last.lower())
    result = party_by_name.get('last:' + last_clean)
    if result:
        return result

    return None


def session_code_to_lis(code):
    """Convert 3-digit session code to LIS year format. '241' -> '20241', '242' -> '20242'."""
    if len(code) == 3:
        return '20' + code
    return code


def main():
    print("Loading voting records...")
    with open(VOTING_FILE, 'r') as f:
        voting_data = json.load(f)

    print("Loading officeholders...")
    with open(OFFICEHOLDERS_FILE, 'r') as f:
        officeholders = json.load(f)

    members = voting_data.get('members', [])
    print(f"Found {len(members)} members in voting records")

    # Step 1: Build party lookup
    print("Building party lookup...")
    party_by_name = build_party_lookup(officeholders)

    # Step 2: Assign parties to all members and group votes by roll call
    member_parties = {}  # member_no -> party
    member_info = {}  # member_no -> {name, chamber}
    roll_calls = {}  # vote_ref_id+session -> {bill_id, description, date, action, session, votes: {member_no: vote}}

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
    if unmatched:
        print("Unmatched members:")
        for mno, mname in unmatched:
            print(f"  {mno}: {mname}")

    print(f"Reconstructed {len(roll_calls)} roll calls")

    # Step 3: Compute party breakdowns for each roll call
    print("Computing party breakdowns...")
    rc_analysis = []  # list of analyzed roll calls

    for rc_key, rc in roll_calls.items():
        ry, rn, dy, dn = 0, 0, 0, 0
        total_y, total_n = 0, 0

        for mno, vote in rc['votes'].items():
            party = member_parties.get(mno)
            if vote == 'Y':
                total_y += 1
                if party == 'R':
                    ry += 1
                elif party == 'D':
                    dy += 1
            elif vote == 'N':
                total_n += 1
                if party == 'R':
                    rn += 1
                elif party == 'D':
                    dn += 1

        total_cast = total_y + total_n
        if total_cast < 10:  # Skip very low participation votes
            continue

        margin = abs(total_y - total_n)
        margin_pct = margin / total_cast if total_cast > 0 else 1.0

        # Determine party positions and cohesion
        r_total = ry + rn
        d_total = dy + dn
        r_cohesion = max(ry, rn) / r_total if r_total > 0 else 0
        d_cohesion = max(dy, dn) / d_total if d_total > 0 else 0
        r_position = 'Y' if ry >= rn else 'N'
        d_position = 'Y' if dy >= dn else 'N'

        # Is this a party-line vote? Parties voted opposite with >= 80% cohesion in at least one
        is_party_line = (
            r_position != d_position and
            r_total >= 3 and d_total >= 3 and
            (r_cohesion >= PARTY_LINE_THRESHOLD or d_cohesion >= PARTY_LINE_THRESHOLD)
        )

        # Count deviants on party-line votes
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
            'action': rc['action'],
            'y': total_y,
            'n': total_n,
            'ry': ry,
            'rn': rn,
            'dy': dy,
            'dn': dn,
            'margin_pct': margin_pct,
            'is_party_line': is_party_line,
            'deviants': deviants,
            'deviant_count': len(deviants),
            'votes': rc['votes'],
        })

    # Step 4: Select ~200 notable bills
    print("Selecting notable bills...")

    # Top 100 close votes
    close_votes = sorted(
        [r for r in rc_analysis if r['y'] + r['n'] >= 20],
        key=lambda r: r['margin_pct']
    )[:100]

    # Top 100 party-line splits with most deviants
    party_splits = sorted(
        [r for r in rc_analysis if r['is_party_line'] and r['deviant_count'] > 0],
        key=lambda r: -r['deviant_count']
    )[:100]

    # Merge, deduplicate
    seen_keys = set()
    notable = []
    for r in close_votes + party_splits:
        if r['rc_key'] not in seen_keys:
            seen_keys.add(r['rc_key'])
            notable.append(r)

    print(f"Selected {len(notable)} notable bills")

    # Step 5: Build NOTABLE_BILLS output
    notable_bills = []
    for r in notable:
        # Build per-member vote map (only for members who voted Y or N)
        vote_map = {}
        for mno, v in r['votes'].items():
            if v in ('Y', 'N'):
                vote_map[mno] = v

        # Truncate description and sanitize
        desc = sanitize_str(r['description'])
        if len(desc) > 100:
            desc = desc[:97] + '...'

        notable_bills.append({
            'b': sanitize_str(r['bill_id']),
            's': r['session'],
            'd': desc,
            'dt': r['date'],
            'y': r['y'],
            'n': r['n'],
            'ry': r['ry'],
            'rn': r['rn'],
            'dy': r['dy'],
            'dn': r['dn'],
            'a': sanitize_str(r['action'][:80]) if r['action'] else '',
            'pl': 1 if r['is_party_line'] else 0,
            'v': vote_map,
        })

    # Step 6: Build DEVIANT_DATA
    print("Computing deviation summaries...")

    party_line_votes = [r for r in rc_analysis if r['is_party_line']]
    print(f"Found {len(party_line_votes)} party-line votes")

    # Per-member deviation counts
    member_dev_counts = {}  # member_no -> {dev: count, tot: total_party_line_votes_participated}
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

    # Build member summaries for deviation data
    dev_members = {}
    for mno, counts in member_dev_counts.items():
        if counts['tot'] < 10:  # Skip members with very few party-line votes
            continue
        info = member_info.get(mno, {})
        dev_members[mno] = {
            'nm': sanitize_str(info.get('name', '')),
            'p': member_parties.get(mno, '?'),
            'ch': 'H' if info.get('chamber') == 'House' else 'S',
            'dev': counts['dev'],
            'tot': counts['tot'],
        }

    # Build deviant bills list (party-line votes with deviants, top 100 by deviant count)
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
            'ry': r['ry'],
            'rn': r['rn'],
            'dy': r['dy'],
            'dn': r['dn'],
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

    # Step 7: Augment VOTE_DATA with party field
    print("Preparing augmented VOTE_DATA...")

    # Read current dashboard to extract existing VOTE_DATA
    with open(DASHBOARD_FILE, 'r') as f:
        dashboard = f.read()

    # Extract existing VOTE_DATA
    vd_match = re.search(r'var VOTE_DATA = (\[.*?\]);', dashboard)
    if not vd_match:
        print("ERROR: Could not find VOTE_DATA in dashboard")
        sys.exit(1)

    vote_data = json.loads(vd_match.group(1))
    print(f"Found {len(vote_data)} members in existing VOTE_DATA")

    # Add party field
    for m in vote_data:
        mno = m['no']
        party = member_parties.get(mno, '?')
        m['p'] = party

    # Step 8: Patch the dashboard HTML
    print("Patching dashboard HTML...")

    # Remove any existing NOTABLE_BILLS and DEVIANT_DATA (for re-runs)
    # These sit between the VOTE_DATA line and the LOBBY_DATA line.
    # Strategy: find the VOTE_DATA line end, find LOBBY_DATA line start, remove everything between.
    lines = dashboard.split('\n')
    vd_line_idx = None
    ld_line_idx = None
    for i, line in enumerate(lines):
        if line.startswith('var VOTE_DATA = '):
            vd_line_idx = i
        if line.startswith('var LOBBY_DATA = '):
            ld_line_idx = i
            break
    if vd_line_idx is not None and ld_line_idx is not None and ld_line_idx > vd_line_idx + 1:
        # Remove lines between VOTE_DATA and LOBBY_DATA
        lines = lines[:vd_line_idx + 1] + lines[ld_line_idx:]
        dashboard = '\n'.join(lines)
        print(f"  Cleaned up {ld_line_idx - vd_line_idx - 1} leftover lines between VOTE_DATA and LOBBY_DATA")

    # Replace VOTE_DATA line (re-match after removals)
    vd_match = re.search(r'var VOTE_DATA = (\[.*?\]);', dashboard)
    if not vd_match:
        print("ERROR: Could not find VOTE_DATA in dashboard after cleanup")
        sys.exit(1)

    new_vote_data_str = json.dumps(vote_data, separators=(',', ':'))
    dashboard = dashboard.replace(
        vd_match.group(0),
        f'var VOTE_DATA = {new_vote_data_str};'
    )

    # Insert NOTABLE_BILLS and DEVIANT_DATA after VOTE_DATA line
    # ensure_ascii=True ensures no raw unicode that could cause issues
    notable_bills_str = json.dumps(notable_bills, separators=(',', ':'), ensure_ascii=True)
    deviant_data_str = json.dumps(deviant_data, separators=(',', ':'), ensure_ascii=True)

    # Safety: ensure each is truly a single line (no literal newlines)
    assert '\n' not in notable_bills_str, "NOTABLE_BILLS contains newlines!"
    assert '\n' not in deviant_data_str, "DEVIANT_DATA contains newlines!"

    insert_marker = 'var VOTE_DATA = ' + new_vote_data_str + ';'
    insert_after = insert_marker + '\n'
    insert_after += f'var NOTABLE_BILLS = {notable_bills_str};\n'
    insert_after += f'var DEVIANT_DATA = {deviant_data_str};'

    dashboard = dashboard.replace(insert_marker, insert_after)

    # Write back
    with open(DASHBOARD_FILE, 'w') as f:
        f.write(dashboard)

    # Stats
    nb_size = len(notable_bills_str)
    dd_size = len(deviant_data_str)
    print(f"\nDone!")
    print(f"  NOTABLE_BILLS: {nb_size:,} bytes ({len(notable_bills)} bills)")
    print(f"  DEVIANT_DATA: {dd_size:,} bytes ({len(dev_members)} members, {len(dev_bills)} bills)")
    print(f"  Party matches: {len(member_parties)} of {len(members)} members")
    print(f"  Party-line votes: {len(party_line_votes)}")
    print(f"  Members with deviations: {deviant_data['stats']['members_with_deviations']}")


if __name__ == '__main__':
    main()
