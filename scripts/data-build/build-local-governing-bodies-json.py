#!/usr/bin/env python3
"""
Build virginia-local-governing-bodies.json
Compiles city council and county board of supervisors data for all 133 Virginia localities.
"""
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

def build_cities():
    """Return list of all 38 independent city governing bodies."""
    return [
        {
            "name": "Alexandria",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "All at-large; 3-year terms",
            "mayor_selection": "Directly elected on separate ballot",
            "members": [
                {"name": "Alyia Gaskins", "seat": "Mayor (at-large)", "party": "D", "first_elected": "2021"},
                {"name": "Sarah R. Bagley", "seat": "Vice Mayor (at-large)", "party": "D", "first_elected": "2021"},
                {"name": "John T. Chapman", "seat": "At-large", "party": "D", "first_elected": "2012"},
                {"name": "Canek Aguirre", "seat": "At-large", "party": "D", "first_elected": "2018"},
                {"name": "Abdel-Rahman Elnoubi", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Jacinta E. Greene", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Sandy O. Marks", "seat": "At-large", "party": "D", "first_elected": "2026"}
            ],
            "notes": "Marks won April 2026 special election; first female-majority council in city history"
        },
        {
            "name": "Bristol",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 5,
            "election_method": "All at-large; staggered 4-year terms",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Jake Holmes", "seat": "Mayor (at-large)", "party": "I", "first_elected": "2022"},
                {"name": "Neal Osborne", "seat": "Vice Mayor (at-large)", "party": "I", "first_elected": "2018"},
                {"name": "Anthony Farnum", "seat": "At-large", "party": "I", "first_elected": "Pre-2022"},
                {"name": "Alex Littleton", "seat": "At-large", "party": "I", "first_elected": "Appointed 2026"},
                {"name": "Michael Pollard", "seat": "At-large", "party": "I", "first_elected": "2022"}
            ],
            "notes": "Littleton appointed Feb 2026 replacing Becky Nave"
        },
        {
            "name": "Buena Vista",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "Mayor at-large (2-yr term); 6 from 2 wards (4-yr staggered)",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Jesse Lineberry", "seat": "Mayor (at-large)", "party": "I", "first_elected": "2025"},
                {"name": "Danny Staton", "seat": "Vice Mayor", "party": "I", "first_elected": "2018"},
                {"name": "Michelle Poluikis", "seat": "Council member", "party": "NP", "first_elected": "Pre-2026"},
                {"name": "Ron Cash", "seat": "Council member", "party": "NP", "first_elected": "Pre-2026"},
                {"name": "Amy Gilliam", "seat": "Council member", "party": "I", "first_elected": "2025"},
                {"name": "Stephanie Noel-Branch", "seat": "Council member", "party": "I", "first_elected": "2025"},
                {"name": "William Kerr", "seat": "Council member", "party": "R", "first_elected": "Appointed 2026"}
            ],
            "notes": "Kerr appointed Feb 2026 to fill vacancy"
        },
        {
            "name": "Charlottesville",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 5,
            "election_method": "All at-large; 4-year terms",
            "mayor_selection": "Chosen by council (2-year term)",
            "members": [
                {"name": "Juandiego Wade", "seat": "Mayor (at-large)", "party": "D", "first_elected": "2021"},
                {"name": "Natalie Oschrin", "seat": "Vice Mayor (at-large)", "party": "D", "first_elected": "2023"},
                {"name": "Michael Payne", "seat": "At-large", "party": "D", "first_elected": "2019"},
                {"name": "Lloyd Snook", "seat": "At-large", "party": "D", "first_elected": "2019"},
                {"name": "Jen Fleisher", "seat": "At-large", "party": "D", "first_elected": "2025"}
            ],
            "notes": "Used ranked-choice voting for first time in 2025"
        },
        {
            "name": "Chesapeake",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 9,
            "election_method": "All at-large; nonpartisan; 4-year staggered terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Dr. Richard W. West", "seat": "Mayor (at-large)", "party": "R", "first_elected": "2022"},
                {"name": "John de Triquet", "seat": "Vice Mayor (at-large)", "party": "NP", "first_elected": "Pre-2022"},
                {"name": "C. Jeff Bunn", "seat": "At-large", "party": "R", "first_elected": "2022"},
                {"name": "Amanda Newins", "seat": "At-large", "party": "R", "first_elected": "2022"},
                {"name": "S.Z. Debbie Ritter", "seat": "At-large", "party": "R", "first_elected": "1998"},
                {"name": "Dr. Ella P. Ward", "seat": "At-large", "party": "D", "first_elected": "2006"},
                {"name": "Daniel W. Whitaker", "seat": "At-large", "party": "R", "first_elected": "2022"},
                {"name": "Patricia King", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Les Smith", "seat": "At-large", "party": "I", "first_elected": "2024"}
            ],
            "notes": "Officially nonpartisan; affiliations from VPAP data"
        },
        {
            "name": "Colonial Heights",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "All at-large; staggered 4-year terms",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "T. Gregory Kochuba", "seat": "Mayor (at-large)", "party": "I", "first_elected": "Pre-2022"},
                {"name": "John E. Piotrowski", "seat": "Vice Mayor (at-large)", "party": "I", "first_elected": "2022"},
                {"name": "E. Betsy Gentry Luck", "seat": "At-large", "party": "NC", "first_elected": "NC"},
                {"name": "Tricia Palmer", "seat": "At-large", "party": "NC", "first_elected": "NC"},
                {"name": "Brad Slaybaugh", "seat": "At-large", "party": "NC", "first_elected": "NC"},
                {"name": "Craig Skalak", "seat": "At-large", "party": "NC", "first_elected": "NC"},
                {"name": "John T. Wood", "seat": "At-large", "party": "I", "first_elected": "2010"}
            ],
            "notes": "Nonpartisan elections; detailed party affiliations not publicly reported"
        },
        {
            "name": "Covington",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Transitioning to Mayor-Council (approved Nov 2024)",
            "total_seats": 5,
            "election_method": "By district; one per 5 voting districts; 4-year terms",
            "mayor_selection": "Chosen by council (currently)",
            "members": [
                {"name": "Raymond C. Hunter", "seat": "District 3 (Mayor)", "party": "NC", "term_expires": "2028"},
                {"name": "Susan S. Wolfe", "seat": "District 4 (Vice Mayor)", "party": "NC", "term_expires": "2028"},
                {"name": "David B. Goff", "seat": "District 1 (Interim)", "party": "NC", "term_expires": "2026"},
                {"name": "Stephen Allan Tucker", "seat": "District 2 (Interim)", "party": "NC", "term_expires": "2026"},
                {"name": "Susan S. Crowder", "seat": "District 5", "party": "NC", "term_expires": "2028"}
            ],
            "notes": "Transitioning from council-manager to mayor-council form; Districts 1 and 2 held by interim appointees"
        },
        {
            "name": "Danville",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 9,
            "election_method": "All at-large; 4-year staggered terms",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Alonzo L. Jones", "seat": "Mayor (at-large)", "party": "I", "first_elected": "2010"},
                {"name": "James B. Buckner", "seat": "Vice Mayor (at-large)", "party": "I", "first_elected": "2014"},
                {"name": "Bryant Hood", "seat": "At-large", "party": "I", "first_elected": "2020"},
                {"name": "Gary P. Miller", "seat": "At-large", "party": "I", "first_elected": "2010"},
                {"name": "L.G. Larry Campbell Jr.", "seat": "At-large", "party": "I", "first_elected": "2016"},
                {"name": "Barry P. Mayo", "seat": "At-large", "party": "I", "first_elected": "Pre-2022"},
                {"name": "Sherman M. Saunders", "seat": "At-large", "party": "I", "first_elected": "Pre-2022"},
                {"name": "J. Lee Vogler Jr.", "seat": "At-large", "party": "I", "first_elected": "Pre-2022"},
                {"name": "Daniel W. Marshall III", "seat": "At-large", "party": "I", "first_elected": "Appointed 2026"}
            ],
            "notes": "Marshall appointed Feb 2026 replacing Madison Whittle (R). Shakeva Frazier elected Nov 2026, first woman on council in 16 years"
        },
        {
            "name": "Emporia",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 8,
            "election_method": "Mixed: Mayor at-large; 7 by district; 4-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Carolyn Carey", "seat": "Mayor (at-large)", "party": "I", "term_expires": "2028"},
                {"name": "Clifton Threat", "seat": "District 1", "party": "NC", "term_expires": "2026"},
                {"name": "Carol Mercer", "seat": "District 2", "party": "NC", "term_expires": "2028"},
                {"name": "James C. Saunders", "seat": "District 3", "party": "NC", "term_expires": "2028"},
                {"name": "Mark S. Lilly", "seat": "District 4", "party": "NC", "term_expires": "2026"},
                {"name": "Doris T. White", "seat": "District 5", "party": "NC", "term_expires": "2026"},
                {"name": "L. Dale Temple", "seat": "District 6", "party": "NC", "term_expires": "2028"},
                {"name": "Alvina Matthews", "seat": "District 7", "party": "NC", "term_expires": "2026"}
            ],
            "notes": "Carey reelected unopposed 2024"
        },
        {
            "name": "Fairfax City",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "All at-large; nonpartisan; 2-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Catherine S. Read", "seat": "Mayor (at-large)", "party": "D", "first_elected": "2022"},
                {"name": "Anthony T. Amos", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Billy M. Bates", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Stacy R. Hall", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Stacey D. Hardy-Chandler", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Rachel M. McQuillen", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Thomas D. Peterson", "seat": "At-large", "party": "I", "first_elected": "2024"}
            ],
            "notes": "Read not seeking re-election; Kirsten Sides Lockhart won Nov 2026 mayoral race"
        },
        {
            "name": "Falls Church",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "All at-large; 4-year staggered terms; nonpartisan",
            "mayor_selection": "Chosen by council (2-year term)",
            "members": [
                {"name": "Letty Hardi", "seat": "Mayor (at-large)", "party": "I", "first_elected": "2015"},
                {"name": "Laura Downs", "seat": "Vice Mayor (at-large)", "party": "I", "first_elected": "2024"},
                {"name": "Arthur Agin", "seat": "At-large", "party": "I", "first_elected": "2025"},
                {"name": "Marybeth Connelly", "seat": "At-large", "party": "I", "first_elected": "2013"},
                {"name": "Erin Flynn", "seat": "At-large", "party": "I", "first_elected": "2023"},
                {"name": "David Snyder", "seat": "At-large", "party": "I", "first_elected": "1994"},
                {"name": "Justine Underhill", "seat": "At-large", "party": "I", "first_elected": "2023"}
            ],
            "notes": "Snyder first elected 1994, one of longest-serving in Virginia"
        },
        {
            "name": "Franklin City",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "Mixed: Mayor at-large (2-yr); 6 by ward (4-yr)",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Paul E. Kaplan", "seat": "Mayor (at-large)", "party": "I", "first_elected": "NC"},
                {"name": "Mark R. Kitchen", "seat": "Ward 1", "party": "I", "first_elected": "NC"},
                {"name": "Richard Grizzard", "seat": "Ward 2", "party": "I", "first_elected": "NC"},
                {"name": "Gregory McLemore", "seat": "Ward 3", "party": "I", "first_elected": "2022"},
                {"name": "Linwood Johnson", "seat": "Ward 4", "party": "I", "first_elected": "NC"},
                {"name": "Wynndolyn H. Copeland", "seat": "Ward 5 (Vice Mayor)", "party": "I", "first_elected": "NC"},
                {"name": "Jessica G. Banks", "seat": "Ward 6", "party": "I", "first_elected": "NC"}
            ],
            "notes": "All members listed as Independent"
        },
        {
            "name": "Fredericksburg",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "Mixed: Mayor + 2 at-large; 4 by ward; staggered 4-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Kerry P. Devine", "seat": "Mayor (at-large)", "party": "NP", "first_elected": "2024"},
                {"name": "Jannan W. Holmes", "seat": "At-large", "party": "NP", "first_elected": "2023"},
                {"name": "Dr. Will B. Mackintosh", "seat": "At-large", "party": "NP", "first_elected": "2023"},
                {"name": "Matt D. Rowe", "seat": "Ward 1", "party": "NP", "first_elected": "2025"},
                {"name": "Joy Y. Crump", "seat": "Ward 2", "party": "NP", "first_elected": "2025"},
                {"name": "Susanna R. Finn", "seat": "Ward 3", "party": "NP", "first_elected": "2024"},
                {"name": "Charlie L. Frye Jr.", "seat": "Ward 4 (Vice Mayor)", "party": "NP", "first_elected": "Pre-2021"}
            ],
            "notes": "Joy Crump first Black woman on council; first female majority"
        },
        {
            "name": "Galax",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "All at-large; staggered 4-year terms",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Beth White", "seat": "Mayor (at-large)", "party": "NP", "term_expires": "2027"},
                {"name": "Willie Greene", "seat": "Vice Mayor (at-large)", "party": "NP", "first_elected": "Pre-2025"},
                {"name": "Sharon Ritchie", "seat": "At-large", "party": "NP", "first_elected": "Pre-2025"},
                {"name": "Evan Henck", "seat": "At-large", "party": "NP", "first_elected": "Pre-2025"},
                {"name": "Shane Coomes", "seat": "At-large", "party": "NP", "first_elected": "2025"},
                {"name": "Martin Warr", "seat": "At-large", "party": "NP", "term_expires": "2027"},
                {"name": "Kathy Burnett", "seat": "At-large", "party": "NP", "term_expires": "2027"}
            ],
            "notes": "Beth White first female mayor of Galax; Willie Greene first African-American mayor"
        },
        {
            "name": "Hampton",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "All at-large; staggered 4-year terms; nonpartisan",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Jimmy Gray", "seat": "Mayor (at-large)", "party": "NP", "first_elected": "2024"},
                {"name": "Steven L. Brown", "seat": "Vice Mayor (at-large)", "party": "NP", "first_elected": "2018"},
                {"name": "Randy Bowman Sr.", "seat": "At-large", "party": "NP", "first_elected": "2024"},
                {"name": "Carolyn Campbell", "seat": "At-large", "party": "NP", "first_elected": "2024"},
                {"name": "Michelle Ferebee", "seat": "At-large", "party": "NP", "first_elected": "2024"},
                {"name": "Hope L. Harper", "seat": "At-large", "party": "NP", "first_elected": "2022"},
                {"name": "Martha Mugler", "seat": "At-large", "party": "NP", "first_elected": "2022"}
            ],
            "notes": "Gray won with ~70% of vote; charter prohibits partisan elections"
        },
        {
            "name": "Harrisonburg",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 5,
            "election_method": "All at-large; staggered 4-year terms",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Deanna R. Reed", "seat": "Mayor (at-large)", "party": "D", "first_elected": "2014"},
                {"name": "Dany Fleming", "seat": "Vice Mayor (at-large)", "party": "D", "first_elected": "2022"},
                {"name": "Laura Dent", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Monica Robinson", "seat": "At-large", "party": "D", "first_elected": "2022"},
                {"name": "Nasser Alsaadun", "seat": "At-large", "party": "D", "first_elected": "2024"}
            ],
            "notes": "Reed first Black woman on council and first Black mayor; all five Democrats"
        },
        {
            "name": "Hopewell",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "By ward; one per ward; 4-year staggered terms; nonpartisan",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Johnny Partin", "seat": "Ward 3 (Mayor)", "party": "I", "term_expires": "2026"},
                {"name": "Rita Joyner", "seat": "Ward 1 (Vice Mayor)", "party": "I", "term_expires": "2026"},
                {"name": "Michael B. Harris", "seat": "Ward 2", "party": "I", "term_expires": "2026"},
                {"name": "Ronnie Ellis", "seat": "Ward 4", "party": "I", "term_expires": "2028"},
                {"name": "Susan Daye", "seat": "Ward 5", "party": "I", "term_expires": "2028"},
                {"name": "Malik Wheat", "seat": "Ward 6", "party": "I", "term_expires": "2026"},
                {"name": "Lovena Rapole", "seat": "Ward 7", "party": "I", "term_expires": "2026"}
            ],
            "notes": "Major Nov 2026 shakeup; all incumbents defeated"
        },
        {
            "name": "Lexington",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "6 at-large + 1 mayor separately; staggered 4-year terms; nonpartisan",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "David G. Sigler", "seat": "Mayor (at-large)", "party": "I", "first_elected": "2026"},
                {"name": "Marylin E. Alexander", "seat": "At-large", "party": "I", "term_expires": "2028"},
                {"name": "John P. Driscoll", "seat": "At-large", "party": "I", "term_expires": "2028"},
                {"name": "Leslie C. Straughan", "seat": "At-large", "party": "I", "first_elected": "2016"},
                {"name": "Jesse S. Lyons", "seat": "At-large", "party": "I", "term_expires": "2026"},
                {"name": "Charles Smith", "seat": "At-large", "party": "I", "term_expires": "2026"},
                {"name": "Nicholas A. Betts", "seat": "At-large", "party": "I", "term_expires": "2026"}
            ],
            "notes": "Mayor Friedman died July 2026; Sigler won Nov 2026 special election with 74%"
        },
        {
            "name": "Lynchburg",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "Mixed: 4 by ward + 3 at-large; staggered 4-year terms",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Larry Taylor", "seat": "Mayor (at-large)", "party": "R", "first_elected": "2022"},
                {"name": "Curt Diemer", "seat": "Vice Mayor, Ward III", "party": "R", "first_elected": "2024"},
                {"name": "Jacqueline Timmer", "seat": "Ward I", "party": "R", "first_elected": "2024"},
                {"name": "Sterling A. Wilder", "seat": "Ward II", "party": "D", "first_elected": "2016"},
                {"name": "Chris Faraldi", "seat": "Ward IV", "party": "R", "first_elected": "2020"},
                {"name": "Stephanie Reed", "seat": "At-large", "party": "R", "first_elected": "2022"},
                {"name": "Marty Misjuns", "seat": "At-large", "party": "R", "first_elected": "2022"}
            ],
            "notes": "6-1 R majority through 2026; Democrats swept Nov 2026 (4-3 D majority effective Jan 2027)"
        },
        {
            "name": "Manassas",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "All at-large (mayor separate); staggered 4-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Ralph J. Smith", "seat": "Interim Mayor", "party": "D", "first_elected": "Appointed Oct 2026"},
                {"name": "Mark D. Wolfe", "seat": "Vice Mayor (at-large)", "party": "D", "first_elected": "2008"},
                {"name": "Tom Osina", "seat": "At-large", "party": "D", "first_elected": "2020"},
                {"name": "Ashley Hutson", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Dianne Lane", "seat": "At-large", "party": "D", "first_elected": "2026"},
                {"name": "Jill M. Spall", "seat": "At-large", "party": "D", "first_elected": "2026"},
                {"name": "Helen Anne Zurita", "seat": "At-large", "party": "D", "first_elected": "2026"}
            ],
            "notes": "Mayor Davis-Younger resigned Sept 2026; special mayoral election expected Nov 2027; all-Democrat council"
        },
        {
            "name": "Manassas Park",
            "type": "city",
            "governing_body": "City Governing Body",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "All at-large (mayor separate); staggered 4-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Alanna Mensing", "seat": "Mayor (at-large)", "party": "D", "first_elected": "2024"},
                {"name": "Darryl Moore", "seat": "Vice Mayor (at-large)", "party": "D", "first_elected": "2024"},
                {"name": "Haseeb Javed", "seat": "At-large", "party": "D", "first_elected": "2018"},
                {"name": "Yesy Amaya", "seat": "At-large", "party": "D", "first_elected": "2020"},
                {"name": "Michael Carrera", "seat": "At-large", "party": "I", "first_elected": "2022"},
                {"name": "Stacy Seiberling", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Kevin Moreau", "seat": "At-large", "party": "D", "first_elected": "Pre-2026"}
            ],
            "notes": "Mensing ran unopposed for mayor with ~84% of vote"
        },
        {
            "name": "Martinsville",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 5,
            "election_method": "All at-large; staggered 4-year terms; nonpartisan",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "L.C. Jones", "seat": "Mayor (at-large)", "party": "I", "first_elected": "2022"},
                {"name": "Kathy C. Lawson", "seat": "Vice Mayor (at-large)", "party": "I", "first_elected": "2004"},
                {"name": "Aaron Rawls", "seat": "At-large", "party": "I", "term_expires": "2026"},
                {"name": "Rayshaun Gravely", "seat": "At-large", "party": "I", "first_elected": "2024"},
                {"name": "Julian Mei", "seat": "At-large", "party": "I", "first_elected": "2024"}
            ],
            "notes": "Lawson first woman elected mayor (2008); all run as Independent"
        },
        {
            "name": "Newport News",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "Mayor at-large; 6 from 3 districts (2 each); staggered 4-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Phillip D. Jones", "seat": "Mayor (at-large)", "party": "D", "first_elected": "2022"},
                {"name": "Curtis D. Bethany III", "seat": "North (Vice Mayor)", "party": "I", "first_elected": "2022"},
                {"name": "Marcellus L. Harris III", "seat": "North", "party": "I", "first_elected": "2016"},
                {"name": "Tina L. Vick", "seat": "South", "party": "I", "first_elected": "2008"},
                {"name": "Robert S. Coleman", "seat": "South", "party": "I", "first_elected": "2024"},
                {"name": "John R. Eley III", "seat": "Central", "party": "I", "term_expires": "2026"},
                {"name": "Cleon M. Long", "seat": "Central", "party": "I", "term_expires": "2026"}
            ],
            "notes": "Jones re-elected Nov 2026; youngest directly elected mayor in city history"
        },
        {
            "name": "Norfolk",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 8,
            "election_method": "Mixed: Mayor at-large + 5 wards + 2 superwards; staggered 4-year terms",
            "mayor_selection": "Directly elected at-large (since 2006)",
            "members": [
                {"name": "Kenneth Cooper Alexander", "seat": "Mayor (at-large)", "party": "D", "first_elected": "2016"},
                {"name": "Martin A. Thomas Jr.", "seat": "Ward 1 (Vice Mayor)", "party": "NP", "term_expires": "2028"},
                {"name": "Courtney R. Doyle", "seat": "Ward 2", "party": "NP", "term_expires": "2028"},
                {"name": "Mamie B. Johnson", "seat": "Ward 3", "party": "NP", "term_expires": "2028"},
                {"name": "John E. Paige", "seat": "Ward 4", "party": "NP", "term_expires": "2026"},
                {"name": "Thomas R. Smigiel Jr.", "seat": "Ward 5", "party": "NP", "first_elected": "2010"},
                {"name": "Jeremy D. McGee", "seat": "Superward 6", "party": "NP", "term_expires": "2028"},
                {"name": "Carlos J. Clanton", "seat": "Superward 7", "party": "NP", "term_expires": "2028"}
            ],
            "notes": "Officially nonpartisan; Alexander known Democrat; unique 5-ward + 2-superward structure"
        },
        {
            "name": "Norton",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 5,
            "election_method": "All at-large; staggered 4-year terms; nonpartisan by charter",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Joseph Fawbush", "seat": "Mayor (at-large)", "party": "NP", "term_expires": "2026"},
                {"name": "Mark Caruso", "seat": "Vice Mayor (at-large)", "party": "NP", "term_expires": "2028"},
                {"name": "Robert Fultz", "seat": "At-large", "party": "NP", "term_expires": "2028"},
                {"name": "Stacy Salyers", "seat": "At-large", "party": "NP", "term_expires": "2026"},
                {"name": "Chris Jones", "seat": "At-large", "party": "NP", "term_expires": "2026"}
            ],
            "notes": "Virginia's smallest independent city; charter bars party identification on ballot"
        },
        {
            "name": "Petersburg",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "By ward; one per ward; staggered 4-year terms; nonpartisan",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Samuel Parham", "seat": "Ward 3 (Mayor)", "party": "I", "first_elected": "NC"},
                {"name": "Darrin Hill", "seat": "Ward 2 (Vice Mayor)", "party": "D", "first_elected": "NC"},
                {"name": "Marlow Jones", "seat": "Ward 1", "party": "NC", "first_elected": "NC"},
                {"name": "Charles Cuthbert Jr.", "seat": "Ward 4", "party": "I", "first_elected": "NC"},
                {"name": "W. Howard Myers", "seat": "Ward 5", "party": "NC", "first_elected": "NC"},
                {"name": "Annette Smith-Lee", "seat": "Ward 6", "party": "I", "first_elected": "NC"},
                {"name": "Arnold Westbrook Jr.", "seat": "Ward 7", "party": "I", "first_elected": "NC"}
            ],
            "notes": "Nonpartisan on ballot; VPAP records show Hill as Democrat"
        },
        {
            "name": "Poquoson",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "Mayor at-large; 6 from 3 precincts (2 each); staggered 4-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "David A. Hux", "seat": "Mayor (at-large)", "party": "NP", "term_expires": "2028"},
                {"name": "Debra Bunting", "seat": "Western (Vice Mayor)", "party": "NP", "term_expires": "2026"},
                {"name": "Carey L. Freeman", "seat": "Eastern", "party": "NP", "term_expires": "2026"},
                {"name": "Anjie Emmett", "seat": "Eastern", "party": "NP", "term_expires": "2028"},
                {"name": "Keith A. Feigh", "seat": "Central", "party": "NP", "term_expires": "2028"},
                {"name": "Charles M. Southall III", "seat": "Central", "party": "NP", "term_expires": "2026"},
                {"name": "Jeanne Darby Hubbard", "seat": "Western", "party": "NP", "term_expires": "2028"}
            ],
            "notes": "Nonpartisan elections"
        },
        {
            "name": "Portsmouth",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "All at-large; staggered terms; nonpartisan",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Shannon E. Glover", "seat": "Mayor (at-large)", "party": "NP", "first_elected": "2024"},
                {"name": "William E. Moody Jr.", "seat": "Vice Mayor (at-large)", "party": "NP", "first_elected": "Pre-2024"},
                {"name": "Vernon Tillage Jr.", "seat": "At-large", "party": "NP", "first_elected": "Pre-2024"},
                {"name": "Mark Hugel", "seat": "At-large", "party": "NP", "first_elected": "Pre-2024"},
                {"name": "Yolanda Thomas", "seat": "At-large", "party": "NP", "first_elected": "2024"},
                {"name": "Kathryn Bryant", "seat": "At-large", "party": "NP", "first_elected": "2024"},
                {"name": "William Dodson Jr.", "seat": "At-large", "party": "NP", "first_elected": "2024"}
            ],
            "notes": "Dodson won after recount over incumbent De'Andre Barnes"
        },
        {
            "name": "Radford",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 5,
            "election_method": "All at-large; staggered 4-year terms; nonpartisan",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "David Horton", "seat": "Mayor (at-large)", "party": "NP", "first_elected": "Pre-2026"},
                {"name": "Seth Gillespie", "seat": "Vice Mayor (at-large)", "party": "NP", "first_elected": "Pre-2026"},
                {"name": "Kellie Artrip", "seat": "At-large", "party": "NP", "first_elected": "Pre-2026"},
                {"name": "Jessie Foster", "seat": "At-large", "party": "NP", "first_elected": "Pre-2026"},
                {"name": "Guy Wohlford", "seat": "At-large", "party": "NP", "first_elected": "Pre-2026"}
            ],
            "notes": "Horton not seeking re-election; Gillespie running for mayor in 2026"
        },
        {
            "name": "Richmond",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Strong Mayor-Council",
            "total_seats": 9,
            "election_method": "9 by district; mayor separately elected at-large; 4-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Andrew Breton", "seat": "1st District", "party": "NP", "first_elected": "2024"},
                {"name": "Katherine Jordan", "seat": "2nd District (Vice President)", "party": "NP", "first_elected": "2024"},
                {"name": "Kenya Gibson", "seat": "3rd District", "party": "NP", "first_elected": "2020"},
                {"name": "Sarah Abubaker", "seat": "4th District", "party": "NP", "first_elected": "2024"},
                {"name": "Stephanie Lynch", "seat": "5th District", "party": "NP", "first_elected": "2020"},
                {"name": "Ellen Robertson", "seat": "6th District", "party": "NP", "first_elected": "Pre-2020"},
                {"name": "Cynthia I. Newbille", "seat": "7th District (President)", "party": "NP", "first_elected": "Pre-2020"},
                {"name": "Reva Trammell", "seat": "8th District", "party": "NP", "first_elected": "Pre-2020"},
                {"name": "Nicole Jones", "seat": "9th District", "party": "NP", "first_elected": "2024"}
            ],
            "notes": "Only VA city with strong-mayor form; Mayor Danny Avula (D) took office Jan 2025; most members known Democrats"
        },
        {
            "name": "Roanoke",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "Mayor separately elected + 6 at-large; staggered 4-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Joseph L. Cobb", "seat": "Mayor (at-large)", "party": "D", "first_elected": "2024"},
                {"name": "S. Terry McGuire", "seat": "Vice Mayor (at-large)", "party": "D", "term_expires": "2028"},
                {"name": "Nicholas S. Hagen", "seat": "At-large", "party": "R", "first_elected": "2024"},
                {"name": "Phazon T. Nash", "seat": "At-large", "party": "D", "first_elected": "2024"},
                {"name": "Evelyn W. Powers", "seat": "At-large", "party": "I", "first_elected": "Appointed 2025"},
                {"name": "Vivian Y. Sanchez-Jones", "seat": "At-large", "party": "D", "term_expires": "2026"},
                {"name": "Peter J. Volosin", "seat": "At-large", "party": "D", "term_expires": "2026"}
            ],
            "notes": "Hagen first Republican since 2000; Dems swept Nov 2026 (6D-1R effective Jan 2027)"
        },
        {
            "name": "Salem",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 5,
            "election_method": "All at-large; staggered 4-year terms",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Renee F. Turk", "seat": "Mayor (at-large)", "party": "I", "term_expires": "2028"},
                {"name": "Anne Marie Green", "seat": "Vice Mayor (at-large)", "party": "I", "first_elected": "2024"},
                {"name": "Byron R. Foley", "seat": "At-large", "party": "NC", "term_expires": "2026"},
                {"name": "H. Hunter Holliday III", "seat": "At-large", "party": "R", "first_elected": "2022"},
                {"name": "John Saunders", "seat": "At-large", "party": "R", "first_elected": "2024"}
            ],
            "notes": "Turk first female mayor; Holliday first Republican in 30 years"
        },
        {
            "name": "Staunton",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 7,
            "election_method": "All at-large; staggered 4-year terms",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Michele D. Edwards", "seat": "Mayor (at-large)", "party": "I", "first_elected": "Pre-2024"},
                {"name": "Brad D. Arrowood", "seat": "Vice Mayor (at-large)", "party": "I", "term_expires": "2026"},
                {"name": "Alice L. Woods", "seat": "At-large", "party": "I", "term_expires": "2026"},
                {"name": "Adam F. Campbell", "seat": "At-large", "party": "I", "first_elected": "2024"},
                {"name": "Jeff L. Overholtzer", "seat": "At-large", "party": "I", "first_elected": "2024"},
                {"name": "Corrie R. Park", "seat": "At-large", "party": "I", "first_elected": "2024"},
                {"name": "Blake N. Shepherd", "seat": "At-large", "party": "I", "first_elected": "2024"}
            ],
            "notes": "Staunton pioneered council-manager form in 1908; all file as Independent"
        },
        {
            "name": "Suffolk",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 8,
            "election_method": "Mayor at-large + 7 by borough; staggered 4-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Michael D. Duman", "seat": "Mayor (at-large)", "party": "I", "first_elected": "NC"},
                {"name": "Lue R. Ward Jr.", "seat": "Nansemond (Vice Mayor)", "party": "I", "term_expires": "2028"},
                {"name": "Leroy Bennett", "seat": "Cypress", "party": "I", "first_elected": "1996"},
                {"name": "Shelley S. Butler Barlow", "seat": "Chuckatuck", "party": "I", "term_expires": "2026"},
                {"name": "Timothy J. Johnson", "seat": "Holy Neck", "party": "I", "term_expires": "2026"},
                {"name": "John T. Rector", "seat": "Suffolk Borough", "party": "I", "term_expires": "2026"},
                {"name": "Ebony N. Wright", "seat": "Sleepy Hole", "party": "I", "term_expires": "2028"},
                {"name": "LeOtis Williams", "seat": "Whaleyville", "party": "I", "term_expires": "2028"}
            ],
            "notes": "Bennett serving since 1996; all run as Independent; 7 borough system"
        },
        {
            "name": "Virginia Beach",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 11,
            "election_method": "Mayor at-large + 10 by district (10-1 system); staggered 4-year terms",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Robert M. Dyer", "seat": "Mayor (at-large)", "party": "R", "first_elected": "2018"},
                {"name": "David Hutcheson", "seat": "District 1", "party": "NP", "term_expires": "2028"},
                {"name": "Barbara Henley", "seat": "District 2", "party": "NP", "term_expires": "2026"},
                {"name": "Michael Berlucchi", "seat": "District 3", "party": "NP", "term_expires": "2026"},
                {"name": "Dr. Amelia Ross-Hammond", "seat": "District 4", "party": "NP", "term_expires": "2026"},
                {"name": "Rosemary Wilson", "seat": "District 5 (Vice Mayor)", "party": "R", "term_expires": "2026"},
                {"name": "Robert W. Remick", "seat": "District 6", "party": "NP", "term_expires": "2026"},
                {"name": "Cal Jackson-Green", "seat": "District 7", "party": "NP", "term_expires": "2028"},
                {"name": "Stacy Cummings Jr.", "seat": "District 8", "party": "NP", "term_expires": "2028"},
                {"name": "Joash F. Schulman", "seat": "District 9", "party": "NP", "term_expires": "2026"},
                {"name": "Jennifer V. Rouse", "seat": "District 10", "party": "NP", "term_expires": "2026"}
            ],
            "notes": "10-1 system permanently adopted via Nov 2025 referendum"
        },
        {
            "name": "Waynesboro",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 5,
            "election_method": "4 by ward + 1 at-large; staggered 4-year terms",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Kenneth Lee", "seat": "Ward C (Mayor)", "party": "I", "first_elected": "Pre-2025"},
                {"name": "Lorie Jean Akanbi", "seat": "Ward A (Vice Mayor)", "party": "I", "first_elected": "Pre-2025"},
                {"name": "Terry Short Jr.", "seat": "Ward B", "party": "I", "first_elected": "2024"},
                {"name": "Dr. Samuel Hostetter", "seat": "Ward D", "party": "I", "first_elected": "2024"},
                {"name": "Jeremy Sloat", "seat": "At-Large", "party": "R", "first_elected": "Pre-2025"}
            ],
            "notes": "Lee first Black mayor; Akanbi first Black vice mayor; both unanimously elected Jan 2025"
        },
        {
            "name": "Williamsburg",
            "type": "city",
            "governing_body": "City Council",
            "form_of_government": "Council-Manager",
            "total_seats": 5,
            "election_method": "All at-large; staggered 4-year terms; nonpartisan",
            "mayor_selection": "Chosen by council",
            "members": [
                {"name": "Douglas G. Pons", "seat": "Mayor (at-large)", "party": "NP", "term_expires": "2026"},
                {"name": "W. Pat Dent", "seat": "Vice Mayor (at-large)", "party": "NP", "term_expires": "2028"},
                {"name": "Stacy Kern-Scheerer", "seat": "At-large", "party": "NP", "term_expires": "2026"},
                {"name": "Barbara L. Ramsey", "seat": "At-large", "party": "NP", "term_expires": "2028"},
                {"name": "Ayanna T. Williams", "seat": "At-large", "party": "NP", "term_expires": "2028"}
            ],
            "notes": "Ramsey serving third term; Dent second term; Williams first term"
        },
        {
            "name": "Winchester",
            "type": "city",
            "governing_body": "Common Council",
            "form_of_government": "Council-Manager",
            "total_seats": 9,
            "election_method": "Mayor at-large + 8 from 4 wards (2 per ward); even-year elections",
            "mayor_selection": "Directly elected at-large",
            "members": [
                {"name": "Les C. Veach", "seat": "Mayor (at-large)", "party": "R", "first_elected": "2024"},
                {"name": "Richard Bell", "seat": "Ward 1", "party": "D", "first_elected": "NC"},
                {"name": "Chip Newcome", "seat": "Ward 1", "party": "D", "first_elected": "2024"},
                {"name": "Terry L. Sloane", "seat": "Ward 2", "party": "I", "first_elected": "2024"},
                {"name": "Emily Rose Windle", "seat": "Ward 2 (Vice President)", "party": "NC", "first_elected": "NC"},
                {"name": "Kim Herbstritt", "seat": "Ward 3 (President)", "party": "D", "first_elected": "2018"},
                {"name": "Corey Sullivan", "seat": "Ward 3", "party": "R", "first_elected": "NC"},
                {"name": "Kathy S. Tagnesi", "seat": "Ward 4", "party": "R", "first_elected": "NC"},
                {"name": "John C. Fox", "seat": "Ward 4", "party": "R", "first_elected": "2024"}
            ],
            "notes": "Uses President/Vice President titles; 5R-3D-1I composition; Veach ended Democratic hold on mayor's office"
        }
    ]


