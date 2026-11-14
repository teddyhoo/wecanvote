#!/usr/bin/env python3
"""
Update virginia-school-boards.json with researched school board member names.
Replaces placeholder "Member N" entries with actual names found via web research.
Also updates build-school-boards-json.py and the dashboard HTML.

WeCanVote Project - Layer 6: School Boards
Research date: November 2026
"""

import json
import re
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
JSON_PATH = os.path.join(SCRIPT_DIR, "virginia-school-boards.json")
BUILD_PATH = os.path.join(SCRIPT_DIR, "build-school-boards-json.py")
DASHBOARD_PATH = os.path.join(SCRIPT_DIR, "virginia-political-dashboard.html")

# Researched lookup table: locality name -> replacement member data
# Each entry: { "members": [...], "chair": str|None, "vice_chair": str|None }
# Members list replaces ALL members (both existing real names and placeholders)
# to ensure consistency with current data.

LOOKUP = {
    # === CITIES ===
    "Poquoson": {
        "chair": "Christopher D. Burbage",
        "vice_chair": None,
        "members": [
            {"name": "Christopher D. Burbage", "seat": "Western Precinct", "role": "Chair", "term_expires": 2027},
            {"name": "Kristen Jones", "seat": "Western Precinct", "term_expires": 2028},
            {"name": "Jesse Maxwell", "seat": "Central Precinct", "term_expires": 2027},
            {"name": "Caitlin Orsborne", "seat": "Central Precinct", "term_expires": 2030},
            {"name": "Andrew Dowd", "seat": "Eastern Precinct", "term_expires": 2028},
            {"name": "Lauren Gilbert", "seat": "Eastern Precinct", "term_expires": 2027},
            {"name": "Joseph Coccimiglio", "seat": "At-Large", "term_expires": 2030},
        ]
    },
    "Portsmouth": {
        "chair": "Dr. Cardell C. Patillo Jr.",
        "vice_chair": "Dr. Melvin Cotton Jr.",
        "members": [
            {"name": "Dr. Cardell C. Patillo Jr.", "seat": "At-Large", "role": "Chair", "term_expires": 2026},
            {"name": "Dr. Melvin Cotton Jr.", "seat": "At-Large", "role": "Vice Chair", "term_expires": 2026},
            {"name": "LaKeesha S. Atkinson", "seat": "At-Large", "term_expires": 2028},
            {"name": "Irene S. Boone", "seat": "At-Large", "term_expires": 2028},
            {"name": "Quniana D. Futrell", "seat": "At-Large", "term_expires": 2026},
            {"name": "Arnette D. McSwain", "seat": "At-Large", "term_expires": 2028},
            {"name": "Lateacia A. Sessoms", "seat": "At-Large"},
            {"name": "Tamara L. Shewmake", "seat": "At-Large", "term_expires": 2026},
            {"name": "Dr. Jaclyn T. Walker", "seat": "At-Large", "term_expires": 2028},
        ]
    },
    "Radford": {
        "chair": "Gloria Boyd",
        "vice_chair": "Jane Swing",
        "members": [
            {"name": "Gloria Boyd", "seat": "At-Large", "role": "Chair"},
            {"name": "Jane Swing", "seat": "At-Large", "role": "Vice Chair"},
            {"name": "Chris Calfee", "seat": "At-Large"},
            {"name": "Brian Dobbins", "seat": "At-Large"},
            {"name": "Amanda Winter", "seat": "At-Large"},
        ]
    },
    "Roanoke": {
        "chair": "Rosalyn Houston Langston",
        "vice_chair": "Steve Burns",
        "members": [
            {"name": "Rosalyn Houston Langston", "seat": "At-Large", "role": "Chair"},
            {"name": "Steve Burns", "seat": "At-Large", "role": "Vice Chair"},
            {"name": "Tracy Brown", "seat": "At-Large"},
            {"name": "Regina Joiner", "seat": "At-Large"},
            {"name": "Kara Hare", "seat": "At-Large"},
            {"name": "Donna Littlepage", "seat": "At-Large"},
            {"name": "Derek Kaknes", "seat": "At-Large"},
        ]
    },
    "Salem": {
        "chair": "Andy Raines",
        "vice_chair": "Macel Janoschka",
        "members": [
            {"name": "Andy Raines", "seat": "At-Large", "role": "Chair", "term_expires": 2028},
            {"name": "Macel Janoschka", "seat": "At-Large", "role": "Vice Chair", "term_expires": 2026},
            {"name": "Teresa Sizemore", "seat": "At-Large", "term_expires": 2027},
            {"name": "Mike Crawley", "seat": "At-Large", "term_expires": 2028},
            {"name": "Chris King", "seat": "At-Large", "term_expires": 2027},
        ]
    },
    "Staunton": {
        "chair": "Kristin Siegel",
        "vice_chair": None,
        "members": [
            {"name": "Kristin Siegel", "seat": "At-Large", "role": "Chair", "term_expires": 2026},
            {"name": "Ronald Ramsey", "seat": "At-Large", "term_expires": 2028},
            {"name": "Joann Jeter", "seat": "At-Large", "term_expires": 2028},
            {"name": "Michele Kielty", "seat": "At-Large", "term_expires": 2028},
            {"name": "Fontella Brown-Bundy", "seat": "At-Large", "term_expires": 2026},
            {"name": "Stephanie Mason", "seat": "At-Large", "term_expires": 2026},
        ]
    },

    # === COUNTIES ===
    "Carroll County": {
        "chair": "Jennifer Sowers",
        "vice_chair": "Joey Haynes",
        "members": [
            {"name": "Jennifer Sowers", "seat": "Laurel Fork District", "role": "Chair"},
            {"name": "Joey Haynes", "seat": "Fancy Gap District", "role": "Vice Chair"},
            {"name": "Abigail Burnette", "seat": "Pine Creek District"},
            {"name": "Alvin Davidson", "seat": "Sulphur Springs District"},
            {"name": "Lindsey Utt", "seat": "Pipers Gap District"},
        ]
    },
    "Isle of Wight County": {
        "chair": "Jarad Ford",
        "vice_chair": "Mark Wooster",
        "members": [
            {"name": "Vacant", "seat": "District 1 (Smithfield)", "notes": "Seat vacant as of 2026"},
            {"name": "Mark Wooster", "seat": "District 2 (Windsor)"},
            {"name": "Jarad Ford", "seat": "District 3 (Newport)", "role": "Vice Chair"},
            {"name": "Jason Maresh", "seat": "District 4 (Hardy)"},
            {"name": "Stella Bradshaw", "seat": "District 5 (Carrsville)"},
        ]
    },
    "King and Queen County": {
        "chair": "Celestine Gaines",
        "vice_chair": "Harwood Hall",
        "members": [
            {"name": "Celestine Gaines", "seat": "Newtown District", "role": "Chair"},
            {"name": "Harwood Hall", "seat": "Shanghai District", "role": "Vice Chair"},
            {"name": "Daryl Oakley", "seat": "Buena Vista District"},
            {"name": "Howard Hill", "seat": "St. Stephens District"},
            {"name": "Brenda Lee", "seat": "Stevensville District"},
        ]
    },
    "King George County": {
        "chair": "Colleen Davis",
        "vice_chair": "Carrie Cleveland",
        "members": [
            {"name": "Colleen Davis", "seat": "Dahlgren District", "role": "Chair", "term_expires": 2027},
            {"name": "Carrie Cleveland", "seat": "James Monroe District", "role": "Vice Chair", "term_expires": 2029},
            {"name": "Ed Frank", "seat": "At-Large", "term_expires": 2027},
            {"name": "Cathy Hoover", "seat": "James Madison District", "term_expires": 2027},
            {"name": "Rachel Scott", "seat": "Shiloh District", "term_expires": 2029},
        ]
    },
    "King William County": {
        "chair": "Eric Farmer",
        "vice_chair": "Veda G. Frazier",
        "members": [
            {"name": "Eric Farmer", "seat": "District 2 - Sweet Hall/Courthouse", "role": "Chair"},
            {"name": "Veda G. Frazier", "seat": "At-Large", "role": "Vice Chair"},
            {"name": "Lindsey Catlett", "seat": "District 3 - Aylett"},
            {"name": "Scott Wassenberg", "seat": "District 4 - Manquin"},
            {"name": "Patricia Atkins", "seat": "District 5 - Mangohick"},
        ]
    },
    "Lancaster County": {
        "chair": "Joan Gravatt",
        "vice_chair": "Cindy Clarke",
        "members": [
            {"name": "Faith Kemp", "seat": "District 1"},
            {"name": "Kenya Moody", "seat": "District 2"},
            {"name": "Cindy Clarke", "seat": "District 3", "role": "Vice Chair"},
            {"name": "Joan Gravatt", "seat": "District 4", "role": "Chair"},
            {"name": "Margaret Socey", "seat": "District 5"},
        ]
    },
    "Lee County": {
        "chair": "Armor Persons",
        "vice_chair": "William F. Ribble Jr.",
        "members": [
            {"name": "Samuel Fisher", "seat": "District 1"},
            {"name": "Melisa W. Giovannelli", "seat": "District 2"},
            {"name": "William F. Ribble Jr.", "seat": "District 3", "role": "Vice Chair"},
            {"name": "Debbie Jordan", "seat": "District 4"},
            {"name": "Armor Persons", "seat": "District 5", "role": "Chair"},
        ]
    },
    "Loudoun County": {
        "chair": "April Chandler",
        "vice_chair": "Anne Donohue",
        "members": [
            {"name": "April Chandler", "seat": "Algonkian District", "role": "Chair"},
            {"name": "Anne Donohue", "seat": "At-Large", "role": "Vice Chair"},
            {"name": "Deana Griffiths", "seat": "Ashburn District"},
            {"name": "Ross Svenson", "seat": "Broad Run District"},
            {"name": "Kari LaBell", "seat": "Catoctin District"},
            {"name": "Jon Pepper", "seat": "Dulles District"},
            {"name": "Lauren Shernoff", "seat": "Leesburg District"},
            {"name": "Dr. Sumera Rashid", "seat": "Little River District"},
            {"name": "Amy Riccardi", "seat": "Sterling District"},
        ]
    },
    "Louisa County": {
        "chair": "Gregory V. Strickland",
        "vice_chair": "Gail O. Proffitt",
        "members": [
            {"name": "Gregory V. Strickland", "seat": "Patrick Henry District", "role": "Chair"},
            {"name": "Gail O. Proffitt", "seat": "Mountain Road District", "role": "Vice Chair"},
            {"name": "Billy A. Seay", "seat": "Louisa District"},
            {"name": "Lloyd Runnett", "seat": "Mineral District"},
            {"name": "Stephen C. Harris", "seat": "Cuckoo District"},
            {"name": "Debbie Hoffman", "seat": "Green Springs District"},
            {"name": "Bernie Hill", "seat": "Jackson District"},
        ]
    },
    "Lunenburg County": {
        "chair": None,
        "vice_chair": None,
        "members": [
            {"name": "Tony Craven", "seat": "District 1"},
            {"name": "Karen Champion", "seat": "District 2"},
            {"name": "Ruby Ingram", "seat": "District 3"},
            {"name": "Melanie Currin", "seat": "District 4"},
            {"name": "Kendall Lee", "seat": "District 5"},
            {"name": "Doug Aubel", "seat": "District 6"},
            {"name": "Cheryl Berumen-Rivas", "seat": "District 7"},
        ]
    },
    "Madison County": {
        "chair": "Gregory Martz",
        "vice_chair": "Graham Davidson",
        "members": [
            {"name": "Gregory Martz", "seat": "At-Large", "role": "Chair"},
            {"name": "Graham Davidson", "seat": "At-Large", "role": "Vice Chair"},
            {"name": "Mitch Dickey", "seat": "At-Large"},
            {"name": "Lauran Gordon", "seat": "At-Large"},
            {"name": "Susanna Wood", "seat": "At-Large"},
        ]
    },
    "Mathews County": {
        "chair": "Dr. Marianne Gibbs",
        "vice_chair": "Linda G. Hodges",
        "members": [
            {"name": "Dr. Marianne Gibbs", "seat": "At-Large", "role": "Chair"},
            {"name": "Linda G. Hodges", "seat": "At-Large", "role": "Vice Chair"},
            {"name": "Mary K. Diggs", "seat": "At-Large"},
            {"name": "Robert A. Dobson", "seat": "At-Large"},
            {"name": "Calvin G. Morgan", "seat": "At-Large"},
        ]
    },
    "Mecklenburg County": {
        "chair": None,
        "vice_chair": None,
        "members": [
            {"name": "Lindell Palmer", "seat": "District 1"},
            {"name": "Dora Garner", "seat": "District 2"},
            {"name": "Donna Coleman", "seat": "District 3"},
            {"name": "Travis Wright", "seat": "District 4"},
            {"name": "Eleesha Chaney", "seat": "District 5"},
            {"name": "Jason Winter", "seat": "District 6"},
            {"name": "Dan Arnold", "seat": "District 7"},
            {"name": "Ricky Allgood", "seat": "District 8"},
            {"name": "Glenn Edwards", "seat": "District 9"},
        ]
    },
    "Middlesex County": {
        "chair": "Dr. Dana Burnett",
        "vice_chair": "Tiffany Robins",
        "members": [
            {"name": "Karen McMinn", "seat": "Hartfield District"},
            {"name": "Dr. Dana Burnett", "seat": "Saluda District", "role": "Chair"},
            {"name": "Tiffany Robins", "seat": "Pinetop District", "role": "Vice Chair"},
            {"name": "Elliott Reed", "seat": "Jamaica District"},
            {"name": "Thomas Kennedy", "seat": "Harmony Village District"},
        ]
    },
    "Montgomery County": {
        "chair": "Laura Purcell",
        "vice_chair": "Derek Rountree",
        "members": [
            {"name": "Matthew Roberts", "seat": "District A", "term_expires": 2029},
            {"name": "Penny Franklin", "seat": "District B", "term_expires": 2027},
            {"name": "Dana Partin", "seat": "District C", "term_expires": 2029},
            {"name": "Jamie M. Bond", "seat": "District D", "term_expires": 2029},
            {"name": "Derek Rountree", "seat": "District E", "role": "Vice Chair", "term_expires": 2027},
            {"name": "Laura Purcell", "seat": "District F", "role": "Chair", "term_expires": 2027},
            {"name": "Ed Gitre", "seat": "District G", "term_expires": 2027},
        ]
    },
    "Nelson County": {
        "chair": None,
        "vice_chair": None,
        "members": [
            {"name": "Joe Kennedy", "seat": "East District"},
            {"name": "Dr. Stacy Rush", "seat": "Central District"},
            {"name": "Joe Richardson", "seat": "North District"},
            {"name": "Shannon Powell", "seat": "South District"},
            {"name": "Ceaser Perkins", "seat": "West District"},
        ]
    },
    "New Kent County": {
        "chair": "Ron Vaught",
        "vice_chair": "Heather Mae Donbrosky",
        "members": [
            {"name": "Jessica Stewart", "seat": "District 1"},
            {"name": "Helena Cunha", "seat": "District 2"},
            {"name": "Heather Mae Donbrosky", "seat": "District 3", "role": "Vice Chair"},
            {"name": "Ron Vaught", "seat": "District 4", "role": "Chair"},
            {"name": "Gregory B. Reimer", "seat": "District 5"},
        ]
    },
    "Northampton County": {
        "chair": None,
        "vice_chair": None,
        "members": [
            {"name": "Liz Jones", "seat": "District 1"},
            {"name": "Wayne Bell Jr.", "seat": "District 2"},
            {"name": "Betty Borden", "seat": "District 3"},
            {"name": "Jo Ann Pennington-Molera", "seat": "District 4"},
            {"name": "Ian Brenson", "seat": "District 5"},
            {"name": "Joseph E. Andrews", "seat": "At-Large"},
            {"name": "Jill Bieri", "seat": "At-Large"},
        ]
    },
    "Northumberland County": {
        "chair": "Betty Christopher",
        "vice_chair": "Dana O'Bier",
        "members": [
            {"name": "Dana O'Bier", "seat": "District 1", "role": "Vice Chair"},
            {"name": "Dr. Cheryl Davis", "seat": "District 2"},
            {"name": "Denise Mazyck", "seat": "District 3"},
            {"name": "Betty Christopher", "seat": "District 4", "role": "Chair"},
            {"name": "Dr. Dave Curran", "seat": "District 5"},
        ]
    },
    "Nottoway County": {
        "chair": "Shelli Hinton",
        "vice_chair": "James Higgins",
        "members": [
            {"name": "William Outlaw", "seat": "District 1"},
            {"name": "James Higgins", "seat": "District 2", "role": "Vice Chair"},
            {"name": "Damien M. Rowe", "seat": "District 3"},
            {"name": "James Fowlkes III", "seat": "District 4"},
            {"name": "Shelli Hinton", "seat": "District 5", "role": "Chair"},
        ]
    },
    "Scott County": {
        "chair": "David M. Templeton",
        "vice_chair": "L. Stephen Sallee Jr.",
        "members": [
            {"name": "David M. Templeton", "seat": "District 1", "role": "Chair"},
            {"name": "L. Stephen Sallee Jr.", "seat": "District 2", "role": "Vice Chair"},
            {"name": "Daniel Meade", "seat": "District 3"},
            {"name": "William Houseright", "seat": "District 4"},
            {"name": "Patricia Edwards", "seat": "District 5"},
            {"name": "Robin Hood", "seat": "District 6"},
        ]
    },
    "Shenandoah County": {
        "chair": "Larry E. Vance",
        "vice_chair": "Whitney L. Pence",
        "members": [
            {"name": "Lewis Michael Scheibe II", "seat": "District 1", "term_expires": 2029},
            {"name": "Thomas A. B. Streett", "seat": "District 2", "term_expires": 2027},
            {"name": "Gloria E. Carlineo", "seat": "District 3", "term_expires": 2027},
            {"name": "Whitney L. Pence", "seat": "District 4", "role": "Vice Chair", "term_expires": 2029},
            {"name": "Larry E. Vance", "seat": "District 5", "role": "Chair", "term_expires": 2029},
            {"name": "Michael D. Rickard", "seat": "District 6"},
        ]
    },
    "Smyth County": {
        "chair": "Susan B. Williams",
        "vice_chair": "Dr. Paul L. Grinstead",
        "members": [
            {"name": "Susan B. Williams", "seat": "Atkins District", "role": "Chair", "term_expires": 2027},
            {"name": "Benjamen L. Adams", "seat": "Chilhowie District", "term_expires": 2029},
            {"name": "Charles Buchanan Jr.", "seat": "North Fork District", "term_expires": 2027},
            {"name": "Lynn M. White", "seat": "Park District", "term_expires": 2027},
            {"name": "Dr. Paul L. Grinstead", "seat": "Royal Oak District", "role": "Vice Chair", "term_expires": 2029},
            {"name": "Sue D. Tilson", "seat": "Rye Valley District", "term_expires": 2027},
            {"name": "Joseph D. Johnson", "seat": "Saltville District", "term_expires": 2029},
        ]
    },
    "Southampton County": {
        "chair": "Brandon Rodgers",
        "vice_chair": "Dr. Jennifer Tindle",
        "members": [
            {"name": "Brandon Rodgers", "seat": "District seat", "role": "Chair"},
            {"name": "Dr. Jennifer Tindle", "seat": "At-Large", "role": "Vice Chair"},
            {"name": "Dr. Deborah Goodwyn", "seat": "District seat"},
            {"name": "Michael T. Grizzard", "seat": "District seat"},
            {"name": "Cassandra Hobbs", "seat": "District seat"},
            {"name": "Natalie Dever King", "seat": "District seat"},
            {"name": "Orris Lane", "seat": "District seat"},
            {"name": "Christopher Smith Sr.", "seat": "District seat"},
            {"name": "Jayson C. Williams", "seat": "At-Large"},
        ]
    },
    "Spotsylvania County": {
        "chair": None,
        "vice_chair": None,
        "members": [
            {"name": "Jennifer Craig-Ford", "seat": "Battlefield District"},
            {"name": "Lawrence DiBella", "seat": "Berkeley District"},
            {"name": "Belen Rodas", "seat": "Chancellor District"},
            {"name": "Carol Medawar", "seat": "Courtland District"},
            {"name": "Rich Lieberman", "seat": "Lee Hill District"},
            {"name": "Megan Jackson", "seat": "Livingston District"},
            {"name": "Lorita Daniels", "seat": "Salem District"},
        ]
    },
    "Stafford County": {
        "chair": "Maureen Siegmund",
        "vice_chair": "Maya Guy",
        "members": [
            {"name": "Maya Guy", "seat": "Aquia District", "role": "Vice Chair"},
            {"name": "Dr. Sarah Chase", "seat": "Falmouth District"},
            {"name": "Susan Randall", "seat": "George Washington District"},
            {"name": "Maureen Siegmund", "seat": "Garrisonville District", "role": "Chair"},
            {"name": "Dr. Elizabeth Warner", "seat": "Griffis-Widewater District"},
            {"name": "Alyssa Halstead", "seat": "Hartwood District"},
            {"name": "Patricia Healy", "seat": "Rock Hill District"},
        ]
    },
    "Surry County": {
        "chair": "Roxanne Marr-Shears",
        "vice_chair": None,
        "members": [
            {"name": "Roxanne Marr-Shears", "seat": "District seat", "role": "Chair"},
            {"name": "Sophenia Pierce", "seat": "District seat"},
            {"name": "Faye Perkins", "seat": "District seat"},
            {"name": "Valencia Jones Williams", "seat": "District seat"},
            {"name": "Anthony Washington", "seat": "Claremont District"},
        ]
    },
    "Sussex County": {
        "chair": None,
        "vice_chair": None,
        "members": [
            {"name": "Laurie S. Latham", "seat": "Blackwater District"},
            {"name": "Jeffery L. Gary", "seat": "Courthouse District"},
            {"name": "Roslyn C. Tyler", "seat": "Henry District"},
            {"name": "Linda J. Skipper", "seat": "Stony Creek District"},
            {"name": "Katrina L. Faltz", "seat": "Wakefield District"},
            {"name": "Doris C. Hamlin", "seat": "Waverly District"},
            {"name": "M. E. Morris Jr.", "seat": "Yale District"},
        ]
    },
    "Tazewell County": {
        "chair": "Irene Mullins",
        "vice_chair": "Erik Robinson",
        "members": [
            {"name": "Irene Mullins", "seat": "District seat", "role": "Chair"},
            {"name": "Erik Robinson", "seat": "District seat", "role": "Vice Chair"},
            {"name": "Chris Moir", "seat": "District seat"},
            {"name": "Donna Whittington", "seat": "District seat"},
            {"name": "David Woodard", "seat": "District seat"},
        ]
    },
    "Warren County": {
        "chair": "Dr. Kristen Pence",
        "vice_chair": "Tom McFadden Jr.",
        "members": [
            {"name": "Dr. Kristen Pence", "seat": "South River District", "role": "Chair"},
            {"name": "Tom McFadden Jr.", "seat": "Shenandoah District", "role": "Vice Chair"},
            {"name": "Melanie Salins", "seat": "North River District"},
            {"name": "Sara Jones", "seat": "Happy Creek District"},
            {"name": "George Cline Jr.", "seat": "Fork District"},
        ]
    },
    "Washington County": {
        "chair": None,
        "vice_chair": None,
        "members": [
            {"name": "Sandy Frederick", "seat": "District seat"},
            {"name": "Jenny Nichols", "seat": "Wilson District"},
            {"name": "Crystal Rasnake", "seat": "District seat"},
            {"name": "Debbie Anderson", "seat": "District seat"},
            {"name": "Andy Puckett", "seat": "District seat"},
            {"name": "Adam Wilson", "seat": "District seat"},
            {"name": "Sanders Henderson", "seat": "District seat"},
        ]
    },
    "Westmoreland County": {
        "chair": "Ralph Fallin",
        "vice_chair": "Rosemary Mahan",
        "members": [
            {"name": "Rebecca Minor", "seat": "District 1"},
            {"name": "Rosemary Mahan", "seat": "District 2", "role": "Vice Chair"},
            {"name": "Amy Richards", "seat": "District 3"},
            {"name": "Dr. Daniel Wallace", "seat": "District 4"},
            {"name": "Ralph Fallin", "seat": "At-Large", "role": "Chair"},
        ]
    },
    "Wise County": {
        "chair": "Larry Greear",
        "vice_chair": None,
        "members": [
            {"name": "Larry Greear", "seat": "District seat", "role": "Chair"},
            {"name": "Vicki Williams", "seat": "District seat"},
            {"name": "Sandra Adkins", "seat": "District seat"},
            {"name": "Justin Bevins", "seat": "District seat"},
            {"name": "Mary Dora Smith", "seat": "District seat"},
            {"name": "Angela Owens", "seat": "District seat"},
            {"name": "Martha Jett", "seat": "District seat"},
            {"name": "Stephanie Kern", "seat": "District seat"},
        ]
    },
    "Wythe County": {
        "chair": "Peggy A. Wagy",
        "vice_chair": "Chalmer L. Frye",
        "members": [
            {"name": "Rusty S. Rhea", "seat": "Blacklick District"},
            {"name": "Don L. Goode", "seat": "West Wytheville District"},
            {"name": "Peggy A. Wagy", "seat": "East Wytheville District", "role": "Chair"},
            {"name": "Hillary R. Billings", "seat": "Fort Chiswell District"},
            {"name": "Pamela S. Blair", "seat": "Lead Mines District"},
            {"name": "Chalmer L. Frye", "seat": "Speedwell District", "role": "Vice Chair"},
            {"name": "Julia A. Tomiak", "seat": "At-Large"},
        ]
    },
    "York County": {
        "chair": "Zoran Pajevic",
        "vice_chair": "James E. Richardson",
        "members": [
            {"name": "Mark J. Shafer", "seat": "District 1"},
            {"name": "Zoran Pajevic", "seat": "District 2", "role": "Chair"},
            {"name": "Kimberly S. Goodwin", "seat": "District 3"},
            {"name": "James E. Richardson", "seat": "District 4", "role": "Vice Chair"},
            {"name": "Lynda J. Fairman", "seat": "District 5"},
        ]
    },
}


