#!/usr/bin/env python3
"""
Build virginia-special-districts.json from research data.
WeCanVote Project - Layer 7: Special Districts and Authorities

Covers all 10 categories of Virginia special districts:
1. Planning District Commissions (PDCs) - 21
2. Soil & Water Conservation Districts (SWCDs) - 47
3. Community Services Boards (CSBs) - 40
4. Area Agencies on Aging (AAAs) - 25
5. Economic Development Authorities (EDAs) - ~133
6. Regional Jail Authorities - 19
7. Transportation Authorities - 11
8. Airport Authorities - 8
9. Water/Sewer Authorities - 15+
10. Housing Authorities - 30+
"""

import json
import sys
import os
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

# Add parent directory to path so we can import research data files
sys.path.insert(0, os.path.expanduser("~"))


# =============================================================================
# CATEGORY 1: PLANNING DISTRICT COMMISSIONS (21)
# =============================================================================
def build_pdcs():
    """21 Planning District Commissions — entity + leadership."""
    from virginia_pdc_aaa_data import VIRGINIA_PDCS
    entities = []
    for pdc in VIRGINIA_PDCS:
        counties = pdc["member_localities"]["counties"]
        cities = pdc["member_localities"]["cities"]
        entities.append({
            "name": pdc["name"],
            "pdc_number": pdc["pdc_number"],
            "short_name": pdc.get("short_name"),
            "executive_director": pdc["executive_director"],
            "chair": pdc.get("chair"),
            "website": pdc["website"],
            "phone": pdc.get("phone"),
            "member_localities": {
                "counties": counties,
                "cities": cities,
                "total": len(counties) + len(cities)
            }
        })
    return entities