def build_counties_ac():
    """Counties Accomack through Cumberland (25 counties)."""
    return [
        {"name": "Accomack", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 9,
         "election_method": "By district; 4-year terms", "chair": "Howard Jackie Phillips", "vice_chair": "C. Reneta Major",
         "members": [
             {"name": "William J. Tarr", "seat": "District 1", "party": "I"},
             {"name": "Roger DeGeorges", "seat": "District 2", "party": "I"},
             {"name": "Vanessa Kay Johnson", "seat": "District 3", "party": "I"},
             {"name": "Jeffrey A. Parks Sr.", "seat": "District 4", "party": "I"},
             {"name": "Calvin L. Washington Sr.", "seat": "District 5", "party": "I"},
             {"name": "Robert D. Crockett", "seat": "District 6", "party": "I"},
             {"name": "Howard Jackie Phillips", "seat": "District 7", "party": "I"},
             {"name": "Donald L. Hart Jr.", "seat": "District 8", "party": "I"},
             {"name": "C. Reneta Major", "seat": "District 9", "party": "I"}
         ], "notes": "All elected 2023; all filed as Independent"},
        {"name": "Albemarle", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 6,
         "election_method": "By district; 4-year terms", "chair": "Jim Andrews", "vice_chair": "Diantha McKeel",
         "members": [
             {"name": "Diantha McKeel", "seat": "Jack Jouett", "party": "D"},
             {"name": "Bea LaPisto-Kirtley", "seat": "Rivanna", "party": "D"},
             {"name": "Ned Gallaway", "seat": "Rio", "party": "D"},
             {"name": "Jim Andrews", "seat": "Samuel Miller", "party": "D"},
             {"name": "Mike Pruitt", "seat": "Scottsville", "party": "D"},
             {"name": "Ann Mallek", "seat": "White Hall", "party": "D"}
         ], "notes": "All six Democrats"},
        {"name": "Alleghany", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "election_method": "By district; staggered terms", "chair": "G. Matt Garten", "vice_chair": "James M. Griffith",
         "members": [
             {"name": "Shannon P. Cox", "seat": "Boiling Springs", "party": "R"},
             {"name": "Dr. Ronald S. Goings", "seat": "Clifton Forge East", "party": "I"},
             {"name": "Gregory A. Dodd", "seat": "Clifton Forge West", "party": "I"},
             {"name": "James M. Griffith", "seat": "Covington", "party": "I"},
             {"name": "G. Matt Garten", "seat": "Falling Spring", "party": "R"},
             {"name": "Stephen A. Bennett", "seat": "Jackson River", "party": "R"},
             {"name": "Cletus W. Nicely", "seat": "Sharon", "party": "I"}
         ], "notes": "3R-4I composition"},
        {"name": "Amelia", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "election_method": "By district; staggered terms", "chair": "David M. Felts Jr.", "vice_chair": "NC",
         "members": [
             {"name": "David M. Felts Jr.", "seat": "District 1", "party": "I"},
             {"name": "Dexter L. Jones", "seat": "District 2", "party": "R"},
             {"name": "Benjamin L. Morris", "seat": "District 3", "party": "R"},
             {"name": "H. Joseph Easter IV", "seat": "District 4", "party": "I"},
             {"name": "R. Todd Robinson", "seat": "District 5", "party": "I"}
         ], "notes": "2R-3I composition"},
        {"name": "Amherst", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "election_method": "By district", "chair": "Claudia D. Tucker", "vice_chair": "Tom Martin",
         "members": [
             {"name": "William T. Martin", "seat": "District 1", "party": "I"},
             {"name": "Claudia D. Tucker", "seat": "District 2", "party": "R"},
             {"name": "Christopher R. Adams", "seat": "District 3", "party": "I"},
             {"name": "David W. Pugh Jr.", "seat": "District 4", "party": "R"},
             {"name": "V. Frank Campbell Jr.", "seat": "District 5", "party": "I"}
         ], "notes": "2R-3I composition"},
        {"name": "Appomattox", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "election_method": "By district", "chair": "John F. Hinkle", "vice_chair": "Alfred L. Jones III",
         "members": [
             {"name": "Ken W. Wolfskill Jr.", "seat": "Appomattox River", "party": "R"},
             {"name": "Nathan Simpson", "seat": "Courthouse", "party": "I"},
             {"name": "John F. Hinkle", "seat": "Falling River", "party": "I"},
             {"name": "Alfred L. Jones III", "seat": "Piney Mountain", "party": "I"},
             {"name": "Trevor L. Hipps", "seat": "Wreck Island", "party": "I"}
         ], "notes": "1R-4I composition"},
        {"name": "Arlington", "type": "county", "governing_body": "County Board", "total_seats": 5,
         "election_method": "All at-large; staggered 4-year terms", "chair": "Takis Karantonis", "vice_chair": "Matt de Ferranti",
         "members": [
             {"name": "Takis Karantonis", "seat": "At-Large", "party": "D"},
             {"name": "Matt de Ferranti", "seat": "At-Large", "party": "D"},
             {"name": "Susan Cunningham", "seat": "At-Large", "party": "D"},
             {"name": "Maureen Coffey", "seat": "At-Large", "party": "D"},
             {"name": "Julius D. Spain Sr.", "seat": "At-Large", "party": "D"}
         ], "notes": "All five Democrats; uses County Board not Board of Supervisors"},
        {"name": "Augusta", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "election_method": "By district", "chair": "Jeffrey Slaven", "vice_chair": "Chris Kincheloe",
         "members": [
             {"name": "Steve Grepps", "seat": "Beverley Manor", "party": "R"},
             {"name": "Gerald W. Garber", "seat": "Middle River", "party": "R"},
             {"name": "Jeffrey Slaven", "seat": "North River", "party": "R"},
             {"name": "Chris Kincheloe", "seat": "Pastures", "party": "R"},
             {"name": "Michael L. Shull", "seat": "Riverheads", "party": "R"},
             {"name": "Carolyn Bragg", "seat": "South River", "party": "R"},
             {"name": "Scott Seaton", "seat": "Wayne", "party": "R"}
         ], "notes": "All seven Republicans"},
        {"name": "Bath", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "election_method": "By district", "chair": "John A. Lockridge", "vice_chair": "Roy W. Burns",
         "members": [
             {"name": "Ronald R. Shifflett", "seat": "Cedar Creek", "party": "I"},
             {"name": "John A. Lockridge", "seat": "Millboro", "party": "I"},
             {"name": "James W. Bryan III", "seat": "Valley Springs", "party": "I"},
             {"name": "Roy W. Burns", "seat": "Warm Springs", "party": "I"},
             {"name": "Lynn Ellen Black", "seat": "Williamsville", "party": "I"}
         ], "notes": "All five Independents"},
        {"name": "Bedford", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "election_method": "By district", "chair": "Tammy Parker", "vice_chair": "Tommy Scott",
         "members": [
             {"name": "Mickey M. Johnson", "seat": "District 1", "party": "R"},
             {"name": "Edgar Tuck", "seat": "District 2", "party": "I"},
             {"name": "Charla Bansley", "seat": "District 3", "party": "R"},
             {"name": "John Sharp", "seat": "District 4", "party": "R"},
             {"name": "Tommy W. Scott", "seat": "District 5", "party": "R"},
             {"name": "Bob W. Davis", "seat": "District 6", "party": "R"},
             {"name": "Tamara F. Parker", "seat": "District 7", "party": "R"}
         ], "notes": "6R-1I composition"},
        {"name": "Bland", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 4,
         "election_method": "By district", "chair": "Randy Johnson", "vice_chair": "Patrick Groseclose",
         "members": [
             {"name": "J. Patrick Groseclose", "seat": "Sharon (District 1)", "party": "I"},
             {"name": "Stephen Kelley", "seat": "Seddon (District 2)", "party": "I"},
             {"name": "Randy L. Johnson", "seat": "Mechanicsburg (District 3)", "party": "R"},
             {"name": "Keith Costello", "seat": "Rocky Gap (District 4)", "party": "R"}
         ], "notes": "Only 4 supervisors; 2R-2I"},
        {"name": "Botetourt", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "election_method": "By district", "chair": "Amy White", "vice_chair": "Dr. Mac Scothorn",
         "members": [
             {"name": "Steve Clinton", "seat": "Amsterdam", "party": "R"},
             {"name": "Walter Michael", "seat": "Blue Ridge", "party": "R"},
             {"name": "Amy White", "seat": "Buchanan", "party": "R"},
             {"name": "Brandon Nicely", "seat": "Fincastle", "party": "R"},
             {"name": "Dr. Donald M. Scothorn", "seat": "Valley", "party": "R"}
         ], "notes": "All five Republicans"},
        {"name": "Brunswick", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "election_method": "By district", "chair": "Dr. Barbara Jarrett Harris", "vice_chair": "Welton Tyler",
         "members": [
             {"name": "John R. Owens", "seat": "Meherrin", "party": "I"},
             {"name": "Welton Tyler", "seat": "Powellton", "party": "I"},
             {"name": "Glenda Jackson Gilliam", "seat": "Red Oak", "party": "I"},
             {"name": "Dr. Alfonzo R. Seward", "seat": "Sturgeon", "party": "I"},
             {"name": "Dr. Barbara Jarrett Harris", "seat": "Totaro", "party": "I"}
         ], "notes": "All file as Independent; majority African-American county"},
        {"name": "Buchanan", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "election_method": "By district", "chair": "Craig Stiltner", "vice_chair": "Tim Hess",
         "members": [
             {"name": "Jeff Cooper", "seat": "Garden", "party": "R"},
             {"name": "Tim Hess", "seat": "Hurricane", "party": "R"},
             {"name": "Trey Adkins", "seat": "Knox", "party": "R"},
             {"name": "Lee Dotson", "seat": "North Grundy", "party": "R"},
             {"name": "David Rose", "seat": "Prater", "party": "R"},
             {"name": "Craig Stiltner", "seat": "Rocklick", "party": "R"},
             {"name": "G. Roger Rife", "seat": "South Grundy", "party": "R"}
         ], "notes": "All seven Republicans"},
        {"name": "Buckingham", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "election_method": "By district", "chair": "Joe N. Chambers Jr.", "vice_chair": "L. Cameron Gilliam",
         "members": [
             {"name": "Dennis H. Davis Jr.", "seat": "District 1", "party": "I"},
             {"name": "L. Cameron Gilliam", "seat": "District 2", "party": "I"},
             {"name": "Michael E. Palmore", "seat": "District 3", "party": "I"},
             {"name": "Paul W. Garrett", "seat": "District 4", "party": "I"},
             {"name": "Harry W. Bryant Jr.", "seat": "District 5", "party": "I"},
             {"name": "Joe N. Chambers Jr.", "seat": "District 6", "party": "I"},
             {"name": "Carter S. Allen", "seat": "District 7", "party": "I"}
         ], "notes": "Predominantly Independent"},
        {"name": "Campbell", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "election_method": "By district", "chair": "Justin A. Carwile", "vice_chair": "Tom K. Lawton",
         "members": [
             {"name": "Tom K. Lawton", "seat": "Altavista", "party": "I"},
             {"name": "Charlie A. Watts II", "seat": "Brookneal", "party": "I"},
             {"name": "Matt W. Cline", "seat": "Concord", "party": "I"},
             {"name": "Jon R. Hardie", "seat": "Rustburg", "party": "I"},
             {"name": "Kenneth R. Brown", "seat": "Spring Hill", "party": "I"},
             {"name": "Paul E. Dowdy", "seat": "Sunburst", "party": "I"},
             {"name": "Justin A. Carwile", "seat": "Timberlake", "party": "I"}
         ], "notes": "All file as Independent"},
        {"name": "Caroline", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 6,
         "election_method": "By district; all elected simultaneously", "chair": "Nancy L. Long", "vice_chair": "Clayton T. Forehand",
         "members": [
             {"name": "Jeffery M. Sili", "seat": "Bowling Green", "party": "R"},
             {"name": "Clayton T. Forehand", "seat": "Madison", "party": "I"},
             {"name": "Floyd W. Thomas Jr.", "seat": "Mattaponi", "party": "D"},
             {"name": "Nancy L. Long", "seat": "Port Royal", "party": "R"},
             {"name": "Reginald L. Underwood", "seat": "Reedy Church", "party": "D"},
             {"name": "Jeffrey S. Black", "seat": "Western Caroline", "party": "I"}
         ], "notes": "2R-2D-2I; bipartisan mix"},
        {"name": "Carroll", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 6,
         "election_method": "5 districts + 1 at-large", "chair": "NC", "vice_chair": "NC",
         "members": [
             {"name": "Gregory D. Horton", "seat": "At-Large", "party": "R"},
             {"name": "Ronnie G. Collins", "seat": "Fancy Gap", "party": "R"},
             {"name": "Joseph H. Early III", "seat": "Laurel Fork", "party": "R"},
             {"name": "Tracy Dee Moore", "seat": "Pine Creek", "party": "R"},
             {"name": "Samuel Joey Dickson", "seat": "Pipers Gap", "party": "R"},
             {"name": "William D. Bryant", "seat": "Sulphur Springs", "party": "R"}
         ], "notes": "All six Republicans"},
        {"name": "Charles City", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 3,
         "election_method": "By district", "chair": "Byron M. Adkins Sr.", "vice_chair": "Ryan Patterson",
         "members": [
             {"name": "Ryan A. Patterson", "seat": "District 1", "party": "I"},
             {"name": "Michael A. Hill", "seat": "District 2", "party": "I"},
             {"name": "Byron M. Adkins Sr.", "seat": "District 3", "party": "I"}
         ], "notes": "Only 3 supervisors; all Independent"},
        {"name": "Charlotte", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "election_method": "By district (A-G)", "chair": "Walter T. Bailey", "vice_chair": "Hazel Bowman Smith",
         "members": [
             {"name": "Sherry Hudson Tharpe", "seat": "A - County Seat", "party": "I", "notes": "Interim appointee Apr 2025"},
             {"name": "John Miller Adams", "seat": "B - Wylliesburg/Red Oak", "party": "I"},
             {"name": "Noah J. Davis", "seat": "C - Drakes Branch", "party": "R"},
             {"name": "Adrienne Campbell", "seat": "D - Keysville", "party": "I"},
             {"name": "Henry Carwile", "seat": "E - Cullen/Red House", "party": "R"},
             {"name": "Walter T. Bailey", "seat": "F - Aspen/Phenix", "party": "I"},
             {"name": "Derek S. Toombs", "seat": "G - Bacon/Saxe", "party": "I"}
         ], "notes": "Former Chair Gary Walker resigned Mar 2025 after guilty plea; Tharpe is interim"},
        {"name": "Chesterfield", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "election_method": "By district; 4-year terms", "chair": "Jim A. Ingle", "vice_chair": "Mark S. Miller",
         "members": [
             {"name": "Jim A. Ingle", "seat": "Bermuda", "party": "R"},
             {"name": "Jessica L. Schneider", "seat": "Clover Hill", "party": "D"},
             {"name": "Dr. LeQuan M. Hylton", "seat": "Dale (Interim)", "party": "D"},
             {"name": "Kevin P. Carroll", "seat": "Matoaca", "party": "R"},
             {"name": "Mark S. Miller", "seat": "Midlothian", "party": "D"}
         ], "notes": "3D-2R; Jim Holland died Oct 2025; Hylton appointed interim"},
        {"name": "Clarke", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "election_method": "By district", "chair": "David S. Weiss", "vice_chair": "Terri T. Catlett",
         "members": [
             {"name": "Douglas Shaffer", "seat": "Berryville", "party": "I"},
             {"name": "David S. Weiss", "seat": "Buckmarsh", "party": "R"},
             {"name": "Terri T. Catlett", "seat": "Millwood", "party": "R"},
             {"name": "Douglas M. Lawrence", "seat": "Russell", "party": "I"},
             {"name": "Bev B. McKay", "seat": "White Post", "party": "R"}
         ], "notes": "3R-2I; Shaffer appointed then elected Nov 2024"},
        {"name": "Craig", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "election_method": "By district", "chair": "Jesse P. Spence", "vice_chair": "C. Jordan Labiosa",
         "members": [
             {"name": "C. Jordan Labiosa", "seat": "Craig City", "party": "R"},
             {"name": "Raymond Christian", "seat": "Craig Creek (Interim)", "party": "I"},
             {"name": "Jesse P. Spence", "seat": "New Castle", "party": "R"},
             {"name": "Carl D. Bailey", "seat": "Potts Mountain", "party": "I"},
             {"name": "Brian Lipes", "seat": "Simmonsville", "party": "R"}
         ], "notes": "3R-2I; Christian is interim appointee"},
        {"name": "Culpeper", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "election_method": "By district", "chair": "Tom S. Underwood", "vice_chair": "Gary M. Deal",
         "members": [
             {"name": "Paul W. Bates", "seat": "Catalpa", "party": "I"},
             {"name": "Mandy Jenkins Brown", "seat": "Cedar Mountain", "party": "R"},
             {"name": "David C. Lee", "seat": "East Fairfax", "party": "I"},
             {"name": "Keith A. Farrish", "seat": "Jefferson", "party": "R"},
             {"name": "Tom S. Underwood", "seat": "Salem", "party": "R"},
             {"name": "DeWayne Payne", "seat": "Stevensburg", "party": "R"},
             {"name": "Gary M. Deal", "seat": "West Fairfax", "party": "I"}
         ], "notes": "Brown and Farrish elected Nov 2025, ousting incumbents"},
        {"name": "Cumberland", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "election_method": "By district", "chair": "Eurika V. Tyree", "vice_chair": "John L. Newman",
         "members": [
             {"name": "Bryan Paul Hamlet", "seat": "District 1", "party": "I"},
             {"name": "John L. Newman", "seat": "District 2", "party": "R"},
             {"name": "Eurika V. Tyree", "seat": "District 3", "party": "I"},
             {"name": "Paul M. Stimpson III", "seat": "District 4", "party": "R"},
             {"name": "Robert K. Saunders Jr.", "seat": "District 5", "party": "I"}
         ], "notes": "2R-3I composition"}
    ]