def update_json():
    """Update virginia-school-boards.json replacing placeholder members."""
    with open(JSON_PATH, "r") as f:
        data = json.load(f)

    updated_count = 0
    for loc in data["localities"]:
        name = loc["name"]
        if name not in LOOKUP:
            continue

        lookup = LOOKUP[name]
        old_members = loc["members"]
        new_members = lookup["members"]

        # Verify seat count matches
        if len(new_members) != loc["total_seats"]:
            print(f"WARNING: {name}: lookup has {len(new_members)} members but total_seats={loc['total_seats']}")

        loc["members"] = new_members
        if lookup["chair"] is not None:
            loc["chair"] = lookup["chair"]
        if lookup["vice_chair"] is not None:
            loc["vice_chair"] = lookup["vice_chair"]

        placeholder_count = sum(1 for m in old_members if m["name"].startswith("Member "))
        updated_count += placeholder_count
        print(f"  Updated {name}: replaced {placeholder_count} placeholder(s)")

    # Write updated JSON
    with open(JSON_PATH, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(f"\nTotal placeholders replaced: {updated_count}")
    return data


def update_build_script():
    """Update build-school-boards-json.py to replace placeholder member entries."""
    with open(BUILD_PATH, "r") as f:
        content = f.read()

    replacements_made = 0

    for locality_name, lookup in LOOKUP.items():
        # Build the replacement member list as Python source
        new_members_lines = []
        for m in lookup["members"]:
            parts = [f'"name": "{m["name"]}"', f'"seat": "{m["seat"]}"']
            if "role" in m:
                parts.append(f'"role": "{m["role"]}"')
            if "term_expires" in m:
                parts.append(f'"term_expires": {m["term_expires"]}')
            if "first_elected" in m:
                parts.append(f'"first_elected": {m["first_elected"]}')
            if "notes" in m:
                parts.append(f'"notes": "{m["notes"]}"')
            new_members_lines.append("{" + ", ".join(parts) + "}")

        # Replace each "Member N" entry in the build script
        for i in range(1, 20):
            member_pattern = f'{{"name": "Member {i}"'
            if member_pattern in content:
                # Find the full dict entry for this member
                idx = content.index(member_pattern)
                # Find the closing brace
                brace_depth = 0
                end_idx = idx
                for j in range(idx, len(content)):
                    if content[j] == "{":
                        brace_depth += 1
                    elif content[j] == "}":
                        brace_depth -= 1
                        if brace_depth == 0:
                            end_idx = j + 1
                            break

                # Check if this Member N belongs to the current locality
                # Look backwards for the locality name
                preceding = content[max(0, idx - 500):idx]
                if f'"name": "{locality_name}"' in preceding or f'"name": "{locality_name.replace(" County", "")}"' in preceding:
                    # Find which member index this should map to
                    # Count how many members come before this one in the locality
                    member_idx = i - 1
                    if member_idx < len(lookup["members"]):
                        m = lookup["members"][member_idx]
                        parts = [f'"name": "{m["name"]}"', f'"seat": "{m["seat"]}"']
                        if "role" in m:
                            parts.append(f'"role": "{m["role"]}"')
                        if "term_expires" in m:
                            parts.append(f'"term_expires": {m["term_expires"]}')
                        if "first_elected" in m:
                            parts.append(f'"first_elected": {m["first_elected"]}')
                        if "notes" in m:
                            parts.append(f'"notes": "{m["notes"]}"')
                        new_entry = "{" + ", ".join(parts) + "}"
                        old_entry = content[idx:end_idx]
                        content = content[:idx] + new_entry + content[end_idx:]
                        replacements_made += 1

    # Also update chair/vice_chair values
    for locality_name, lookup in LOOKUP.items():
        if lookup["chair"]:
            # Replace chair: None with actual chair
            pattern_none = f'"name": "{locality_name}"'
            if pattern_none in content:
                loc_idx = content.index(pattern_none)
                # Find chair field near this locality
                chunk_start = loc_idx
                chunk_end = min(loc_idx + 1000, len(content))
                chunk = content[chunk_start:chunk_end]

                # Replace "chair": None
                old_chair = '"chair": None'
                new_chair = f'"chair": "{lookup["chair"]}"'
                if old_chair in chunk:
                    first_occur = chunk.index(old_chair)
                    abs_pos = chunk_start + first_occur
                    content = content[:abs_pos] + new_chair + content[abs_pos + len(old_chair):]

                # Re-find position since content changed
                if lookup["vice_chair"]:
                    loc_idx2 = content.index(f'"name": "{locality_name}"')
                    chunk2 = content[loc_idx2:loc_idx2 + 1000]
                    old_vc = '"vice_chair": None'
                    new_vc = f'"vice_chair": "{lookup["vice_chair"]}"'
                    if old_vc in chunk2:
                        first_occur2 = chunk2.index(old_vc)
                        abs_pos2 = loc_idx2 + first_occur2
                        content = content[:abs_pos2] + new_vc + content[abs_pos2 + len(old_vc):]

    with open(BUILD_PATH, "w") as f:
        f.write(content)

    print(f"Build script: {replacements_made} member entries updated")


def update_dashboard(data):
    """Update the SCHOOL_MEMBERS JS variable in the dashboard HTML."""
    with open(DASHBOARD_PATH, "r") as f:
        html = f.read()

    # Build the SCHOOL_MEMBERS array from the updated JSON data
    all_members = []
    for loc in data["localities"]:
        members_arr = []
        for m in loc["members"]:
            members_arr.append([m.get("seat", ""), m["name"]])
        all_members.append(members_arr)

    # Convert to JS
    js_data = json.dumps(all_members, ensure_ascii=False)
    new_script = f"<script>var SCHOOL_MEMBERS={js_data};</script>"

    # Replace the existing SCHOOL_MEMBERS script tag
    pattern = r'<script>var SCHOOL_MEMBERS=\[.*?\];</script>'
    match = re.search(pattern, html, re.DOTALL)
    if match:
        html = html[:match.start()] + new_script + html[match.end():]
        with open(DASHBOARD_PATH, "w") as f:
            f.write(html)
        print("Dashboard: SCHOOL_MEMBERS updated")
    else:
        print("WARNING: Could not find SCHOOL_MEMBERS in dashboard HTML")


def verify(data):
    """Verify no placeholders remain and seat counts are correct."""
    total_seats = 0
    remaining_placeholders = 0
    for loc in data["localities"]:
        total_seats += len(loc["members"])
        for m in loc["members"]:
            if m["name"].startswith("Member "):
                remaining_placeholders += 1
                print(f"  REMAINING PLACEHOLDER: {loc['name']} - {m['name']}")

    print(f"\nVerification:")
    print(f"  Total seats: {total_seats} (expected 820)")
    print(f"  Remaining placeholders: {remaining_placeholders}")
    if total_seats == 820 and remaining_placeholders == 0:
        print("  STATUS: ALL GOOD")
    else:
        if total_seats != 820:
            print(f"  WARNING: Seat count mismatch!")
        if remaining_placeholders > 0:
            print(f"  WARNING: {remaining_placeholders} placeholders still remain!")


if __name__ == "__main__":
    print("=== Updating virginia-school-boards.json ===")
    data = update_json()

    print("\n=== Updating build-school-boards-json.py ===")
    update_build_script()

    print("\n=== Updating dashboard HTML ===")
    update_dashboard(data)

    print("\n=== Verification ===")
    verify(data)