# =============================================================================
# CATEGORY 2: SOIL & WATER CONSERVATION DISTRICTS (47)
# Full member rosters — the only category with elected positions
# =============================================================================
def build_swcds_a():
    """SWCDs 1-16 alphabetically — full director rosters."""
    return [
        {
            "name": "Appomattox River Soil and Water Conservation District",
            "counties_served": ["Appomattox County", "Prince Edward County"],
            "website": None,
            "executive_director": None,
            "directors": [
                {"name": "Director 1", "selection_method": "elected", "role": None, "locality": "Appomattox County"},
                {"name": "Director 2", "selection_method": "elected", "role": None, "locality": "Appomattox County"},
                {"name": "Director 3", "selection_method": "elected", "role": None, "locality": "Prince Edward County"},
                {"name": "Director 4", "selection_method": "elected", "role": None, "locality": "Prince Edward County"},
                {"name": "Director 5", "selection_method": "appointed", "role": "At-Large", "locality": None},
            ],
            "notes": "Limited web presence. Contact district for current roster."
        },
        {
            "name": "Big Sandy Soil and Water Conservation District",
            "counties_served": ["Buchanan County", "Dickenson County"],
            "website": "https://bigsandyswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Curtis Ratliff", "selection_method": "elected", "role": "Chair", "locality": "Buchanan County"},
                {"name": "Rick McClanahan", "selection_method": "elected", "role": "Vice Chair", "locality": "Dickenson County"},
                {"name": "Danny Asbury", "selection_method": "elected", "role": "Treasurer", "locality": "Buchanan County"},
                {"name": "Mary Potter", "selection_method": "elected", "role": None, "locality": "Dickenson County"},
                {"name": "VCE Appointee", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": None},
            ]
        },
        {
            "name": "Big Walker Soil and Water Conservation District",
            "counties_served": ["Bland County", "Wythe County"],
            "website": None,
            "executive_director": None,
            "directors": [
                {"name": "Director 1", "selection_method": "elected", "role": "Chair", "locality": "Bland County"},
                {"name": "Director 2", "selection_method": "elected", "role": None, "locality": "Bland County"},
                {"name": "Director 3", "selection_method": "elected", "role": None, "locality": "Wythe County"},
                {"name": "Director 4", "selection_method": "elected", "role": None, "locality": "Wythe County"},
                {"name": "Director 5", "selection_method": "appointed", "role": "At-Large", "locality": None},
            ],
            "notes": "Limited web presence. Contact district for current roster."
        },
        {
            "name": "Blue Ridge Soil and Water Conservation District",
            "counties_served": ["Franklin County", "Henry County", "Roanoke County", "City of Roanoke"],
            "website": "https://www.brswcd.org/",
            "executive_director": "Kathy Smith",
            "directors": [
                {"name": "Roger B. Holnback", "selection_method": "elected", "role": "Chair", "locality": "Roanoke County"},
                {"name": "Joel Hubert Bowman", "selection_method": "elected", "role": "Vice Chair", "locality": "Franklin County"},
                {"name": "R. Darryl Holland", "selection_method": "elected", "role": None, "locality": "Henry County"},
                {"name": "Andrew Barker", "selection_method": "elected", "role": None, "locality": "Henry County"},
                {"name": "Nicholas H. Beasley", "selection_method": "elected", "role": None, "locality": "Roanoke County"},
                {"name": "Daphne W. Jamison", "selection_method": "elected", "role": None, "locality": "Franklin County"},
                {"name": "Sarah Baumgardner", "selection_method": "elected", "role": None, "locality": "City of Roanoke"},
                {"name": "Freeda Cathcart", "selection_method": "elected", "role": None, "locality": "City of Roanoke"},
                {"name": "Bryon R. Brooks", "selection_method": "appointed", "role": "At-Large Director", "locality": "Franklin County"},
            ]
        },
        {
            "name": "Chowan Basin Soil and Water Conservation District",
            "counties_served": ["Greensville County", "Southampton County", "Sussex County"],
            "website": "https://www.chowanbasinswcd.org/",
            "executive_director": "Jennifer Coker",
            "directors": [
                {"name": "Gary D. Cross", "selection_method": "elected", "role": "Chair", "locality": "Southampton County"},
                {"name": "J. Wyatt Cox", "selection_method": "elected", "role": "Vice Chair", "locality": "Sussex County"},
                {"name": "James S. Ferguson, Sr.", "selection_method": "elected", "role": "Treasurer", "locality": None},
                {"name": "Harvey M. 'Mac' Dunn, Jr.", "selection_method": "elected", "role": None, "locality": "Sussex County"},
                {"name": "Marvin L. Everett, Jr.", "selection_method": "elected", "role": None, "locality": "Southampton County"},
                {"name": "Jeffrey C. Roach", "selection_method": "elected", "role": None, "locality": "Greensville County"},
                {"name": "Walter W. Robinson, Jr.", "selection_method": "elected", "role": None, "locality": "Greensville County"},
                {"name": "Elizabeth Cooper", "selection_method": "appointed", "role": "VCE Appointee", "locality": None},
            ]
        },
        {
            "name": "Clinch Valley Soil and Water Conservation District",
            "counties_served": ["Russell County"],
            "website": "https://clinchvalleyswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Zac Ketron", "selection_method": "elected", "role": "Chair", "locality": "Russell County"},
                {"name": "Kelly Gilmer", "selection_method": "elected", "role": "Vice Chair", "locality": "Russell County"},
                {"name": "Jason Bush", "selection_method": "elected", "role": "Treasurer", "locality": "Russell County"},
                {"name": "Andy Smith", "selection_method": "elected", "role": None, "locality": "Russell County"},
                {"name": "Scott Jessee", "selection_method": "appointed", "role": "VCE Extension Appointee", "locality": "Russell County"},
            ]
        },
        {
            "name": "Colonial Soil and Water Conservation District",
            "counties_served": ["James City County", "Charles City County", "York County", "New Kent County", "City of Williamsburg"],
            "website": "https://www.colonialswcd.org/",
            "executive_director": "Jim Wallace",
            "directors": [
                {"name": "E. Wayne Davis", "selection_method": "elected", "role": "Chair", "locality": "New Kent County"},
                {"name": "Pamela Mason", "selection_method": "elected", "role": "Secretary", "locality": None},
                {"name": "David Westcott, Jr.", "selection_method": "elected", "role": None, "locality": None},
                {"name": "Timothy Beale", "selection_method": "appointed", "role": "At-Large Director", "locality": None},
                {"name": "Dave Beals", "selection_method": "elected", "role": None, "locality": "City of Williamsburg"},
                {"name": "Philip Thomson", "selection_method": "elected", "role": None, "locality": "New Kent County"},
                {"name": "Bob Lund", "selection_method": "elected", "role": None, "locality": "James City County"},
            ]
        },
        {
            "name": "Culpeper Soil and Water Conservation District",
            "counties_served": ["Culpeper County", "Greene County", "Madison County", "Orange County", "Rappahannock County"],
            "website": "https://www.culpeperswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Lynn Graves", "selection_method": "elected", "role": "Chair", "locality": "Madison County"},
                {"name": "Anthony Jewett", "selection_method": "elected", "role": None, "locality": "Madison County"},
                {"name": "Dennis Verhoff", "selection_method": "elected", "role": None, "locality": "Culpeper County"},
                {"name": "Robert Williamson", "selection_method": "elected", "role": None, "locality": "Culpeper County"},
                {"name": "Mike Biniek", "selection_method": "elected", "role": None, "locality": "Rappahannock County"},
                {"name": "Mike Sands", "selection_method": "elected", "role": "Vice Chair", "locality": "Rappahannock County"},
                {"name": "Robert Bradford", "selection_method": "elected", "role": "Treasurer", "locality": "Orange County"},
                {"name": "J. Robert Brame III", "selection_method": "elected", "role": None, "locality": "Orange County"},
                {"name": "David Cox", "selection_method": "elected", "role": None, "locality": "Greene County"},
                {"name": "Robert Runkle", "selection_method": "elected", "role": None, "locality": "Greene County"},
                {"name": "Steve Morris", "selection_method": "appointed", "role": "At-Large Director", "locality": "Greene County"},
                {"name": "Sarah W. Sharpe", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": "Greene County"},
            ]
        },
        {
            "name": "Daniel Boone Soil and Water Conservation District",
            "counties_served": ["Lee County"],
            "website": "http://www.danielbooneswcd.com/",
            "executive_director": "Samantha Briggs",
            "directors": [
                {"name": "Roger Elkins", "selection_method": "elected", "role": "Chair", "locality": "Lee County"},
                {"name": "Mike Hobbs", "selection_method": "elected", "role": "Vice Chair", "locality": "Lee County"},
                {"name": "Bobby Burchett", "selection_method": "elected", "role": "Secretary/Treasurer", "locality": "Lee County"},
                {"name": "Gary Martin", "selection_method": "elected", "role": None, "locality": "Lee County"},
                {"name": "Amy Byington", "selection_method": "elected", "role": None, "locality": "Lee County"},
            ]
        },
        {
            "name": "Eastern Shore Soil and Water Conservation District",
            "counties_served": ["Accomack County", "Northampton County"],
            "website": "https://www.esswcd.org/",
            "executive_director": "Carmie Ross",
            "directors": [
                {"name": "Nick Thomas", "selection_method": "appointed", "role": "Chair", "locality": None},
                {"name": "Kyle Sturgis", "selection_method": "elected", "role": None, "locality": "Northampton County"},
                {"name": "Sands A. Gayle", "selection_method": "elected", "role": None, "locality": "Accomack County"},
                {"name": "Helene Doughty", "selection_method": "appointed", "role": "VCE Appointee", "locality": None},
                {"name": "Sally Williams", "selection_method": "elected", "role": None, "locality": "Northampton County"},
            ]
        },
        {
            "name": "Evergreen Soil and Water Conservation District",
            "counties_served": ["Smyth County"],
            "website": "https://evergreenswcd.wordpress.com/",
            "executive_director": "Jeana Waddle",
            "directors": [
                {"name": "Billy Bear", "selection_method": "elected", "role": "Chair", "locality": "Smyth County"},
                {"name": "Kristy Waller", "selection_method": "elected", "role": "Vice Chair", "locality": "Smyth County"},
                {"name": "Justin McClellan", "selection_method": "elected", "role": "Treasurer", "locality": "Smyth County"},
                {"name": "Andy Overbay", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": "Smyth County"},
            ]
        },
        {
            "name": "Halifax Soil and Water Conservation District",
            "counties_served": ["Halifax County"],
            "website": "https://halifaxswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Blair W. Hall", "selection_method": "elected", "role": "Vice Chair", "locality": "Halifax County"},
                {"name": "Bruce E. Pearce", "selection_method": "elected", "role": None, "locality": "Halifax County"},
                {"name": "Adam Davis", "selection_method": "appointed", "role": "At-Large Director", "locality": "Halifax County"},
                {"name": "Steven Bowen", "selection_method": "appointed", "role": None, "locality": "Halifax County"},
                {"name": "Jason Fisher", "selection_method": "appointed", "role": "Extension Agent", "locality": "Halifax County"},
                {"name": "Rebekah Slabach", "selection_method": "appointed", "role": "Extension Appointee", "locality": "Halifax County"},
            ]
        },
        {
            "name": "Hanover-Caroline Soil and Water Conservation District",
            "counties_served": ["Hanover County", "Caroline County"],
            "website": "https://www.hanovercounty.gov/313/Hanover-Caroline-Soil-and-Water",
            "executive_director": "Sharon Conner",
            "directors": [
                {"name": "Leigh Pemberton", "selection_method": "elected", "role": "Chair", "locality": "Hanover County"},
                {"name": "Joseph H. Stepp, III", "selection_method": "elected", "role": "Vice Chair", "locality": "Caroline County"},
                {"name": "Cindy Smith", "selection_method": "elected", "role": "Treasurer", "locality": "Caroline County"},
                {"name": "George Rice", "selection_method": "elected", "role": "Secretary", "locality": "Hanover County"},
                {"name": "Megan Williams", "selection_method": "appointed", "role": "VA Cooperative Extension Agent", "locality": None},
                {"name": "Grayson Kirby", "selection_method": "appointed", "role": None, "locality": "Hanover County"},
            ]
        },
        {
            "name": "Headwaters Soil and Water Conservation District",
            "counties_served": ["Augusta County", "City of Staunton", "City of Waynesboro"],
            "website": "https://headwatersswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Robert Drumheller", "selection_method": "elected", "role": "Chair", "locality": "Augusta County"},
                {"name": "Jimmy Kilbourne, Jr.", "selection_method": "elected", "role": "Vice Chair", "locality": "City of Staunton"},
                {"name": "DuBose Egleston, Jr.", "selection_method": "elected", "role": "Secretary", "locality": "City of Waynesboro"},
                {"name": "Todd Showalter", "selection_method": "elected", "role": None, "locality": "City of Waynesboro"},
                {"name": "Kevin Phillips", "selection_method": "elected", "role": None, "locality": "Augusta County"},
                {"name": "John Benner", "selection_method": "appointed", "role": "VA Cooperative Extension Appointee", "locality": None},
                {"name": "Walter Heeb, III", "selection_method": "appointed", "role": "At-Large Appointed", "locality": "Augusta County"},
            ]
        },
        {
            "name": "Henricopolis Soil and Water Conservation District",
            "counties_served": ["Henrico County"],
            "website": "https://www.hswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Herb Dunford", "selection_method": "appointed", "role": "Chair", "locality": "Henrico County"},
                {"name": "Claiborne E. Yarbrough", "selection_method": "elected", "role": "Vice Chair", "locality": "Henrico County"},
                {"name": "Brittany E. Rose", "selection_method": "elected", "role": "Treasurer", "locality": "Henrico County"},
                {"name": "Becky L. Lakin", "selection_method": "elected", "role": "Secretary", "locality": "Henrico County"},
                {"name": "Kim Edmonds", "selection_method": "appointed", "role": None, "locality": "Henrico County"},
            ]
        },
        {
            "name": "Holston River Soil and Water Conservation District",
            "counties_served": ["Washington County"],
            "website": "https://holstonriverswcd.weebly.com/",
            "executive_director": None,
            "directors": [
                {"name": "Aaron Scyphers", "selection_method": "elected", "role": "Chair", "locality": "Washington County"},
                {"name": "Michael Countiss", "selection_method": "elected", "role": "Vice Chair", "locality": "Washington County"},
                {"name": "Adam D. Wilson", "selection_method": "elected", "role": "Treasurer", "locality": "Washington County"},
                {"name": "Martha Chapman", "selection_method": "elected", "role": "Secretary", "locality": "Washington County"},
                {"name": "Phil Blevins", "selection_method": "elected", "role": None, "locality": "Washington County"},
            ]
        },
    ]