def build_counties_dh():
    """Counties Dickenson through Highland (20 counties)."""
    return [
        {"name": "Dickenson", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Richard Thacker", "vice_chair": "Shelbie Willis",
         "members": [
             {"name": "Rhonda Sluss", "seat": "Clintwood (Dist 1)", "party": "NC"},
             {"name": "Peggy Kiser", "seat": "Ervinton (Dist 2)", "party": "R"},
             {"name": "Richard Thacker", "seat": "Sandlick (Dist 3)", "party": "D"},
             {"name": "Shelbie Willis", "seat": "Kenady (Dist 4)", "party": "I"},
             {"name": "Chris Hall", "seat": "Willis (Dist 5)", "party": "I"}
         ], "notes": "Mixed composition"},
        {"name": "Dinwiddie", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Brenda K. Ebron-Bonner", "vice_chair": "Casey M. Dooley",
         "members": [
             {"name": "Casey M. Dooley", "seat": "District 1", "party": "I"},
             {"name": "Mark E. Moore", "seat": "District 2", "party": "I"},
             {"name": "William D. Chavis", "seat": "District 3", "party": "I"},
             {"name": "Daniel D. Lee", "seat": "District 4", "party": "I"},
             {"name": "Brenda K. Ebron-Bonner", "seat": "District 5", "party": "D"}
         ], "notes": "4I-1D; Ebron-Bonner is confirmed Democrat"},
        {"name": "Essex", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Rob Akers", "vice_chair": "Ronnie G. Gill",
         "members": [
             {"name": "Rob Akers", "seat": "Greater Tappahannock", "party": "I"},
             {"name": "Ronnie G. Gill", "seat": "South", "party": "I"},
             {"name": "J. Calvin Haile Jr.", "seat": "At-Large", "party": "I"},
             {"name": "Joseph A. Henry", "seat": "North", "party": "I"},
             {"name": "John C. Magruder", "seat": "Central", "party": "I"}
         ], "notes": "4 districts + 1 at-large; all Independent"},
        {"name": "Fairfax", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 10,
         "chair": "Jeffrey C. McKay", "vice_chair": "Kathy L. Smith",
         "members": [
             {"name": "Jeffrey C. McKay", "seat": "Chairman (At-Large)", "party": "D"},
             {"name": "Rachna Sizemore Heizer", "seat": "Braddock", "party": "D"},
             {"name": "James N. Bierman Jr.", "seat": "Dranesville", "party": "D"},
             {"name": "Rodney L. Lusk", "seat": "Franconia", "party": "D"},
             {"name": "Walter L. Alcorn", "seat": "Hunter Mill", "party": "D"},
             {"name": "Andres F. Jimenez", "seat": "Mason", "party": "D"},
             {"name": "Daniel G. Storck", "seat": "Mount Vernon", "party": "D"},
             {"name": "Dalia A. Palchik", "seat": "Providence", "party": "D"},
             {"name": "Kathy L. Smith", "seat": "Sully", "party": "D"},
             {"name": "Pat Herrity", "seat": "Springfield", "party": "R"}
         ], "notes": "9D-1R supermajority; Herrity sole Republican; Sizemore Heizer won Dec 2025 special"},
        {"name": "Fauquier", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Kevin T. Carter", "vice_chair": "Richard R. Gerhardt",
         "members": [
             {"name": "Kevin T. Carter", "seat": "Center", "party": "R"},
             {"name": "Richard R. Gerhardt", "seat": "Cedar Run", "party": "R"},
             {"name": "Edwin W. Broaddus", "seat": "Scott", "party": "I"},
             {"name": "Daron L. Culbertson", "seat": "Lee", "party": "R"},
             {"name": "A. Regan Washer", "seat": "Marshall", "party": "R"}
         ], "notes": "4R-1I"},
        {"name": "Floyd", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Joe D. Turman", "vice_chair": "Jerry W. Boothe",
         "members": [
             {"name": "Joe D. Turman", "seat": "Burks Fork", "party": "R"},
             {"name": "Jerry W. Boothe", "seat": "Courthouse", "party": "D"},
             {"name": "Linda DeVito Kuchenbuch", "seat": "Little River", "party": "I"},
             {"name": "Walter Phillips", "seat": "Indian Valley", "party": "NC"},
             {"name": "Levi Cox", "seat": "Locust Grove", "party": "R"}
         ], "notes": "Mixed; Boothe is VACo First Vice President"},
        {"name": "Fluvanna", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Chris Fairchild", "vice_chair": "Tony O'Brien",
         "members": [
             {"name": "Chris Fairchild", "seat": "Cunningham", "party": "NC"},
             {"name": "Tony O'Brien", "seat": "Rivanna", "party": "I"},
             {"name": "Mike Goad", "seat": "Fork Union", "party": "I"},
             {"name": "Timothy M. Hodge", "seat": "Palmyra", "party": "I"},
             {"name": "John M. Sheridan", "seat": "Columbia", "party": "I"}
         ], "notes": "Mostly Independent"},
        {"name": "Franklin County", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Ronnie Thompson", "vice_chair": "Lorie Smith",
         "members": [
             {"name": "Ronnie Thompson", "seat": "Boone", "party": "I"},
             {"name": "Lorie Smith", "seat": "Gills Creek", "party": "NC"},
             {"name": "Mike Carter", "seat": "Rocky Mount", "party": "I"},
             {"name": "Dan Quinn", "seat": "Union Hall", "party": "NC"},
             {"name": "Nick Mitchell", "seat": "Snow Creek", "party": "I"},
             {"name": "Marshall Jamison", "seat": "Blackwater", "party": "NC"},
             {"name": "Tim Tatum", "seat": "Blue Ridge", "party": "NC"}
         ], "notes": "Several candidates run as Independent"},
        {"name": "Frederick", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "John F. Jewell", "vice_chair": "NC",
         "members": [
             {"name": "John F. Jewell", "seat": "Chairman (At-Large)", "party": "R"},
             {"name": "Jason Aikens", "seat": "Gainesboro", "party": "R"},
             {"name": "Albert L. Orndorff", "seat": "Back Creek", "party": "R"},
             {"name": "Robert W. Wells", "seat": "Opequon", "party": "I"},
             {"name": "Gary R. Oates", "seat": "Stonewall", "party": "I"},
             {"name": "Robert T. Liero", "seat": "Shawnee", "party": "R"},
             {"name": "Michael Guevremont", "seat": "Red Bud", "party": "R"}
         ], "notes": "6 districts + at-large chair; 5R-2I"},
        {"name": "Giles", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Jeff Morris", "vice_chair": "Paul Baker",
         "members": [
             {"name": "Jeff Morris", "seat": "Central", "party": "I"},
             {"name": "Paul Chappy Baker", "seat": "At-Large", "party": "I"},
             {"name": "John C. Lawson Jr.", "seat": "Western", "party": "I"},
             {"name": "Perry Martin", "seat": "Eastern", "party": "I"},
             {"name": "Richard McCoy", "seat": "At-Large", "party": "I"}
         ], "notes": "3 districts + 2 at-large; all Independent"},
        {"name": "Gloucester", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Kevin M. Smith", "vice_chair": "Ashley C. Chriscoe",
         "members": [
             {"name": "Kevin M. Smith", "seat": "At-Large", "party": "I"},
             {"name": "Ashley C. Chriscoe", "seat": "At-Large", "party": "R"},
             {"name": "Phillip N. Bazzani", "seat": "York", "party": "R"},
             {"name": "Kenneth Gibson", "seat": "Petsworth", "party": "I"},
             {"name": "Chris Hutson", "seat": "Gloucester Point", "party": "R"},
             {"name": "Tony Nicosia", "seat": "Ware", "party": "I"},
             {"name": "Robert JJ Orth", "seat": "Abingdon", "party": "I"}
         ], "notes": "5 districts + 2 at-large; 3R-4I"},
        {"name": "Goochland", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Tom Winfree", "vice_chair": "Jonathan Christy",
         "members": [
             {"name": "Jonathan Christy", "seat": "District 1", "party": "R"},
             {"name": "Neil Spoonhower", "seat": "District 2", "party": "R"},
             {"name": "Tom Winfree", "seat": "District 3", "party": "R"},
             {"name": "Charlie Vaughters", "seat": "District 4", "party": "R"},
             {"name": "Jonathan Lyle", "seat": "District 5", "party": "I"}
         ], "notes": "4R-1I"},
        {"name": "Grayson", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Michael S. Hash", "vice_chair": "Mary E. Dickenson Tomlinson",
         "members": [
             {"name": "Michael S. Hash", "seat": "Providence", "party": "R"},
             {"name": "Mary E. Dickenson Tomlinson", "seat": "Old Town", "party": "NC"},
             {"name": "Michael B. Watson", "seat": "Elk Creek", "party": "NC"},
             {"name": "Paul G. Richardson", "seat": "At-Large", "party": "NC"},
             {"name": "C.S. Sandy Cunningham III", "seat": "Wilson", "party": "NC"}
         ], "notes": "4 districts + 1 at-large; Hash is confirmed Republican"},
        {"name": "Greene", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Steve Catalano", "vice_chair": "Tim Goolsby",
         "members": [
             {"name": "Steve Catalano", "seat": "Stanardsville", "party": "I"},
             {"name": "Tim Goolsby", "seat": "Monroe", "party": "NC"},
             {"name": "Matt Hartung", "seat": "Midway", "party": "NC"},
             {"name": "Davis Lamb", "seat": "Ruckersville", "party": "NC"},
             {"name": "Marie Durrer", "seat": "At-Large (Interim)", "party": "NC"}
         ], "notes": "4 districts + 1 at-large; at-large seat interim pending special election"},
        {"name": "Greensville", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 4,
         "chair": "Tony M. Conwell", "vice_chair": "Belinda D. Astrop",
         "members": [
             {"name": "Belinda D. Astrop", "seat": "District 1", "party": "NC"},
             {"name": "James R. Brown", "seat": "District 2", "party": "NC"},
             {"name": "William B. Cain", "seat": "District 3", "party": "NC"},
             {"name": "Tony M. Conwell", "seat": "District 4", "party": "NC"}
         ], "notes": "Only 4 supervisors; party affiliations not publicly available"},
        {"name": "Halifax", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 8,
         "chair": "Larry D. Roller", "vice_chair": "R.L. Robbie Smart",
         "members": [
             {"name": "Maurice A. Riddle Jr.", "seat": "ED-1", "party": "NC"},
             {"name": "Larry D. Roller", "seat": "ED-2", "party": "NC"},
             {"name": "D. Jeffrey Oakes", "seat": "ED-3", "party": "NC"},
             {"name": "Dennis Witt", "seat": "ED-4", "party": "NC"},
             {"name": "R.L. Robbie Smart", "seat": "ED-5", "party": "NC"},
             {"name": "Monte Thompson", "seat": "ED-6", "party": "NC"},
             {"name": "Keith McDowell", "seat": "ED-7", "party": "NC"},
             {"name": "W. Bryant Claiborne", "seat": "ED-8", "party": "NC"}
         ], "notes": "8 districts; one of Virginia's larger boards; generally run without party labels"},
        {"name": "Hanover", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "F. Michael Herzberg IV", "vice_chair": "Sean M. Davis",
         "members": [
             {"name": "F. Michael Herzberg IV", "seat": "Cold Harbor", "party": "R"},
             {"name": "Sean M. Davis", "seat": "Henry", "party": "R"},
             {"name": "Susan P. Dibble", "seat": "South Anna", "party": "R"},
             {"name": "Danielle Grieshaber Floyd", "seat": "Chickahominy", "party": "R"},
             {"name": "Ryan M. Hudson", "seat": "Mechanicsville", "party": "R"},
             {"name": "Faye O. Prichard", "seat": "Ashland", "party": "R"},
             {"name": "Jeff S. Stoneman", "seat": "Beaverdam", "party": "R"}
         ], "notes": "All seven Republicans"},
        {"name": "Henrico", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Daniel J. Schmitt", "vice_chair": "Roscoe D. Cooper III",
         "members": [
             {"name": "Daniel J. Schmitt", "seat": "Brookland", "party": "R"},
             {"name": "Roscoe D. Cooper III", "seat": "Fairfield", "party": "D"},
             {"name": "Jody K. Rogish", "seat": "Tuckahoe", "party": "D"},
             {"name": "Misty D. Roundtree", "seat": "Three Chopt", "party": "D"},
             {"name": "Tyrone E. Nelson", "seat": "Varina", "party": "D"}
         ], "notes": "Flipped to 4D-1R after 2023; Schmitt sole Republican"},
        {"name": "Henry", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 6,
         "chair": "Jim Adams", "vice_chair": "Joe Bryant",
         "members": [
             {"name": "Jimmie L. Adams", "seat": "Blackberry", "party": "NC"},
             {"name": "Joe Bryant", "seat": "Collinsville", "party": "NC"},
             {"name": "Debra Parsons Buchanan", "seat": "Horsepasture", "party": "NC"},
             {"name": "Pam Cobler", "seat": "Reed Creek", "party": "NC"},
             {"name": "Garrett Dillard", "seat": "Iriswood", "party": "NC"},
             {"name": "Travis Pruitt", "seat": "Ridgeway", "party": "I"}
         ], "notes": "Adams serving since 2002; Pruitt listed as Independent"},
        {"name": "Highland", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 3,
         "chair": "Harry B. Sponaugle", "vice_chair": "Paul S. Trible",
         "members": [
             {"name": "Harry B. Sponaugle", "seat": "At-Large", "party": "I"},
             {"name": "Paul S. Trible", "seat": "At-Large", "party": "I"},
             {"name": "Henry A. Budzinski Jr.", "seat": "At-Large", "party": "I"}
         ], "notes": "Virginia's least-populous county; only 3 supervisors, all at-large, all Independent"}
    ]