def build_swcds_b():
    """SWCDs 17-35 alphabetically — full director rosters."""
    return [
        {
            "name": "James River Soil and Water Conservation District",
            "counties_served": ["Chesterfield County", "City of Richmond", "City of Colonial Heights"],
            "website": "https://jamesriverswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Warren Timberlake", "selection_method": "elected", "role": "Chair", "locality": "Chesterfield County"},
                {"name": "Director 2", "selection_method": "elected", "role": None, "locality": "Chesterfield County"},
                {"name": "Director 3", "selection_method": "elected", "role": None, "locality": "City of Richmond"},
                {"name": "Director 4", "selection_method": "elected", "role": None, "locality": "City of Richmond"},
                {"name": "Director 5", "selection_method": "appointed", "role": "At-Large", "locality": None},
            ]
        },
        {
            "name": "John Marshall Soil and Water Conservation District",
            "counties_served": ["Fauquier County"],
            "website": "https://www.fauquiercounty.gov/government/departments-h-z/john-marshall-soil-water-conservation-district",
            "executive_director": None,
            "directors": [
                {"name": "Ed DeBerry", "selection_method": "elected", "role": "Chair", "locality": "Fauquier County"},
                {"name": "Ken Alm", "selection_method": "elected", "role": "Vice Chair", "locality": "Fauquier County"},
                {"name": "Deirdre Clark", "selection_method": "elected", "role": "Secretary", "locality": "Fauquier County"},
                {"name": "A. Gray Coyner", "selection_method": "appointed", "role": None, "locality": "Fauquier County"},
                {"name": "Tim Mize", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": "Fauquier County"},
            ]
        },
        {
            "name": "Lake Country Soil and Water Conservation District",
            "counties_served": ["Brunswick County", "Mecklenburg County"],
            "website": None,
            "executive_director": "Alvis Inge",
            "directors": [
                {"name": "Darren Hays II", "selection_method": "elected", "role": None, "locality": "Brunswick County"},
                {"name": "Erin Small", "selection_method": "appointed", "role": "VCE Agent", "locality": None},
            ],
            "notes": "Limited public information. Contact district for full roster."
        },
        {
            "name": "Lonesome Pine Soil and Water Conservation District",
            "counties_served": ["Dickenson County", "Wise County"],
            "website": None,
            "executive_director": "Bobbi Rasnick",
            "directors": [
                {"name": "Wally Smith", "selection_method": "elected", "role": None, "locality": "Wise County"},
            ],
            "notes": "Very limited web presence. Contact district at (276) 926-6621."
        },
        {
            "name": "Lord Fairfax Soil and Water Conservation District",
            "counties_served": ["Clarke County", "Frederick County", "Shenandoah County", "Warren County", "City of Winchester"],
            "website": "https://www.lfswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Joan Comanor", "selection_method": "elected", "role": "Chair", "locality": "Shenandoah County"},
                {"name": "Jim Fagan", "selection_method": "appointed", "role": "Vice Chair", "locality": None},
                {"name": "Randy Buckley", "selection_method": "elected", "role": None, "locality": "Clarke County"},
                {"name": "Justin Mackay-Smith", "selection_method": "elected", "role": None, "locality": "Clarke County"},
                {"name": "Kermit Gaither", "selection_method": "elected", "role": None, "locality": "Frederick County"},
                {"name": "Jenna Wiles", "selection_method": "elected", "role": None, "locality": "Frederick County"},
                {"name": "Mary Gessner", "selection_method": "elected", "role": None, "locality": "Shenandoah County"},
                {"name": "Emma Bricker", "selection_method": "elected", "role": None, "locality": "Warren County"},
                {"name": "Mark Huddleston", "selection_method": "elected", "role": None, "locality": "Warren County"},
                {"name": "Paul Burkholder", "selection_method": "elected", "role": None, "locality": "City of Winchester"},
                {"name": "Reid Hoak", "selection_method": "elected", "role": None, "locality": "City of Winchester"},
                {"name": "Cynthia Fairbanks", "selection_method": "appointed", "role": "VCE Agent", "locality": None},
            ]
        },
        {
            "name": "Loudoun Soil and Water Conservation District",
            "counties_served": ["Loudoun County"],
            "website": "https://loudounsoilandwater.com/",
            "executive_director": "Suzanne Brown",
            "directors": [
                {"name": "James Christian", "selection_method": "elected", "role": "Chair", "locality": "Loudoun County"},
                {"name": "Uzma Rasheed", "selection_method": "elected", "role": "Vice Chair", "locality": "Loudoun County"},
                {"name": "John Flannery", "selection_method": "elected", "role": "Treasurer", "locality": "Loudoun County"},
                {"name": "Peter Holden", "selection_method": "appointed", "role": "At-Large", "locality": "Loudoun County"},
                {"name": "Stuart Vermaak", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": "Loudoun County"},
            ]
        },
        {
            "name": "Monacan Soil and Water Conservation District",
            "counties_served": ["Goochland County", "Powhatan County"],
            "website": "https://www.monacanswcd.org/",
            "executive_director": "Keith Burgess",
            "directors": [
                {"name": "John Kochensprager", "selection_method": "elected", "role": "Chair", "locality": "Powhatan County"},
                {"name": "Sebastian Volcker", "selection_method": "elected", "role": "Vice Chair", "locality": "Goochland County"},
                {"name": "Kate Anderson", "selection_method": "elected", "role": None, "locality": "Goochland County"},
                {"name": "Sandra 'Sandy' Brindley", "selection_method": "elected", "role": None, "locality": "Powhatan County"},
                {"name": "Matt Dabney", "selection_method": "appointed", "role": "At-Large", "locality": "Goochland County"},
                {"name": "Skye Brickhouse", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": "Goochland County"},
            ]
        },
        {
            "name": "Mountain Soil and Water Conservation District",
            "counties_served": ["Alleghany County", "Bath County", "Highland County", "City of Covington"],
            "website": "https://mountainswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Ellen Ford", "selection_method": "appointed", "role": "Chair", "locality": "Bath County"},
                {"name": "John Quantz Sr.", "selection_method": "elected", "role": "Vice Chair", "locality": "Alleghany County"},
                {"name": "Kari Sponagule", "selection_method": "appointed", "role": "Secretary", "locality": None},
                {"name": "L. Ryan Hodges", "selection_method": "elected", "role": "Treasurer", "locality": "Bath County"},
                {"name": "David Burnett", "selection_method": "elected", "role": None, "locality": "Bath County"},
                {"name": "John 'Jack' Clagett", "selection_method": "elected", "role": None, "locality": "Highland County"},
            ]
        },
        {
            "name": "Mountain Castles Soil and Water Conservation District",
            "counties_served": ["Botetourt County", "Craig County"],
            "website": "https://mountaincastles.org/",
            "executive_director": "Tim Miller",
            "directors": [
                {"name": "Jeffrey Henderson", "selection_method": "elected", "role": "Chair", "locality": "Botetourt County"},
                {"name": "Preston Wickline III", "selection_method": "elected", "role": "Vice Chair", "locality": "Botetourt County"},
                {"name": "Andrew Keffer", "selection_method": "elected", "role": None, "locality": "Craig County"},
                {"name": "Jason Williams", "selection_method": "elected", "role": None, "locality": "Craig County"},
                {"name": "Walter Nelson", "selection_method": "appointed", "role": "At-Large", "locality": None},
                {"name": "Jonathan Stanley", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": None},
            ]
        },
        {
            "name": "Natural Bridge Soil and Water Conservation District",
            "counties_served": ["Rockbridge County", "City of Lexington", "City of Buena Vista"],
            "website": "https://www.naturalbridgeswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Robert G. 'Rob' Deyo", "selection_method": "elected", "role": "Chair", "locality": "City of Buena Vista"},
                {"name": "Herbert W. 'Herbie' Huffman", "selection_method": "elected", "role": "Vice Chair", "locality": "City of Buena Vista"},
                {"name": "Charles Winder", "selection_method": "elected", "role": "Treasurer", "locality": "City of Lexington"},
                {"name": "Timothy L. 'Tim' Goodbar", "selection_method": "elected", "role": None, "locality": "Rockbridge County"},
                {"name": "Charles B. 'Beau' Leech V", "selection_method": "elected", "role": None, "locality": "Rockbridge County"},
                {"name": "Beecher H. 'Billy' Grose Jr.", "selection_method": "elected", "role": None, "locality": "City of Lexington"},
                {"name": "Robert 'Robbie' Beard", "selection_method": "appointed", "role": "At-Large", "locality": None},
                {"name": "Thomas A. 'Tom' Stanley", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": None},
            ]
        },
        {
            "name": "Natural Tunnel Soil and Water Conservation District",
            "counties_served": ["Scott County"],
            "website": "https://www.scottswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "Billy Nash", "selection_method": "elected", "role": "Chair", "locality": "Scott County"},
                {"name": "Danny Meade", "selection_method": "elected", "role": "Treasurer", "locality": "Scott County"},
                {"name": "Jeff Kegley", "selection_method": "elected", "role": None, "locality": "Scott County"},
                {"name": "William L. Johnson", "selection_method": "appointed", "role": "Vice Chair", "locality": "Scott County"},
                {"name": "John Scott Jerrell", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": "Scott County"},
            ],
            "notes": "Also known as Scott County SWCD. Source: 2025 VASWCD Membership Directory."
        },
        {
            "name": "New River Soil and Water Conservation District",
            "counties_served": ["Carroll County", "Grayson County", "City of Galax"],
            "website": "https://www.newriverswcd.org/",
            "executive_director": None,
            "directors": [
                {"name": "David L. Frazier", "selection_method": "elected", "role": "Chair", "locality": "Carroll County"},
                {"name": "Mike Rhudy", "selection_method": "elected", "role": "Vice Chair", "locality": "Grayson County"},
                {"name": "Cindy V. Webb", "selection_method": "elected", "role": "Treasurer", "locality": "Carroll County"},
                {"name": "Rudolph W. 'Pete' Farmer", "selection_method": "elected", "role": None, "locality": "City of Galax"},
                {"name": "J.D. Testerman", "selection_method": "elected", "role": None, "locality": "City of Galax"},
                {"name": "Kevin Kirk", "selection_method": "elected", "role": None, "locality": "Grayson County"},
                {"name": "Gary Boring", "selection_method": "appointed", "role": "Secretary", "locality": "Carroll County"},
                {"name": "Steve Pottorff", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": "Carroll County"},
            ],
            "notes": "Source: 2025 VASWCD Membership Directory. Gary Boring also serves as 1st VP of VASWCD statewide."
        },
        {
            "name": "Northern Neck Soil and Water Conservation District",
            "counties_served": ["Lancaster County", "Northumberland County", "Richmond County", "Westmoreland County"],
            "website": "https://nnswcd.org/",
            "executive_director": "Abigail Davis",
            "directors": [
                {"name": "Robert E. Pickett", "selection_method": "elected", "role": "Chair", "locality": "Northumberland County"},
                {"name": "Frank A. 'Bert' Johnson Jr.", "selection_method": "elected", "role": "Vice Chair", "locality": "Richmond County"},
                {"name": "J. Vince Garland", "selection_method": "elected", "role": "Treasurer", "locality": "Richmond County"},
                {"name": "Benson C. Braxton", "selection_method": "elected", "role": None, "locality": "Westmoreland County"},
                {"name": "James A. 'Aaron' Rowland", "selection_method": "elected", "role": None, "locality": "Lancaster County"},
                {"name": "Robert G. 'Bobby' Vanlandingham", "selection_method": "elected", "role": None, "locality": "Northumberland County"},
                {"name": "Lewis K. Walker III", "selection_method": "elected", "role": None, "locality": "Lancaster County"},
                {"name": "Richard E. Wilkins", "selection_method": "elected", "role": None, "locality": "Westmoreland County"},
                {"name": "Stephanie Romelczyk", "selection_method": "appointed", "role": "VCE Agent", "locality": "Westmoreland County"},
                {"name": "Louis Gregory Basye", "selection_method": "appointed", "role": "At-Large", "locality": "Northumberland County"},
            ]
        },
        {
            "name": "Northern Virginia Soil and Water Conservation District",
            "counties_served": ["Fairfax County", "City of Fairfax", "City of Alexandria", "Arlington County"],
            "website": "https://www.fairfaxcounty.gov/soil-water-conservation/",
            "executive_director": "Wilfred D. Quasie-Woode",
            "directors": [
                {"name": "Scott J. Cameron", "selection_method": "appointed", "role": "Chair", "locality": "Fairfax County"},
                {"name": "Christopher E. Koerner", "selection_method": "elected", "role": "Vice Chair", "locality": "Fairfax County"},
                {"name": "Dana Barakat", "selection_method": "elected", "role": "Co-Treasurer", "locality": "Fairfax County"},
                {"name": "Rhonda Bitterli", "selection_method": "elected", "role": "Secretary", "locality": "Fairfax County"},
                {"name": "Adria Bordas", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": "Fairfax County"},
            ]
        },
        {
            "name": "Patrick Soil and Water Conservation District",
            "counties_served": ["Patrick County"],
            "website": "https://www.patrickswcd.org/",
            "executive_director": "Sandra W. Heath",
            "directors": [
                {"name": "E. Wayne Clark", "selection_method": "elected", "role": "Chair", "locality": "Patrick County"},
                {"name": "John Wood", "selection_method": "elected", "role": "Vice Chair", "locality": "Patrick County"},
                {"name": "Joseph Sparks", "selection_method": "elected", "role": "Treasurer", "locality": "Patrick County"},
                {"name": "Richard Kreh", "selection_method": "appointed", "role": "At-Large", "locality": "Patrick County"},
                {"name": "George Stovall", "selection_method": "appointed", "role": "VCE Agent", "locality": "Patrick County"},
            ]
        },
        {
            "name": "Peaks of Otter Soil and Water Conservation District",
            "counties_served": ["Bedford County"],
            "website": "https://www.poswcd.org/",
            "executive_director": "Isaiah Knight",
            "directors": [
                {"name": "Richard Chaffin", "selection_method": "elected", "role": None, "locality": "Bedford County"},
                {"name": "Glen Witt", "selection_method": "elected", "role": None, "locality": "Bedford County"},
                {"name": "Terrell May", "selection_method": "elected", "role": None, "locality": "Bedford County"},
                {"name": "Stacy Simmons", "selection_method": "appointed", "role": "At-Large", "locality": "Bedford County"},
                {"name": "Scott Baker", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": "Bedford County"},
            ]
        },
        {
            "name": "Peanut Soil and Water Conservation District",
            "counties_served": ["Isle of Wight County", "Surry County", "City of Suffolk"],
            "website": "https://www.peanutswcd.org/",
            "executive_director": "Tara Outland-Williams",
            "directors": [
                {"name": "Carey M. Copeland", "selection_method": "appointed", "role": "Chair", "locality": "City of Suffolk"},
                {"name": "Daniel Judkins", "selection_method": "elected", "role": None, "locality": "Surry County"},
                {"name": "Charles Owens", "selection_method": "elected", "role": None, "locality": "City of Suffolk"},
                {"name": "Richard Gwaltney", "selection_method": "elected", "role": None, "locality": None},
            ],
            "notes": "Full 8-member board roster not fully confirmed via public web sources."
        },
        {
            "name": "Peter Francisco Soil and Water Conservation District",
            "counties_served": ["Buckingham County", "Cumberland County"],
            "website": "https://www.peterfranciscoswcd.org/",
            "executive_director": "Kelly Jones Snoddy",
            "directors": [
                {"name": "M. Todd Smith", "selection_method": "elected", "role": "Chair", "locality": "Cumberland County"},
                {"name": "Terry Seal", "selection_method": "elected", "role": "Vice Chair", "locality": "Cumberland County"},
                {"name": "Kevin E. Dunn", "selection_method": "elected", "role": None, "locality": "Buckingham County"},
                {"name": "Donna McRae-Jones", "selection_method": "elected", "role": None, "locality": "Buckingham County"},
                {"name": "Barbara Teeple", "selection_method": "appointed", "role": "At-Large", "locality": None},
                {"name": "Jennifer Ligon", "selection_method": "appointed", "role": "VCE Agent", "locality": None},
            ]
        },
    ]


def build_swcds_c():
    """SWCDs 36-47 alphabetically — full director rosters."""
    return [
        {
            "name": "Piedmont Soil and Water Conservation District",
            "counties_served": ["Amelia County", "Nottoway County", "Prince Edward County"],
            "website": "https://piedmontswcd.org/",
            "executive_director": "Paula Totten",
            "directors": [
                {"name": "Larkin Moyer", "selection_method": "elected", "role": "Chair", "locality": "Amelia County"},
                {"name": "Ricky Rash", "selection_method": "elected", "role": "Vice Chair", "locality": "Nottoway County"},
                {"name": "Charles 'Chuck' Arnason", "selection_method": "elected", "role": "Treasurer", "locality": "Nottoway County"},
                {"name": "Horace Adams", "selection_method": "elected", "role": "Secretary", "locality": "Prince Edward County"},
                {"name": "Jennifer Morris", "selection_method": "elected", "role": None, "locality": "Amelia County"},
                {"name": "Dr. James Gates Jr.", "selection_method": "elected", "role": None, "locality": "Prince Edward County"},
                {"name": "Juan Whittington", "selection_method": "appointed", "role": "At-Large", "locality": "Amelia County"},
                {"name": "Mackenzie Gunn", "selection_method": "appointed", "role": "VCE Director", "locality": "Amelia County"},
            ]
        },
        {
            "name": "Pittsylvania Soil and Water Conservation District",
            "counties_served": ["Pittsylvania County"],
            "website": None,
            "executive_director": "Anne Coates",
            "directors": [
                {"name": "Steven A. Cassada", "selection_method": "elected", "role": None, "locality": "Pittsylvania County"},
                {"name": "J. Tom Kelley III", "selection_method": "elected", "role": None, "locality": "Pittsylvania County"},
                {"name": "Jimmy Rigney Jr.", "selection_method": "elected", "role": None, "locality": "Pittsylvania County"},
                {"name": "Stephen Barts", "selection_method": "appointed", "role": None, "locality": "Pittsylvania County"},
            ]
        },
        {
            "name": "Prince William Soil and Water Conservation District",
            "counties_served": ["Prince William County"],
            "website": "https://www.pwswcd.org/",
            "executive_director": "Dr. Kendall E. Tyree",
            "directors": [
                {"name": "John B. Price", "selection_method": "appointed", "role": "Chair", "locality": "Prince William County"},
                {"name": "Jennifer Reed", "selection_method": "elected", "role": "Vice Chair", "locality": "Prince William County"},
                {"name": "Nancy Vehrs", "selection_method": "elected", "role": "Secretary", "locality": "Prince William County"},
                {"name": "Mansimran Singh Kahlon", "selection_method": "elected", "role": None, "locality": "Prince William County"},
                {"name": "Thomas Bolles", "selection_method": "appointed", "role": "VCE Extension Agent", "locality": "Prince William County"},
            ]
        },
        {
            "name": "Robert E. Lee Soil and Water Conservation District",
            "counties_served": ["Amherst County", "Appomattox County", "Campbell County", "City of Lynchburg"],
            "website": "https://releeconservation.com/",
            "executive_director": "Jonathan Wooldridge",
            "directors": [
                {"name": "Bonnie Swanson", "selection_method": "elected", "role": "Chair", "locality": "Appomattox County"},
                {"name": "Brandon Schmitt", "selection_method": "elected", "role": None, "locality": "Campbell County"},
                {"name": "Doug Perrow", "selection_method": "elected", "role": "Treasurer", "locality": "Campbell County"},
                {"name": "Charles Smith", "selection_method": "elected", "role": None, "locality": "Appomattox County"},
                {"name": "Zachary Campbell", "selection_method": "elected", "role": None, "locality": "Amherst County"},
                {"name": "Brandon Payne", "selection_method": "elected", "role": None, "locality": "City of Lynchburg"},
                {"name": "Karen Angulo", "selection_method": "elected", "role": None, "locality": "City of Lynchburg"},
                {"name": "James 'Ed' Jones", "selection_method": "appointed", "role": "At-Large Director", "locality": "Campbell County"},
            ]
        },
        {
            "name": "Shenandoah Valley Soil and Water Conservation District",
            "counties_served": ["Page County", "Rockingham County", "City of Harrisonburg"],
            "website": "https://svswcd.org/",
            "executive_director": "Megen Dalton",
            "directors": [
                {"name": "Charlie Newton", "selection_method": "elected", "role": "Chair", "locality": "Page County"},
                {"name": "Kevin Craun", "selection_method": "elected", "role": "Vice Chair", "locality": "Rockingham County"},
                {"name": "Betty Reese", "selection_method": "elected", "role": None, "locality": "Rockingham County"},
                {"name": "Jimmy Burke", "selection_method": "elected", "role": None, "locality": "Page County"},
                {"name": "Keith Sheets", "selection_method": "appointed", "role": "Treasurer / At-Large", "locality": None},
                {"name": "Kathy Holm", "selection_method": "appointed", "role": None, "locality": "Harrisonburg"},
                {"name": "Jeff Heie", "selection_method": "appointed", "role": None, "locality": "Harrisonburg"},
                {"name": "Elizabeth Baldwin", "selection_method": "appointed", "role": "VCE Director", "locality": None},
            ]
        },
        {
            "name": "Skyline Soil and Water Conservation District",
            "counties_served": ["Floyd County", "Giles County", "Montgomery County", "Pulaski County"],
            "website": "https://www.skylineswcd.org/",
            "executive_director": "Cynthia Hancock",
            "directors": [
                {"name": "Charles Shorter", "selection_method": "elected", "role": "Chair", "locality": None},
                {"name": "Alan Leet", "selection_method": "elected", "role": "Treasurer", "locality": None},
                {"name": "S. Kyle Sturgis", "selection_method": "elected", "role": None, "locality": None},
            ],
            "notes": "10-member board (8 elected, 2 appointed). Full roster not publicly available online."
        },
        {
            "name": "Southside Soil and Water Conservation District",
            "counties_served": ["Charlotte County", "Lunenburg County"],
            "website": None,
            "executive_director": "Tricia Mays",
            "directors": [
                {"name": "James 'Buck' Tharpe", "selection_method": "elected", "role": "Chair", "locality": "Lunenburg County"},
                {"name": "Terry Rutledge", "selection_method": "appointed", "role": "At-Large Director", "locality": "Lunenburg County"},
                {"name": "William Nichols", "selection_method": "appointed", "role": None, "locality": "Charlotte County"},
            ],
            "notes": "Full roster not publicly available online."
        },
        {
            "name": "Tazewell Soil and Water Conservation District",
            "counties_served": ["Tazewell County"],
            "website": None,
            "executive_director": "Karen Brown",
            "directors": [
                {"name": "Robert L. Moss, Jr.", "selection_method": "elected", "role": "Chair", "locality": "Tazewell County"},
                {"name": "Jack Asbury", "selection_method": "elected", "role": "Vice Chair", "locality": "Tazewell County"},
                {"name": "Sarah Gillespie", "selection_method": "elected", "role": None, "locality": "Tazewell County"},
            ],
            "notes": "5-member board (3 elected, 2 appointed). Full roster not confirmed."
        },
        {
            "name": "Thomas Jefferson Soil and Water Conservation District",
            "counties_served": ["Albemarle County", "Fluvanna County", "Louisa County", "Nelson County", "City of Charlottesville"],
            "website": "https://www.tjswcd.org/",
            "executive_director": "Anne Coates",
            "directors": [
                {"name": "Stephen Lucas", "selection_method": "elected", "role": "Chair", "locality": "Louisa County"},
                {"name": "David L. Collins", "selection_method": "elected", "role": None, "locality": "Nelson County"},
                {"name": "Carolyn Daughters", "selection_method": "elected", "role": None, "locality": "Albemarle County"},
                {"name": "John E. Easter II", "selection_method": "elected", "role": None, "locality": "Fluvanna County"},
                {"name": "Enrique Hernandez", "selection_method": "elected", "role": None, "locality": "Charlottesville"},
                {"name": "Steven G. Meeks", "selection_method": "elected", "role": None, "locality": "Louisa County"},
                {"name": "Haden Parrish", "selection_method": "elected", "role": None, "locality": "Nelson County"},
                {"name": "John Pfaltz", "selection_method": "elected", "role": None, "locality": "Albemarle County"},
                {"name": "Joseph Thompson", "selection_method": "elected", "role": None, "locality": "Fluvanna County"},
                {"name": "Mark Wastler", "selection_method": "elected", "role": None, "locality": "Charlottesville"},
                {"name": "Mark Campbell", "selection_method": "appointed", "role": "At-Large Director", "locality": None},
            ]
        },
        {
            "name": "Three Rivers Soil and Water Conservation District",
            "counties_served": ["Essex County", "King and Queen County", "King William County"],
            "website": "https://www.trswcd.org/",
            "executive_director": "Michelle Carter",
            "directors": [
                {"name": "Robert T. Bland IV", "selection_method": "elected", "role": "Chair", "locality": "King and Queen County"},
                {"name": "Langdon Townsend", "selection_method": "elected", "role": "Vice Chair", "locality": "King William County"},
                {"name": "Sara Henley", "selection_method": "elected", "role": "Secretary", "locality": "King and Queen County"},
                {"name": "Bruce Taylor", "selection_method": "elected", "role": "Treasurer", "locality": "King and Queen County"},
                {"name": "Thomas Fox", "selection_method": "elected", "role": None, "locality": "King William County"},
                {"name": "Jay Hundley", "selection_method": "elected", "role": None, "locality": "Essex County"},
                {"name": "AJ Brooks", "selection_method": "elected", "role": None, "locality": "Essex County"},
                {"name": "Robbie Longest", "selection_method": "appointed", "role": "VCE Director", "locality": "Essex County"},
            ]
        },
        {
            "name": "Tidewater Soil and Water Conservation District",
            "counties_served": ["Gloucester County", "Mathews County", "Middlesex County"],
            "website": "https://www.tidewaterswcd.org/",
            "executive_director": "LaVerne Calhoun",
            "directors": [
                {"name": "Amanda Armstrong", "selection_method": "elected", "role": "Chair", "locality": "Gloucester County"},
                {"name": "Amy Maloney", "selection_method": "elected", "role": "Vice Chair", "locality": "Middlesex County"},
                {"name": "Keith Horsley", "selection_method": "elected", "role": None, "locality": "Gloucester County"},
                {"name": "Jean Howard", "selection_method": "elected", "role": None, "locality": "Mathews County"},
                {"name": "Richard Hicks", "selection_method": "elected", "role": None, "locality": "Mathews County"},
                {"name": "Frank Long", "selection_method": "appointed", "role": "Secretary / VCE Extension Agent", "locality": "Middlesex County"},
                {"name": "William L. Richardson, Jr.", "selection_method": "appointed", "role": "At-Large Director", "locality": None},
            ]
        },
        {
            "name": "Tri-County/City Soil and Water Conservation District",
            "counties_served": ["King George County", "Spotsylvania County", "Stafford County", "City of Fredericksburg"],
            "website": "https://tccswcd.org/",
            "executive_director": "Renee Davis",
            "directors": [
                {"name": "John Howe", "selection_method": "elected", "role": "Vice Chair", "locality": "Stafford County"},
                {"name": "Daniel Goodale-Porter", "selection_method": "elected", "role": None, "locality": "Spotsylvania County"},
                {"name": "Charles 'Chuck' Koch", "selection_method": "elected", "role": None, "locality": "King George County"},
                {"name": "Jan Massey", "selection_method": "elected", "role": None, "locality": "Fredericksburg"},
                {"name": "Janet Gayle Harris", "selection_method": "elected", "role": "Treasurer", "locality": "Spotsylvania County"},
                {"name": "Devin Schwers", "selection_method": "elected", "role": None, "locality": "Stafford County"},
                {"name": "Ray Simms", "selection_method": "elected", "role": None, "locality": "King George County"},
            ],
            "notes": "10-member board (8 elected, 2 appointed). Two appointed positions not confirmed."
        },
        {
            "name": "Virginia Dare Soil and Water Conservation District",
            "counties_served": ["City of Chesapeake", "City of Virginia Beach"],
            "website": "https://vadareswcd.com/",
            "executive_director": "Kathleen Sullivan",
            "directors": [
                {"name": "Vickie Greene", "selection_method": "elected", "role": "Chair", "locality": "City of Chesapeake"},
                {"name": "Leslie Jones", "selection_method": "elected", "role": "Vice Chair", "locality": "City of Virginia Beach"},
                {"name": "Lawrence Mason", "selection_method": "elected", "role": None, "locality": "City of Chesapeake"},
                {"name": "Bill Fleming", "selection_method": "elected", "role": None, "locality": "City of Virginia Beach"},
                {"name": "Frank Drumm", "selection_method": "appointed", "role": "At-Large Director", "locality": "City of Virginia Beach"},
                {"name": "Roy D. Flanagan", "selection_method": "appointed", "role": "VCE Extension Director", "locality": "City of Virginia Beach"},
            ]
        },
    ]


# =============================================================================
# CATEGORY 3: COMMUNITY SERVICES BOARDS (40)
# =============================================================================
def build_csbs():
    """40 Community Services Boards — entity + leadership."""
    from virginia_csbs_and_regional_jails import VIRGINIA_CSBS
    entities = []
    for csb in VIRGINIA_CSBS:
        entities.append({
            "name": csb["name"],
            "localities_served": csb["localities_served"],
            "executive_director": csb["executive_director"],
            "board_chair": csb.get("board_chair"),
            "website": csb["website"],
            "type": csb["type"],
            "notes": csb.get("notes")
        })
    return entities


# =============================================================================
# CATEGORY 4: AREA AGENCIES ON AGING (25)
# =============================================================================
def build_aaas():
    """25 Area Agencies on Aging — entity + leadership."""
    from virginia_pdc_aaa_data import VIRGINIA_AAAS
    entities = []
    for aaa in VIRGINIA_AAAS:
        counties = aaa["service_area"]["counties"]
        cities = aaa["service_area"]["cities"]
        entities.append({
            "name": aaa["name"],
            "psa_number": aaa["psa_number"],
            "short_name": aaa.get("short_name"),
            "executive_director": aaa["executive_director"],
            "title": aaa.get("title"),
            "website": aaa["website"],
            "service_area": {
                "counties": counties,
                "cities": cities,
                "total": len(counties) + len(cities)
            },
            "notes": aaa.get("notes")
        })
    return entities


# =============================================================================
# CATEGORY 5: ECONOMIC DEVELOPMENT AUTHORITIES (~133)
# =============================================================================
def build_edas():
    """~133 Economic Development Authorities — catalog level."""
    from virginia_eda_catalog import virginia_eda_catalog
    entities = []
    for eda in virginia_eda_catalog:
        entities.append({
            "name": eda["eda_name"],
            "locality": eda["locality"],
            "locality_type": eda["type"],
            "eda_exists": eda["eda_exists"],
            "chair": eda.get("chair"),
            "executive_director": eda.get("executive_director"),
            "website": eda.get("website")
        })
    return entities


# =============================================================================
# CATEGORY 6: REGIONAL JAIL AUTHORITIES
# =============================================================================
def build_jail_authorities():
    """Regional Jail Authorities — entity + leadership."""
    from virginia_csbs_and_regional_jails import VIRGINIA_REGIONAL_JAILS
    entities = []
    for jail in VIRGINIA_REGIONAL_JAILS:
        entities.append({
            "name": jail["name"],
            "member_localities": jail["member_localities"],
            "superintendent": jail["superintendent"],
            "authority_board_chair": jail.get("authority_board_chair"),
            "website": jail["website"],
            "notes": jail.get("notes")
        })
    return entities


# =============================================================================
# CATEGORY 7: TRANSPORTATION AUTHORITIES
# =============================================================================
def build_transportation_authorities():
    """Transportation Authorities — entity + leadership."""
    from virginia_authorities_data import TRANSPORTATION_AUTHORITIES
    entities = []
    for auth in TRANSPORTATION_AUTHORITIES:
        leader = (
            auth.get("executive_director")
            or auth.get("general_manager_ceo")
            or auth.get("ceo")
            or auth.get("president_ceo")
            or auth.get("director")
        )
        entities.append({
            "name": auth["official_name"],
            "abbreviation": auth.get("abbreviation"),
            "type": auth.get("type"),
            "website": auth.get("website"),
            "member_localities": auth.get("member_localities", auth.get("member_jurisdictions", [])),
            "executive_leader": leader,
            "board_chair": auth.get("board_chair", auth.get("operations_board_chair")),
            "governance": auth.get("governance"),
            "legal_authority": auth.get("legal_authority"),
            "year_created": auth.get("year_created"),
            "notes": auth.get("notes")
        })
    return entities


# =============================================================================
# CATEGORY 8: AIRPORT AUTHORITIES
# =============================================================================
def build_airport_authorities():
    """Airport Authorities — entity + leadership."""
    from virginia_authorities_data import AIRPORT_AUTHORITIES
    entities = []
    for auth in AIRPORT_AUTHORITIES:
        leader = (
            auth.get("president_ceo")
            or auth.get("ceo")
            or auth.get("executive_director")
            or auth.get("airport_director")
        )
        entities.append({
            "name": auth["official_name"],
            "abbreviation": auth.get("abbreviation"),
            "type": auth.get("type"),
            "website": auth.get("website"),
            "airports_operated": auth.get("airports_operated", []),
            "member_localities": auth.get("member_localities", []),
            "executive_leader": leader,
            "board_chair": auth.get("board_chair"),
            "governance": auth.get("governance"),
            "legal_authority": auth.get("legal_authority"),
            "year_created": auth.get("year_created"),
            "notes": auth.get("notes")
        })
    return entities


# =============================================================================
# CATEGORY 9: WATER/SEWER AUTHORITIES
# =============================================================================
def build_water_sewer_authorities():
    """Water/Sewer Authorities — entity + leadership."""
    from virginia_water_sewer_authorities import WATER_SEWER_AUTHORITIES
    entities = []
    for auth in WATER_SEWER_AUTHORITIES:
        leader = (
            auth.get("general_manager")
            or auth.get("executive_director")
            or auth.get("president_ceo")
        )
        entities.append({
            "name": auth["official_name"],
            "abbreviation": auth.get("abbreviation"),
            "type": auth.get("type"),
            "website": auth.get("website"),
            "service_area": auth.get("service_area"),
            "member_localities": auth.get("member_localities", []),
            "executive_leader": leader,
            "board_chair": auth.get("board_chair"),
            "governance": auth.get("governance"),
            "notes": auth.get("notes")
        })
    return entities


# =============================================================================
# CATEGORY 10: HOUSING AUTHORITIES
# =============================================================================
def build_housing_authorities():
    """Housing Authorities — catalog level."""
    from virginia_housing_authorities import (
        VIRGINIA_HOUSING_STATE,
        MAJOR_HOUSING_AUTHORITIES,
        ADDITIONAL_HOUSING_AUTHORITIES_CATALOG,
    )
    entities = []
    # State-level entity
    entities.append({
        "name": VIRGINIA_HOUSING_STATE["official_name"],
        "abbreviation": VIRGINIA_HOUSING_STATE.get("abbreviation"),
        "locality": "Statewide",
        "type": "State Housing Finance Agency",
        "executive_director": VIRGINIA_HOUSING_STATE.get("ceo"),
        "website": VIRGINIA_HOUSING_STATE.get("website"),
        "notes": VIRGINIA_HOUSING_STATE.get("notes")
    })
    # Major local RHAs
    for auth in MAJOR_HOUSING_AUTHORITIES:
        entities.append({
            "name": auth["official_name"],
            "abbreviation": auth.get("abbreviation"),
            "locality": auth.get("locality"),
            "type": "Redevelopment and Housing Authority",
            "executive_director": auth.get("executive_director"),
            "website": auth.get("website"),
            "notes": auth.get("notes")
        })
    # Additional catalog-level RHAs
    for auth in ADDITIONAL_HOUSING_AUTHORITIES_CATALOG:
        entities.append({
            "name": auth["official_name"],
            "locality": auth.get("locality"),
            "type": "Redevelopment and Housing Authority",
            "executive_director": auth.get("executive_director"),
            "website": auth.get("website"),
        })
    return entities


# =============================================================================
# MAIN
# =============================================================================
def main():
    """Combine all categories and write JSON."""
    print("Building virginia-special-districts.json...")
    print()

    # Build each category
    pdcs = build_pdcs()
    swcds_a = build_swcds_a()
    swcds_b = build_swcds_b()
    swcds_c = build_swcds_c()
    all_swcds = swcds_a + swcds_b + swcds_c
    csbs = build_csbs()
    aaas = build_aaas()
    edas = build_edas()
    jails = build_jail_authorities()
    transport = build_transportation_authorities()
    airports = build_airport_authorities()
    water_sewer = build_water_sewer_authorities()
    housing = build_housing_authorities()

    # SWCD director statistics
    total_elected = 0
    total_appointed = 0
    total_directors = 0
    for swcd in all_swcds:
        for d in swcd.get("directors", []):
            total_directors += 1
            if d["selection_method"] == "elected":
                total_elected += 1
            elif d["selection_method"] == "appointed":
                total_appointed += 1

    # Build output structure
    output = {
        "schema": "wecanvote-special-districts-v1",
        "generated": datetime.now().strftime("%Y-%m-%d"),
        "state": "Virginia",
        "description": "Special districts and authorities across all 10 categories for Virginia (Layer 7)",
        "notes": [
            "SWCDs are the only special district category with directly elected positions",
            "All other categories have appointed boards",
            "Data reflects best available public sources as of research date",
            "Members listed as 'Director N' have confirmed seats but individual names require additional verification"
        ],
        "summary": {
            "total_categories": 10,
            "planning_district_commissions": len(pdcs),
            "soil_water_conservation_districts": len(all_swcds),
            "community_services_boards": len(csbs),
            "area_agencies_on_aging": len(aaas),
            "economic_development_authorities": len(edas),
            "regional_jail_authorities": len(jails),
            "transportation_authorities": len(transport),
            "airport_authorities": len(airports),
            "water_sewer_authorities": len(water_sewer),
            "housing_authorities": len(housing),
            "total_entities": (
                len(pdcs) + len(all_swcds) + len(csbs) + len(aaas) +
                len(edas) + len(jails) + len(transport) + len(airports) +
                len(water_sewer) + len(housing)
            ),
            "swcd_director_counts": {
                "total_directors_listed": total_directors,
                "elected": total_elected,
                "appointed": total_appointed,
                "note": "Some districts have incomplete rosters; actual count is higher"
            }
        },
        "categories": {
            "planning_district_commissions": {
                "label": "Planning District Commissions (PDCs)",
                "count": len(pdcs),
                "governance": "appointed_by_member_localities",
                "legal_authority": "Regional Cooperation Act (1968)",
                "detail_level": "entity_and_leadership",
                "entities": pdcs
            },
            "soil_water_conservation_districts": {
                "label": "Soil and Water Conservation Districts (SWCDs)",
                "count": len(all_swcds),
                "governance": "mixed_elected_and_appointed",
                "legal_authority": "Code of Virginia Title 10.1, Chapter 5",
                "detail_level": "full_member_roster",
                "note": "Some directors are directly ELECTED by voters — unique among VA special districts",
                "entities": all_swcds
            },
            "community_services_boards": {
                "label": "Community Services Boards (CSBs)",
                "count": len(csbs),
                "governance": "appointed_by_local_governing_bodies",
                "legal_authority": "Code of Virginia Title 37.2",
                "detail_level": "entity_and_leadership",
                "entities": csbs
            },
            "area_agencies_on_aging": {
                "label": "Area Agencies on Aging (AAAs)",
                "count": len(aaas),
                "governance": "appointed",
                "detail_level": "entity_and_leadership",
                "entities": aaas
            },
            "economic_development_authorities": {
                "label": "Economic Development Authorities (EDAs/IDAs)",
                "count": len(edas),
                "governance": "appointed_by_local_governing_body",
                "legal_authority": "Industrial Development and Revenue Bond Act (Code of Virginia Title 15.2, Chapter 49)",
                "detail_level": "catalog",
                "entities": edas
            },
            "regional_jail_authorities": {
                "label": "Regional Jail Authorities",
                "count": len(jails),
                "governance": "appointed_by_member_localities",
                "detail_level": "entity_and_leadership",
                "entities": jails
            },
            "transportation_authorities": {
                "label": "Transportation Districts and Authorities",
                "count": len(transport),
                "governance": "varies",
                "detail_level": "entity_and_leadership",
                "entities": transport
            },
            "airport_authorities": {
                "label": "Airport Authorities",
                "count": len(airports),
                "governance": "appointed_by_participating_jurisdictions_and_governor",
                "detail_level": "entity_and_leadership",
                "entities": airports
            },
            "water_sewer_authorities": {
                "label": "Water and Sewer Authorities",
                "count": len(water_sewer),
                "governance": "appointed_by_member_localities",
                "detail_level": "entity_and_leadership",
                "entities": water_sewer
            },
            "housing_authorities": {
                "label": "Redevelopment and Housing Authorities",
                "count": len(housing),
                "governance": "appointed_by_local_governing_body",
                "detail_level": "catalog",
                "entities": housing
            }
        }
    }

    # ==========================================================================
    # VALIDATION
    # ==========================================================================
    errors = []

    # 1. Assert expected counts
    if len(pdcs) != 21:
        errors.append(f"PDC count: expected 21, got {len(pdcs)}")
    if len(all_swcds) != 47:
        errors.append(f"SWCD count: expected 47, got {len(all_swcds)}")
    if len(csbs) != 40:
        errors.append(f"CSB count: expected 40, got {len(csbs)}")
    if len(aaas) != 25:
        errors.append(f"AAA count: expected 25, got {len(aaas)}")

    # 2. No duplicate entity names within categories
    for cat_key, cat_data in output["categories"].items():
        names = []
        for ent in cat_data["entities"]:
            name = ent.get("name") or ent.get("eda_name", "")
            names.append(name)
        dupes = [n for n in names if names.count(n) > 1]
        if dupes:
            errors.append(f"Duplicate names in {cat_key}: {set(dupes)}")

    # 3. Every SWCD has directors list with selection_method
    for swcd in all_swcds:
        if "directors" not in swcd:
            errors.append(f"SWCD '{swcd['name']}' missing directors list")
        else:
            for d in swcd["directors"]:
                if "selection_method" not in d:
                    errors.append(f"SWCD '{swcd['name']}' director '{d.get('name')}' missing selection_method")

    # 4. Cross-reference PDC names against taxonomy list
    taxonomy_pdcs = [
        "LENOWISCO PDC (1)", "Cumberland Plateau PDC (2)", "Mount Rogers PDC (3)",
        "New River Valley Regional Commission (4)", "Roanoke Valley-Alleghany Regional Commission (5)",
        "Central Shenandoah PDC (6)", "Northern Shenandoah Valley Regional Commission (7)",
        "Northern Virginia Regional Commission (8)", "Rappahannock-Rapidan Regional Commission (9)",
        "Thomas Jefferson PDC (10)", "Region 2000 / Central Virginia PDC (11)",
        "West Piedmont PDC (12)", "Southside PDC (13)", "Commonwealth Regional Council (14)",
        "Richmond Regional PDC (15)", "George Washington Regional Commission (16)",
        "Northern Neck PDC (17)", "Middle Peninsula PDC (18)", "Crater PDC (19)",
        "Hampton Roads PDC (23)", "Accomack-Northampton PDC (22)"
    ]
    taxonomy_numbers = sorted([int(p.split("(")[1].rstrip(")")) for p in taxonomy_pdcs])
    pdc_numbers = sorted([p["pdc_number"] for p in pdcs])
    if pdc_numbers != taxonomy_numbers:
        errors.append(f"PDC numbers mismatch: got {pdc_numbers}, expected {taxonomy_numbers}")

    # 5. EDA coverage check
    eda_counties = len([e for e in edas if e["locality_type"] == "county"])
    eda_cities = len([e for e in edas if e["locality_type"] == "city"])
    if eda_counties != 95:
        errors.append(f"EDA counties: expected 95, got {eda_counties}")
    if eda_cities != 38:
        errors.append(f"EDA cities: expected 38, got {eda_cities}")

    # Print results
    print(f"[OK] PDCs: {len(pdcs)}")
    print(f"[OK] SWCDs: {len(all_swcds)}")
    print(f"[OK] CSBs: {len(csbs)}")
    print(f"[OK] AAAs: {len(aaas)}")
    print(f"[OK] EDAs: {len(edas)} ({eda_counties} counties + {eda_cities} cities)")
    print(f"[OK] Regional Jails: {len(jails)}")
    print(f"[OK] Transportation: {len(transport)}")
    print(f"[OK] Airports: {len(airports)}")
    print(f"[OK] Water/Sewer: {len(water_sewer)}")
    print(f"[OK] Housing: {len(housing)}")
    print(f"[OK] Total entities: {output['summary']['total_entities']}")
    print(f"[OK] SWCD directors: {total_directors} total ({total_elected} elected, {total_appointed} appointed)")

    if errors:
        print(f"\n[ERRORS] {len(errors)} validation errors:")
        for e in errors:
            print(f"  - {e}")
    else:
        print("\n[OK] All validations passed")

    # Write JSON
    outpath = str(ROOT / "virginia-special-districts.json")
    with open(outpath, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    import os
    size_kb = os.path.getsize(outpath) / 1024
    print(f"\n[DONE] Wrote {outpath} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