def build_counties_in():
    """Counties Isle of Wight through Nottoway (20 counties)."""
    return [
        {"name": "Isle of Wight", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Rudolph Jefferson", "vice_chair": "Renee K. Rountree",
         "members": [
             {"name": "Renee K. Rountree", "seat": "District 1 (Smithfield)", "party": "I"},
             {"name": "David O. Garner", "seat": "District 2 (Newport)", "party": "I"},
             {"name": "Rudolph Jefferson", "seat": "District 3 (Hardy)", "party": "I"},
             {"name": "Joel C. Acree", "seat": "District 4 (Windsor)", "party": "I"},
             {"name": "Robert Eley III", "seat": "District 5 (Carrsville)", "party": "I"}
         ], "notes": "McCarty died Jan 2025; Garner won Nov 2025 special; Eley defeated incumbent Rosie"},
        {"name": "James City", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "James O. Icenhour Jr.", "vice_chair": "John J. McGlennon",
         "members": [
             {"name": "Ruth M. Larson", "seat": "Berkeley", "party": "D"},
             {"name": "James O. Icenhour Jr.", "seat": "Jamestown", "party": "D"},
             {"name": "Tracy L. Wainwright", "seat": "Powhatan", "party": "R"},
             {"name": "John J. McGlennon", "seat": "Roberts", "party": "D"},
             {"name": "Barbara E. Null", "seat": "Stonehouse", "party": "R"}
         ], "notes": "3D-2R; McGlennon serving since 1998"},
        {"name": "King and Queen", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Mark R. Berry", "vice_chair": "Carolyn R. Billups",
         "members": [
             {"name": "Sherrin C. Alsop", "seat": "Newtown", "party": "I"},
             {"name": "James Lawrence Simpkins", "seat": "St. Stephens Church", "party": "I"},
             {"name": "Mark R. Berry", "seat": "Stevensville", "party": "I"},
             {"name": "Marie H. Norman", "seat": "Shanghai", "party": "I"},
             {"name": "Carolyn R. Billups", "seat": "Buena Vista", "party": "I"}
         ], "notes": "All Independent; all elected 2023"},
        {"name": "King George", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "David D. Sullins", "vice_chair": "William S. Davis",
         "members": [
             {"name": "David D. Sullins", "seat": "At-Large", "party": "I"},
             {"name": "William S. Davis", "seat": "Dahlgren", "party": "I"},
             {"name": "Cathy Binder", "seat": "Shiloh", "party": "I"},
             {"name": "Bryan Metts", "seat": "James Monroe", "party": "I"},
             {"name": "Kenneth A. Stroud", "seat": "James Madison", "party": "I"}
         ], "notes": "4 districts + 1 at-large; all file Independent but Sullins/Davis/Stroud R-backed"},
        {"name": "King William", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Brenton J. Bohannon", "vice_chair": "Lindsay M. Robinson",
         "members": [
             {"name": "Brenton J. Bohannon", "seat": "1st (West Point)", "party": "I"},
             {"name": "Benjamin J. Edwards III", "seat": "2nd (Courthouse)", "party": "I"},
             {"name": "Justin Catlett", "seat": "3rd (Aylett)", "party": "I"},
             {"name": "Lindsay M. Robinson", "seat": "4th (Manquin)", "party": "I"},
             {"name": "T. Keith Fogg", "seat": "5th (Mangohick)", "party": "I"}
         ], "notes": "All Independent"},
        {"name": "Lancaster", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Craig H. Giese", "vice_chair": "Jason D. Bellows",
         "members": [
             {"name": "Craig H. Giese", "seat": "District 1", "party": "I"},
             {"name": "Ernest W. Palin Jr.", "seat": "District 2", "party": "I"},
             {"name": "Jason D. Bellows", "seat": "District 3", "party": "R"},
             {"name": "William R. Lee", "seat": "District 4", "party": "I"},
             {"name": "William C. Smith", "seat": "District 5", "party": "I"}
         ], "notes": "1R-4I; Bellows is confirmed Republican"},
        {"name": "Lee", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "D.D. Leonard", "vice_chair": "Brian Shoemaker",
         "members": [
             {"name": "Mike Kidwell", "seat": "District 1", "party": "R"},
             {"name": "Roger Waddell", "seat": "District 2", "party": "R"},
             {"name": "Brian Shoemaker", "seat": "District 3", "party": "R"},
             {"name": "Josh Flanary", "seat": "District 4", "party": "I"},
             {"name": "D.D. Leonard", "seat": "District 5", "party": "R"}
         ], "notes": "4R-1I; heavily Republican"},
        {"name": "Loudoun", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 9,
         "chair": "Phyllis J. Randall", "vice_chair": "Michael R. Turner",
         "members": [
             {"name": "Phyllis J. Randall", "seat": "At-Large (Chair)", "party": "D"},
             {"name": "Juli E. Briskman", "seat": "Algonkian", "party": "D"},
             {"name": "Michael R. Turner", "seat": "Ashburn", "party": "D"},
             {"name": "Sylvia R. Glass", "seat": "Broad Run", "party": "D"},
             {"name": "Caleb A. Kershner", "seat": "Catoctin", "party": "R"},
             {"name": "Matthew F. Letourneau", "seat": "Dulles", "party": "R"},
             {"name": "Kristen C. Umstattd", "seat": "Leesburg", "party": "D"},
             {"name": "Laura A. TeKrony", "seat": "Little River", "party": "D"},
             {"name": "Koran T. Saines", "seat": "Sterling", "party": "D"}
         ], "notes": "7D-2R; 8 districts + at-large chair"},
        {"name": "Louisa", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Duane A. Adams", "vice_chair": "Tommy J. Barlow",
         "members": [
             {"name": "Duane A. Adams", "seat": "Mineral", "party": "R"},
             {"name": "Tommy J. Barlow", "seat": "Mountain Road", "party": "I"},
             {"name": "Fitzgerald A. Barnes", "seat": "Patrick Henry", "party": "I"},
             {"name": "Rachel Jones", "seat": "Green Springs", "party": "R"},
             {"name": "Christopher McCotter", "seat": "Cuckoo", "party": "R"},
             {"name": "Manning Woodward", "seat": "Louisa", "party": "I"},
             {"name": "R.T. Toni Williams Jr.", "seat": "Jackson", "party": "R"}
         ], "notes": "4R-3I; Barnes serving since 1997"},
        {"name": "Lunenburg", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Alvester L. Edmonds", "vice_chair": "Dr. Frank W. Bacon",
         "members": [
             {"name": "T. Wayne Hoover", "seat": "District 1 (Plymouth)", "party": "R"},
             {"name": "J. Mike Hankins", "seat": "District 2 (Brown's Store)", "party": "I"},
             {"name": "Dr. Frank W. Bacon", "seat": "District 3 (Beaver Creek)", "party": "R"},
             {"name": "Greg Currin", "seat": "District 4 (Rehoboth)", "party": "I"},
             {"name": "Edward W. Pennington", "seat": "District 5 (Love's Mill)", "party": "I"},
             {"name": "Alvester L. Edmonds", "seat": "District 6 (Hound's Creek)", "party": "I"},
             {"name": "Robert G. Zava", "seat": "District 7 (Meherrin River)", "party": "I"}
         ], "notes": "2R-5I"},
        {"name": "Madison", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Carty Yowell", "vice_chair": "James Jewett",
         "members": [
             {"name": "Carlton M. Yowell", "seat": "At-Large", "party": "I"},
             {"name": "James Jewett", "seat": "At-Large", "party": "I"},
             {"name": "Jud J. Buchanan", "seat": "At-Large", "party": "I"},
             {"name": "Mike Snider", "seat": "At-Large", "party": "I"},
             {"name": "Nancy Sharman", "seat": "At-Large", "party": "I"}
         ], "notes": "All at-large; all Independent"},
        {"name": "Mathews", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Tom Bowen", "vice_chair": "Patrick Beattie",
         "members": [
             {"name": "Tom Bowen", "seat": "At-Large", "party": "I"},
             {"name": "Patrick Beattie", "seat": "At-Large", "party": "I"},
             {"name": "Tim Doss", "seat": "At-Large", "party": "R"},
             {"name": "Janice Hudgins Phillips", "seat": "At-Large", "party": "I"},
             {"name": "David Walsh", "seat": "At-Large", "party": "I"}
         ], "notes": "All at-large; 1R-4I"},
        {"name": "Mecklenburg", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 9,
         "chair": "James D. Jennings", "vice_chair": "Andy R. Hargrove",
         "members": [
             {"name": "Andy R. Hargrove", "seat": "District 1", "party": "I"},
             {"name": "Brenda Blackwell", "seat": "District 2", "party": "I"},
             {"name": "Tom Tanner", "seat": "District 3", "party": "I"},
             {"name": "Claudia H. Lundy", "seat": "District 4", "party": "I"},
             {"name": "Dennis Spence", "seat": "District 5", "party": "I"},
             {"name": "Sterling Wilkinson", "seat": "District 6", "party": "I"},
             {"name": "James D. Jennings", "seat": "District 7", "party": "I"},
             {"name": "David A. Brankley", "seat": "District 8", "party": "I"},
             {"name": "Kirk Gravitt", "seat": "District 9", "party": "I"}
         ], "notes": "9 districts; one of VA's largest boards; all Independent"},
        {"name": "Middlesex", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Don R. Harris", "vice_chair": "Reginald A. Williams Sr.",
         "members": [
             {"name": "Don R. Harris", "seat": "Saluda", "party": "I"},
             {"name": "Wayne H. Jessie Sr.", "seat": "Jamaica", "party": "I"},
             {"name": "Reginald A. Williams Sr.", "seat": "Harmony Village", "party": "I"},
             {"name": "William A. Harris", "seat": "Hartfield", "party": "I"},
             {"name": "Randy Crittenden", "seat": "Pinetop", "party": "I"}
         ], "notes": "All Independent"},
        {"name": "Montgomery", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "April DeMotts", "vice_chair": "Steve Fijalkowski",
         "members": [
             {"name": "Gunin Kiran", "seat": "District A", "party": "D"},
             {"name": "Derek Kitts", "seat": "District B", "party": "D"},
             {"name": "Steve Fijalkowski", "seat": "District C", "party": "R"},
             {"name": "Todd King", "seat": "District D", "party": "R"},
             {"name": "Anthony Grafsky", "seat": "District E", "party": "D"},
             {"name": "Mary Biggs", "seat": "District F", "party": "D"},
             {"name": "April DeMotts", "seat": "District G", "party": "D"}
         ], "notes": "5D-2R; flipped to Democratic majority after 2023"},
        {"name": "Nelson", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "J. David Parr", "vice_chair": "Ernie Q. Reed",
         "members": [
             {"name": "J. David Parr", "seat": "West", "party": "I"},
             {"name": "Ernie Q. Reed", "seat": "Central", "party": "D"},
             {"name": "Jesse N. Rutherford", "seat": "East", "party": "I"},
             {"name": "Thomas D. Harvey", "seat": "North", "party": "I"},
             {"name": "Dr. Jessica L. Ligon", "seat": "South", "party": "R"}
         ], "notes": "1R-1D-3I; politically diverse"},
        {"name": "New Kent", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Ronald P. Stiers", "vice_chair": "John P. Moyer",
         "members": [
             {"name": "Thomas W. Evelyn", "seat": "District 1", "party": "I"},
             {"name": "John P. Moyer", "seat": "District 2", "party": "I"},
             {"name": "Amy M. Pearson", "seat": "District 3", "party": "I"},
             {"name": "Ronald P. Stiers", "seat": "District 4", "party": "I"},
             {"name": "Jordan T. Stewart", "seat": "District 5", "party": "I"}
         ], "notes": "All Independent"},
        {"name": "Northampton", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "L. Dixon Leatherbury", "vice_chair": "Oliver H. Bennett",
         "members": [
             {"name": "D. Jon Dempster", "seat": "District 1", "party": "I"},
             {"name": "Ernest Smith Jr.", "seat": "District 2", "party": "I"},
             {"name": "Oliver H. Bennett", "seat": "District 3", "party": "I"},
             {"name": "L. Dixon Leatherbury", "seat": "District 4", "party": "I"},
             {"name": "Betsy Mapp", "seat": "District 5", "party": "I"}
         ], "notes": "Eastern Shore; all Independent; Mapp serving since ~2007"},
        {"name": "Northumberland", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "James W. Brann", "vice_chair": "Charles H. Williams IV",
         "members": [
             {"name": "James W. Brann", "seat": "District 1", "party": "R"},
             {"name": "Keith Harris", "seat": "District 2", "party": "I"},
             {"name": "James M. Long", "seat": "District 3", "party": "D"},
             {"name": "A.C. Fisher Jr.", "seat": "District 4", "party": "R"},
             {"name": "Charles H. Williams IV", "seat": "District 5", "party": "I"}
         ], "notes": "2R-1D-2I; Harris won 2025 challenging incumbent"},
        {"name": "Nottoway", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "William J. Collins III", "vice_chair": "Daphne V. Norton",
         "members": [
             {"name": "Richard H. Ingram Jr.", "seat": "District 1", "party": "I", "notes": "Appointed 2025"},
             {"name": "John A. Roark", "seat": "District 2", "party": "I"},
             {"name": "Daphne V. Norton", "seat": "District 3", "party": "I"},
             {"name": "George Bo Toth III", "seat": "District 4", "party": "I"},
             {"name": "William J. Collins III", "seat": "District 5", "party": "I"}
         ], "notes": "All Independent; Ingram appointed to fill vacancy"}
    ]


def build_counties_or():
    """Counties Orange through Russell (15 counties)."""
    return [
        {"name": "Orange", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "J. Bryan Nicol", "vice_chair": "Ed M. Van Hoven",
         "members": [
             {"name": "J. Jason Capelle", "seat": "District 1", "party": "I"},
             {"name": "Ed M. Van Hoven", "seat": "District 2", "party": "R"},
             {"name": "Keith F. Marshall", "seat": "District 3", "party": "I"},
             {"name": "Crystal D. Coleman", "seat": "District 4", "party": "I"},
             {"name": "J. Bryan Nicol", "seat": "District 5", "party": "I"}
         ], "notes": "1R-4I; Capelle elected Nov 2025"},
        {"name": "Page", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 6,
         "chair": "Clifton B. Thomas", "vice_chair": "NC",
         "members": [
             {"name": "Clifton B. Thomas", "seat": "Chairman (At-Large)", "party": "R"},
             {"name": "J. Jeremy Baldwin", "seat": "District 1", "party": "R"},
             {"name": "Allen L. Louderback", "seat": "District 2", "party": "R"},
             {"name": "Ryan C. Cubbage", "seat": "District 3", "party": "I"},
             {"name": "Susan K. Kile", "seat": "District 4", "party": "R"},
             {"name": "Jeffery P. Vaughan", "seat": "District 5", "party": "I"}
         ], "notes": "5 districts + at-large chair; 4R-2I; Thomas and Baldwin elected Nov 2025"},
        {"name": "Patrick", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Jonathan Wood", "vice_chair": "Andrew Overby",
         "members": [
             {"name": "Steve Marshall", "seat": "Blue Ridge", "party": "I"},
             {"name": "Andrew Overby", "seat": "Dan River", "party": "I"},
             {"name": "C. Clayton Kendrick Jr.", "seat": "Mayo River", "party": "I"},
             {"name": "Jonathan Wood", "seat": "Peters Creek", "party": "I"},
             {"name": "Richard D. Cox", "seat": "Smith River", "party": "I"}
         ], "notes": "All Independent; Cox elected Nov 2025"},
        {"name": "Pittsylvania", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Robert M. Tucker Jr.", "vice_chair": "Eddie L. Hite Jr.",
         "members": [
             {"name": "Robert M. Tucker Jr.", "seat": "Banister", "party": "I"},
             {"name": "Darrell W. Dalton", "seat": "Callands-Gretna", "party": "I"},
             {"name": "Kenneth L. Bowman", "seat": "Chatham-Blairs", "party": "R"},
             {"name": "Eddie L. Hite Jr.", "seat": "Dan River", "party": "I"},
             {"name": "Timothy W. Dudley", "seat": "Staunton River", "party": "R"},
             {"name": "William Vic Ingram", "seat": "Tunstall", "party": "I"},
             {"name": "Murray W. Whittle", "seat": "Westover", "party": "I"}
         ], "notes": "2R-5I"},
        {"name": "Powhatan", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "William Donati Jr.", "vice_chair": "Mark Kinney",
         "members": [
             {"name": "William Donati Jr.", "seat": "District 1", "party": "I"},
             {"name": "Steve W. McClung", "seat": "District 2", "party": "R"},
             {"name": "Robert W. Powers", "seat": "District 3", "party": "R"},
             {"name": "Mark Kinney", "seat": "District 4", "party": "R"},
             {"name": "Denise L. Morrissette", "seat": "District 5", "party": "R"}
         ], "notes": "Conservative-leaning; 4R-1I or 3R-2I depending on source"},
        {"name": "Prince Edward", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 8,
         "chair": "E. Harrison Jones", "vice_chair": "Cannon Watson",
         "members": [
             {"name": "E. Harrison Jones", "seat": "District 1 (Farmville)", "party": "R"},
             {"name": "Victor Thomas Jenkins", "seat": "District 2 (Lockett)", "party": "I"},
             {"name": "Jerry R. Townsend", "seat": "District 3 (Leigh)", "party": "D"},
             {"name": "Odessa H. Pride", "seat": "District 4 (Hampden)", "party": "I"},
             {"name": "Llew W. Gilliam Jr.", "seat": "District 5 (Buffalo)", "party": "I"},
             {"name": "J. David Emert", "seat": "District 6", "party": "I"},
             {"name": "Cannon Watson", "seat": "District 7", "party": "I"},
             {"name": "Pattie Cooper-Jones", "seat": "District 8 (Farmville)", "party": "D"}
         ], "notes": "8 districts; 1R-2D-5I; unusually large board for county size"},
        {"name": "Prince George", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Floyd M. Brown Jr.", "vice_chair": "Marlene J. Waymack",
         "members": [
             {"name": "Floyd M. Brown Jr.", "seat": "District 1", "party": "D"},
             {"name": "R.E. Bobby Cox Jr.", "seat": "District 1", "party": "I"},
             {"name": "Marlene J. Waymack", "seat": "District 2", "party": "I"},
             {"name": "T.J. Webb", "seat": "District 2", "party": "I"},
             {"name": "Philip T. Pugh", "seat": "District 2", "party": "I"}
         ], "notes": "Unique structure: only 2 election districts with 5 total seats; 1D-4I"},
        {"name": "Prince William", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 8,
         "chair": "Deshundra Jefferson", "vice_chair": "Victor S. Angry",
         "members": [
             {"name": "Deshundra Jefferson", "seat": "Chair (At-Large)", "party": "D"},
             {"name": "Tom Gordy", "seat": "Brentsville", "party": "R"},
             {"name": "Yesli Vega", "seat": "Coles", "party": "R"},
             {"name": "George T. Stewart", "seat": "Gainesville", "party": "R"},
             {"name": "Victor S. Angry", "seat": "Neabsco", "party": "D"},
             {"name": "Kenny A. Boddye", "seat": "Occoquan", "party": "D"},
             {"name": "Andrea O. Bailey", "seat": "Potomac", "party": "D"},
             {"name": "Jeannie M. LaCroix", "seat": "Woodbridge", "party": "D"}
         ], "notes": "5D-3R; 7 districts + at-large chair"},
        {"name": "Pulaski", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Laura Walters", "vice_chair": "Dirk Compton",
         "members": [
             {"name": "Chris Stafford", "seat": "Cloyd", "party": "R"},
             {"name": "Dirk Compton", "seat": "Draper", "party": "R"},
             {"name": "Laura Walters", "seat": "Ingles", "party": "R"},
             {"name": "Michael D. Mooney", "seat": "Massie", "party": "R"},
             {"name": "Jeff Reeves", "seat": "Robinson", "party": "R"}
         ], "notes": "All five Republicans"},
        {"name": "Rappahannock", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Debbie Donehey", "vice_chair": "Keir Whitson",
         "members": [
             {"name": "Keir A. Whitson", "seat": "Hampton", "party": "I"},
             {"name": "Donna D. Comer", "seat": "Jackson", "party": "I"},
             {"name": "Gary T. Settle", "seat": "Piedmont", "party": "I"},
             {"name": "John N. Genho", "seat": "Stonewall-Hawthorne", "party": "I"},
             {"name": "Debbie Donehey", "seat": "Wakefield", "party": "I"}
         ], "notes": "All Independent; effectively nonpartisan"},
        {"name": "Richmond County", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "F. Lee Sanders", "vice_chair": "Richard E. Thomas Sr.",
         "members": [
             {"name": "Richard E. Thomas Sr.", "seat": "District 1", "party": "I"},
             {"name": "John David Parr", "seat": "District 2", "party": "I"},
             {"name": "John R. Fidler Jr.", "seat": "District 3", "party": "I"},
             {"name": "Robert B. Pemberton", "seat": "District 4", "party": "I"},
             {"name": "F. Lee Sanders", "seat": "District 5", "party": "R"}
         ], "notes": "1R-4I; Sanders serving since ~2007"},
        {"name": "Roanoke County", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "David F. Radford", "vice_chair": "Phil C. North",
         "members": [
             {"name": "Martha B. Hooker", "seat": "Catawba", "party": "R"},
             {"name": "Paul M. Mahoney", "seat": "Cave Spring", "party": "R"},
             {"name": "Phil C. North", "seat": "Hollins", "party": "R"},
             {"name": "Tammy E. Shepherd", "seat": "Vinton", "party": "R"},
             {"name": "David F. Radford", "seat": "Windsor Hills", "party": "R"}
         ], "notes": "All five Republicans; rotate chairmanship annually"},
        {"name": "Rockbridge", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Leslie E. Ayers", "vice_chair": "NC",
         "members": [
             {"name": "Leslie E. Ayers", "seat": "Buffalo", "party": "I"},
             {"name": "Daniel E. Lyons", "seat": "Kerrs Creek", "party": "I"},
             {"name": "David B. McDaniel", "seat": "Natural Bridge", "party": "I"},
             {"name": "Robert W. Day", "seat": "South River", "party": "R"},
             {"name": "A.J. Jay Lewis II", "seat": "Walkers Creek", "party": "I"}
         ], "notes": "1R-4I; Day sole Republican"},
        {"name": "Rockingham", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Dewey L. Ritchie", "vice_chair": "Joel Hensley",
         "members": [
             {"name": "Dewey L. Ritchie", "seat": "District 1", "party": "I"},
             {"name": "Sallie Wolfe-Garrison", "seat": "District 2", "party": "R"},
             {"name": "Matthew J. Dale", "seat": "District 3", "party": "R"},
             {"name": "Leila Longcor", "seat": "District 4", "party": "R"},
             {"name": "Joel Leigh Hensley", "seat": "District 5", "party": "R"}
         ], "notes": "4R-1I; Dale elected Nov 2025"},
        {"name": "Russell", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "NC", "vice_chair": "David Eaton",
         "members": [
             {"name": "Andrew Hensley", "seat": "District 1", "party": "R"},
             {"name": "Lou Ann Wallace", "seat": "District 2", "party": "R"},
             {"name": "Tara Dye", "seat": "District 3", "party": "R"},
             {"name": "David Eaton", "seat": "District 4", "party": "R"},
             {"name": "Steve Breeding", "seat": "District 5", "party": "R"},
             {"name": "Rebecca Dye", "seat": "District 6", "party": "R"},
             {"name": "Nathan Kiser", "seat": "At-Large", "party": "R"}
         ], "notes": "6 districts + 1 at-large; all seven Republicans"}
    ]


def build_counties_sy():
    """Counties Scott through York (15 counties)."""
    return [
        {"name": "Scott", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Michael K. Brickey", "vice_chair": "Christopher S. Maness",
         "members": [
             {"name": "Darrel W. Jeter", "seat": "District 1", "party": "I"},
             {"name": "L. Michele Glover", "seat": "District 2", "party": "I"},
             {"name": "Eddie N. Skeen", "seat": "District 3", "party": "I"},
             {"name": "Michael K. Brickey", "seat": "District 4", "party": "R"},
             {"name": "Danny M. Casteel", "seat": "District 5", "party": "I"},
             {"name": "Christopher S. Maness", "seat": "District 6", "party": "I"},
             {"name": "Stefanie C. Addington", "seat": "At-Large", "party": "I"}
         ], "notes": "6 districts + 1 at-large; mostly Independent"},
        {"name": "Shenandoah", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 6,
         "chair": "Timothy F. Taylor", "vice_chair": "Dennis M. Morris",
         "members": [
             {"name": "Mark H. Dotson", "seat": "District 1", "party": "R"},
             {"name": "Steven A. Baker", "seat": "District 2", "party": "R"},
             {"name": "David E. Ferguson", "seat": "District 3", "party": "R"},
             {"name": "Kyle Gutshall", "seat": "District 4", "party": "R"},
             {"name": "Dennis M. Morris", "seat": "District 5", "party": "R"},
             {"name": "Timothy F. Taylor", "seat": "District 6", "party": "I"}
         ], "notes": "5R-1I; Taylor sole Independent"},
        {"name": "Smyth", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Charles E. Atkins", "vice_chair": "Michael L. Sturgill",
         "members": [
             {"name": "Charles E. Atkins", "seat": "Atkins", "party": "R"},
             {"name": "Michael L. Sturgill", "seat": "Chilhowie", "party": "R"},
             {"name": "Rick A. Billings", "seat": "North Fork", "party": "R"},
             {"name": "Kristopher S. Ratliff", "seat": "Park", "party": "R"},
             {"name": "S. Courtney Widener", "seat": "Royal Oak", "party": "R"},
             {"name": "W. Jason Parris", "seat": "Rye Valley", "party": "R"},
             {"name": "Roscoe D. Call", "seat": "Saltville", "party": "I"}
         ], "notes": "6R-1I; Call sole Independent"},
        {"name": "Southampton", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 6,
         "chair": "Dr. Alan W. Edwards", "vice_chair": "William Hart Gillette",
         "members": [
             {"name": "Dr. Alan W. Edwards", "seat": "Central", "party": "I"},
             {"name": "William Hart Gillette", "seat": "Northwest", "party": "I"},
             {"name": "Christopher D. Cornwell Sr.", "seat": "Northeast", "party": "I"},
             {"name": "Carl J. Faison", "seat": "Southwest", "party": "I"},
             {"name": "Lynda T. Updike", "seat": "Southwest", "party": "I"},
             {"name": "Robert T. White", "seat": "Southeast", "party": "I"}
         ], "notes": "All Independent"},
        {"name": "Spotsylvania", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Lori Hayes", "vice_chair": "Andrew Mullins",
         "members": [
             {"name": "Chris Yakabouski", "seat": "Battlefield", "party": "R"},
             {"name": "Kevin W. Marshall", "seat": "Berkeley", "party": "I"},
             {"name": "Gerald Childress", "seat": "Chancellor", "party": "R"},
             {"name": "Andrew Mullins", "seat": "Courtland", "party": "R"},
             {"name": "Lori Hayes", "seat": "Lee Hill", "party": "R"},
             {"name": "Jake Lane", "seat": "Livingston", "party": "R"},
             {"name": "Deborah H. Frazier", "seat": "Salem", "party": "I"}
         ], "notes": "5R-2I; Marshall lost Nov 2025 to Republican Goosman"},
        {"name": "Stafford", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Deuntay Diggs", "vice_chair": "Tinesha Allen",
         "members": [
             {"name": "Monica Gary", "seat": "Aquia", "party": "I"},
             {"name": "Meg Bohmke", "seat": "Falmouth", "party": "R"},
             {"name": "Dr. Pamela Yeung", "seat": "Garrisonville", "party": "D"},
             {"name": "Deuntay Diggs", "seat": "George Washington", "party": "I"},
             {"name": "Tinesha Allen", "seat": "Griffis-Widewater", "party": "D"},
             {"name": "Darrell English", "seat": "Hartwood", "party": "R"},
             {"name": "Crystal Vanuch", "seat": "Rock Hill", "party": "R"}
         ], "notes": "3R-2D-2I through 2025; Dems won majority Nov 2025 (4D-2R-1I effective Jan 2026)"},
        {"name": "Surry", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Dr. Robert Elliott Jr.", "vice_chair": "Breyon D. Pierce",
         "members": [
             {"name": "Dr. Robert Elliott Jr.", "seat": "Claremont", "party": "I"},
             {"name": "Breyon D. Pierce", "seat": "Carsley", "party": "I"},
             {"name": "Walter Hardy", "seat": "Bacon's Castle", "party": "I"},
             {"name": "Cameran Drew", "seat": "Dendron", "party": "I"},
             {"name": "John Seward", "seat": "Surry", "party": "I"}
         ], "notes": "All Independent"},
        {"name": "Sussex", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Steve E. White", "vice_chair": "Phyllis T. Tolliver",
         "members": [
             {"name": "Steve E. White", "seat": "Yale", "party": "I"},
             {"name": "Phyllis T. Tolliver", "seat": "Courthouse", "party": "I"},
             {"name": "Thomas W. Baicy III", "seat": "Stony Creek", "party": "I"},
             {"name": "C. Eric Fly Sr.", "seat": "Blackwater", "party": "I"},
             {"name": "Alfred G. Futrell", "seat": "Waverly", "party": "I"},
             {"name": "Wayne O. Jones", "seat": "Wakefield", "party": "I"},
             {"name": "Rufus E. Tyler Sr.", "seat": "Henry", "party": "I"}
         ], "notes": "All Independent"},
        {"name": "Tazewell", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Aaron M. Gillespie", "vice_chair": "Kyle Cruey",
         "members": [
             {"name": "Aaron M. Gillespie", "seat": "Southern", "party": "R"},
             {"name": "Kyle Cruey", "seat": "Northern", "party": "R"},
             {"name": "K. Andy Hrovatic", "seat": "Western", "party": "R"},
             {"name": "Charles E. Presley Jr.", "seat": "Eastern", "party": "R"},
             {"name": "Shanna Plaster", "seat": "Northwestern", "party": "R"}
         ], "notes": "All five Republicans"},
        {"name": "Warren", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Cheryl L. Cullers", "vice_chair": "John W. Stanmeyer",
         "members": [
             {"name": "Cheryl L. Cullers", "seat": "South River", "party": "R"},
             {"name": "John W. Stanmeyer", "seat": "Shenandoah", "party": "R"},
             {"name": "Dr. Richard A. Jamieson", "seat": "North River", "party": "R"},
             {"name": "Tony F. Carter", "seat": "Happy Creek", "party": "R"},
             {"name": "Hugh B. Henry", "seat": "Fork", "party": "R"}
         ], "notes": "All five Republicans"},
        {"name": "Washington", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Saul A. Hernandez", "vice_chair": "Mike Rush",
         "members": [
             {"name": "Phillip B. McCall", "seat": "Harrison", "party": "R"},
             {"name": "Randy L. Pennington", "seat": "Jefferson", "party": "R"},
             {"name": "Charlie Hargis Jr.", "seat": "Madison", "party": "R"},
             {"name": "Wayne Stevens Jr.", "seat": "Monroe", "party": "R"},
             {"name": "Mike Rush", "seat": "Taylor", "party": "R"},
             {"name": "Saul A. Hernandez", "seat": "Tyler", "party": "R"},
             {"name": "Dwayne Ball", "seat": "Wilson", "party": "R"}
         ], "notes": "All seven Republicans"},
        {"name": "Westmoreland", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Darryl E. Fisher", "vice_chair": "Timothy J. Trivett",
         "members": [
             {"name": "Darryl E. Fisher", "seat": "District 1", "party": "D"},
             {"name": "Jeffrey A. McCormack", "seat": "District 2", "party": "R"},
             {"name": "Matthew D. Ingram", "seat": "District 3", "party": "R"},
             {"name": "W.W. Woody Hynson", "seat": "District 4", "party": "R"},
             {"name": "Timothy J. Trivett", "seat": "District 5", "party": "I"}
         ], "notes": "3R-1D-1I"},
        {"name": "Wise", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 8,
         "chair": "J.H. Rivers Jr.", "vice_chair": "John Thomas Schoolcraft",
         "members": [
             {"name": "Randy D. Carter", "seat": "District 1", "party": "R"},
             {"name": "Fred A. Luntsford Jr.", "seat": "District 1", "party": "D"},
             {"name": "Robert R. Adkins", "seat": "District 2", "party": "R"},
             {"name": "Steve E. Bates", "seat": "District 2", "party": "I"},
             {"name": "J.H. Rivers Jr.", "seat": "District 3", "party": "R"},
             {"name": "John Thomas Schoolcraft", "seat": "District 3", "party": "R"},
             {"name": "Clarence S. Peters Jr.", "seat": "District 4", "party": "R"},
             {"name": "James Tim Boardwine", "seat": "District 4", "party": "R"}
         ], "notes": "Unique: 8 members (2 per district, staggered); 6R-1D-1I"},
        {"name": "Wythe", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 7,
         "chair": "Brian W. Vaught", "vice_chair": "James D. Smith",
         "members": [
             {"name": "Brian W. Vaught", "seat": "District 1 (Blacklick)", "party": "R"},
             {"name": "Rolland R. Cook", "seat": "District 2 (West Wytheville)", "party": "R"},
             {"name": "Ryan M. Lawson", "seat": "District 3 (East Wytheville)", "party": "R"},
             {"name": "James D. Smith", "seat": "District 4 (Fort Chiswell)", "party": "R"},
             {"name": "Jesse R. Burnett", "seat": "District 5 (Lead Mines)", "party": "R"},
             {"name": "J.W. Dicky Morgan", "seat": "District 6 (Speedwell)", "party": "I"},
             {"name": "Stacy A. Terry", "seat": "District 7 (At-Large)", "party": "R"}
         ], "notes": "6 districts + 1 at-large; 6R-1I; Sarah Crockett (D) won Dist 3 Nov 2025"},
        {"name": "York", "type": "county", "governing_body": "Board of Supervisors", "total_seats": 5,
         "chair": "Sheila S. Noll", "vice_chair": "Douglas R. Holroyd",
         "members": [
             {"name": "Douglas R. Holroyd", "seat": "District 1", "party": "R"},
             {"name": "Sheila S. Noll", "seat": "District 2", "party": "R"},
             {"name": "Wayne Drewry", "seat": "District 3", "party": "I"},
             {"name": "G. Stephen Roane Jr.", "seat": "District 4", "party": "R"},
             {"name": "Thomas G. Shepperd Jr.", "seat": "District 5", "party": "R"}
         ], "notes": "4R-1I; Noll serving since 1995"}
    ]


def main():
    cities = build_cities()
    counties = (build_counties_ac() + build_counties_dh() +
                build_counties_in() + build_counties_or() + build_counties_sy())

    all_localities = cities + counties

    # Compute stats
    total_seats = sum(loc.get("total_seats", 0) for loc in all_localities)
    total_members = sum(len(loc.get("members", [])) for loc in all_localities)
    city_count = sum(1 for loc in all_localities if loc["type"] == "city")
    county_count = sum(1 for loc in all_localities if loc["type"] == "county")

    # Party counts across all members
    party_counts = {}
    for loc in all_localities:
        for m in loc.get("members", []):
            p = m.get("party", "NC")
            party_counts[p] = party_counts.get(p, 0) + 1

    data = {
        "schema": "wecanvote-local-governing-bodies-v1",
        "generated": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "state": "Virginia",
        "description": "Current city council and county board of supervisors members for all 133 Virginia localities",
        "notes": {
            "party_codes": {
                "D": "Democrat",
                "R": "Republican",
                "I": "Independent",
                "NP": "Nonpartisan (officially nonpartisan election)",
                "NC": "Not Confirmed"
            },
            "data_currency": "Reflects seated members as of November 2026; Nov 2026 election winners take office Jan 2027",
            "methodology": "Compiled from official county/city websites, VPAP.org, VA Dept of Elections, Ballotpedia, local news"
        },
        "summary": {
            "total_localities": len(all_localities),
            "cities": city_count,
            "counties": county_count,
            "total_seats": total_seats,
            "total_members_listed": total_members,
            "party_breakdown": dict(sorted(party_counts.items(), key=lambda x: -x[1]))
        },
        "localities": all_localities
    }

    outfile = str(ROOT / "virginia-local-governing-bodies.json")
    with open(outfile, "w") as f:
        json.dump(data, f, indent=2)

    print(f"Written to {outfile}")
    print(f"Localities: {len(all_localities)} ({city_count} cities, {county_count} counties)")
    print(f"Total seats: {total_seats}")
    print(f"Total members listed: {total_members}")
    print(f"Party breakdown: {dict(sorted(party_counts.items(), key=lambda x: -x[1]))}")


if __name__ == "__main__":
    main()
