#!/usr/bin/env python3
"""
Build virginia-school-boards.json from research data.
WeCanVote Project - Layer 6: School Boards
Covers all 133 Virginia localities (95 counties + 38 independent cities).
"""

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def build_cities_af():
    """Cities A-F: Alexandria, Bristol, Buena Vista, Charlottesville, Chesapeake,
    Colonial Heights, Covington, Danville, Emporia, Fairfax City, Falls Church,
    Franklin, Fredericksburg."""
    return [
        {
            "name": "Alexandria",
            "type": "city",
            "school_division": "Alexandria City Public Schools",
            "shared_with": None,
            "total_seats": 9,
            "selection_method": "elected",
            "election_type": "by_district",
            "term_years": 3,
            "chair": "Dr. Michelle Rief",
            "vice_chair": "Christopher Harris",
            "members": [
                {"name": "Dr. Michelle Rief", "seat": "District A", "role": "Chair"},
                {"name": "Tim Beaty", "seat": "District A"},
                {"name": "Ryan Reyna", "seat": "District A", "first_elected": 2024},
                {"name": "Kelly Carmichael Booz", "seat": "District B"},
                {"name": "Alexander Crider Scioscia", "seat": "District B", "first_elected": 2024},
                {"name": "Ashley Simpson Baird", "seat": "District B"},
                {"name": "Abdulahi Abdalla", "seat": "District C", "first_elected": 2024},
                {"name": "Christopher Harris", "seat": "District C", "role": "Vice Chair"},
                {"name": "Donna Kenley", "seat": "District C", "first_elected": 2024}
            ],
            "notes": "3 districts with 3 members each. All 9 seats elected simultaneously every 3 years. Nonpartisan."
        },
        {
            "name": "Bristol",
            "type": "city",
            "school_division": "Bristol Virginia Public Schools",
            "shared_with": None,
            "total_seats": 5,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Vanessa Guffey",
            "vice_chair": None,
            "members": [
                {"name": "Vanessa Guffey", "seat": "At-Large", "role": "Chair", "term_expires": 2026},
                {"name": "Randy Alvis", "seat": "At-Large", "term_expires": 2026},
                {"name": "Steve Fletcher", "seat": "At-Large", "term_expires": 2026},
                {"name": "Bill Hartley", "seat": "At-Large", "first_elected": 2024, "term_expires": 2028},
                {"name": "Josh Slagle", "seat": "At-Large", "first_elected": 2024, "term_expires": 2028}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan."
        },
        {
            "name": "Buena Vista",
            "type": "city",
            "school_division": "Buena Vista City Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Teresa Ellison",
            "vice_chair": "Lisa Kerr",
            "members": [
                {"name": "Teresa Ellison", "seat": "At-Large", "role": "Chair"},
                {"name": "Lisa Kerr", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Paula Charlton", "seat": "At-Large"},
                {"name": "Mac Felts", "seat": "At-Large"},
                {"name": "Roy Mohler", "seat": "At-Large"},
                {"name": "Charles Jolley", "seat": "At-Large"},
                {"name": "Ray Gilbert", "seat": "At-Large"}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan. Ellison serving since 2008."
        },
        {
            "name": "Charlottesville",
            "type": "city",
            "school_division": "Charlottesville City Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Emily Dooley",
            "vice_chair": "Amanda Burns",
            "members": [
                {"name": "Emily Dooley", "seat": "At-Large", "role": "Chair", "first_elected": 2021},
                {"name": "Amanda Burns", "seat": "At-Large", "role": "Vice Chair", "first_elected": 2023},
                {"name": "Lisa Larson-Torres", "seat": "At-Large", "first_elected": 2021},
                {"name": "Zyahna Bryant", "seat": "At-Large", "first_elected": 2025},
                {"name": "Shymora Cooper", "seat": "At-Large", "first_elected": 2023},
                {"name": "Chris Meyer", "seat": "At-Large", "first_elected": 2023},
                {"name": "Nicole Richardson", "seat": "At-Large", "first_elected": 2023}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan."
        },
        {
            "name": "Chesapeake",
            "type": "city",
            "school_division": "Chesapeake Public Schools",
            "shared_with": None,
            "total_seats": 9,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Kim Scott",
            "vice_chair": "Michael Lamonea",
            "members": [
                {"name": "Kim Scott", "seat": "At-Large", "role": "Chair", "term_expires": 2027},
                {"name": "Michael Lamonea", "seat": "At-Large", "role": "Vice Chair", "term_expires": 2027},
                {"name": "John McCormick", "seat": "At-Large", "term_expires": 2027},
                {"name": "Amanda Walker", "seat": "At-Large", "term_expires": 2027},
                {"name": "Elijah Colon", "seat": "At-Large", "term_expires": 2029},
                {"name": "Malia Huddle", "seat": "At-Large", "term_expires": 2029},
                {"name": "Norman Pool", "seat": "At-Large", "term_expires": 2029},
                {"name": "Angie Swygert", "seat": "At-Large", "term_expires": 2029},
                {"name": "Amanda Quillin", "seat": "At-Large", "notes": "Appointed 2026 to fill vacancy"}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan."
        },
        {
            "name": "Colonial Heights",
            "type": "city",
            "school_division": "Colonial Heights Public Schools",
            "shared_with": None,
            "total_seats": 5,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Steven Neece",
            "vice_chair": "Angela K. Woody",
            "members": [
                {"name": "Steven Neece", "seat": "At-Large", "role": "Chair"},
                {"name": "Angela K. Woody", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Keith Kapinskis", "seat": "At-Large", "notes": "Replaced Dr. Joseph Cox Jr."},
                {"name": "Lisa Kochuba", "seat": "At-Large"},
                {"name": "Debbie Walwer", "seat": "At-Large"}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan."
        },
        {
            "name": "Covington",
            "type": "city",
            "school_division": "Alleghany Highlands Public Schools",
            "shared_with": "Alleghany County",
            "total_seats": 7,
            "covington_seats": 3,
            "selection_method": "elected",
            "election_type": "by_district",
            "term_years": 4,
            "chair": "Jon Lanford",
            "vice_chair": "Jay Woodson",
            "members": [
                {"name": "Jon Lanford", "seat": "Alleghany County", "role": "Chair", "term_expires": 2028},
                {"name": "Jay Woodson", "seat": "Covington", "role": "Vice Chair", "term_expires": 2028},
                {"name": "Bob Umstead", "seat": "Alleghany County", "term_expires": 2028},
                {"name": "John Littleton", "seat": "Alleghany County", "term_expires": 2028},
                {"name": "Danielle Morgan", "seat": "Alleghany County", "term_expires": 2026},
                {"name": "Jonathan Arritt", "seat": "Covington", "term_expires": 2026},
                {"name": "Nicole Clemons", "seat": "Covington"}
            ],
            "notes": "Merged Alleghany County and Covington City school systems July 1, 2023. 4 county seats + 3 city seats. Elections being phased in."
        },
        {
            "name": "Danville",
            "type": "city",
            "school_division": "Danville Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Ty'Quan Graves",
            "vice_chair": "Kacey L. Cunningham",
            "members": [
                {"name": "Ty'Quan Graves", "seat": "At-Large", "role": "Chair", "term_expires": 2026},
                {"name": "Keisha Averett", "seat": "At-Large", "term_expires": 2026},
                {"name": "Keith Silverman", "seat": "At-Large", "term_expires": 2026},
                {"name": "Tyrell L. Payne", "seat": "At-Large", "first_elected": 2024, "term_expires": 2028},
                {"name": "Takessa C.S. Walker", "seat": "At-Large", "first_elected": 2024, "term_expires": 2028},
                {"name": "Kacey L. Cunningham", "seat": "At-Large", "role": "Vice Chair", "first_elected": 2024, "term_expires": 2028},
                {"name": "Corey Allen Williams", "seat": "At-Large", "first_elected": 2024, "term_expires": 2028}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan."
        },
        {
            "name": "Emporia",
            "type": "city",
            "school_division": "Greensville County Public Schools",
            "shared_with": "Greensville County",
            "total_seats": 4,
            "selection_method": "appointed",
            "appointed_by": "City Council",
            "term_years": 4,
            "chair": "Cristobal Nieto",
            "vice_chair": None,
            "members": [
                {"name": "Cristobal Nieto", "seat": "At-Large", "role": "Chair", "term_expires": 2028},
                {"name": "Marva Dunn", "seat": "At-Large", "term_expires": 2026},
                {"name": "Jacqueline Belk", "seat": "At-Large", "term_expires": 2025},
                {"name": "Denise Webb", "seat": "At-Large", "term_expires": 2026}
            ],
            "notes": "Emporia maintains a separate City School Board (appointed) in addition to representation on Greensville County School Board. Greensville County PS serves both jurisdictions under a 1980 contract."
        },
        {
            "name": "Fairfax City",
            "type": "city",
            "school_division": "City of Fairfax Schools",
            "shared_with": "Fairfax County (FCPS contract)",
            "total_seats": 5,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 2,
            "chair": "Carolyn Pitches",
            "vice_chair": "Amit Hickman",
            "members": [
                {"name": "Carolyn Pitches", "seat": "At-Large", "role": "Chair"},
                {"name": "Kristina Cecere", "seat": "At-Large"},
                {"name": "Amit Hickman", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Sarah Kelsey", "seat": "At-Large"},
                {"name": "Lauren Bartelme", "seat": "At-Large"}
            ],
            "notes": "2-year terms (shortest in VA). Students attend FCPS schools under School Services Agreement dating to 1962. City pays ~$71.4M tuition to FCPS."
        },
        {
            "name": "Falls Church",
            "type": "city",
            "school_division": "Falls Church City Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Kathleen Tysse",
            "vice_chair": "Anne Sherwood",
            "members": [
                {"name": "Kathleen Tysse", "seat": "At-Large", "role": "Chair"},
                {"name": "Anne Sherwood", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "MaryKate Hughes", "seat": "At-Large", "first_elected": 2025},
                {"name": "Lori Silverman", "seat": "At-Large"},
                {"name": "Dr. Jerrod Anderson", "seat": "At-Large", "term_expires": 2027},
                {"name": "Bethany Henderson", "seat": "At-Large", "term_expires": 2027},
                {"name": "Amie Murphy", "seat": "At-Large", "term_expires": 2027}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan. One of VA's smallest divisions."
        },
        {
            "name": "Franklin",
            "type": "city",
            "school_division": "Franklin City Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "appointed",
            "appointed_by": "City Council",
            "term_years": 3,
            "chair": "Wydia Bailey",
            "vice_chair": "John Thomas Allsbrook",
            "members": [
                {"name": "Wydia Bailey", "seat": "Ward 2", "role": "Chair", "term_expires": 2028},
                {"name": "John Thomas Allsbrook", "seat": "Ward 6", "role": "Vice Chair", "term_expires": 2027},
                {"name": "Lamont Hill", "seat": "Ward 1", "term_expires": 2029},
                {"name": "Dorothy Boone", "seat": "Ward 3", "term_expires": 2029},
                {"name": "Cristina Boone", "seat": "Ward 4", "term_expires": 2027},
                {"name": "Ellis Cofield III", "seat": "At-Large", "term_expires": 2027},
                {"name": "Vacant", "seat": "Ward 5"}
            ],
            "notes": "One of few remaining appointed school boards in VA. 6 wards + 1 at-large. 3-year rotating terms. Movement toward elected board under discussion."
        },
        {
            "name": "Fredericksburg",
            "type": "city",
            "school_division": "Fredericksburg City Public Schools",
            "shared_with": None,
            "total_seats": 6,
            "selection_method": "elected",
            "election_type": "mixed",
            "term_years": 4,
            "chair": "Kathleen Pomeroy",
            "vice_chair": "Molly McFadden",
            "members": [
                {"name": "Kathleen Pomeroy", "seat": "Ward 2", "role": "Chair", "first_elected": 2025},
                {"name": "Molly McFadden", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Andrew Wolfenbarger", "seat": "Ward 1", "first_elected": 2025},
                {"name": "Anne Langdon", "seat": "Ward 3", "first_elected": 2025},
                {"name": "Malvina Rollins Kay", "seat": "Ward 4", "first_elected": 2025},
                {"name": "Jarvis Bailey", "seat": "At-Large"}
            ],
            "notes": "4 ward seats + 2 at-large seats. Nonpartisan."
        }
    ]


def build_cities_gn():
    """Cities G-N: Galax, Hampton, Harrisonburg, Hopewell, Lexington,
    Lynchburg, Manassas, Manassas Park, Martinsville, Newport News, Norfolk, Norton."""
    return [
        {
            "name": "Galax",
            "type": "city",
            "school_division": "Galax City Public Schools",
            "shared_with": None,
            "total_seats": 5,
            "selection_method": "appointed",
            "appointed_by": "City Council",
            "term_years": 3,
            "chair": "Leah Henck",
            "vice_chair": "Kevin Rosenfeld",
            "members": [
                {"name": "Leah Henck", "seat": "At-Large", "role": "Chair"},
                {"name": "Kevin Rosenfeld", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Larry Spangler", "seat": "At-Large"},
                {"name": "Brett Sexton", "seat": "At-Large"},
                {"name": "Jessica Whitaker", "seat": "At-Large"}
            ],
            "notes": "Appointed by City Council. 3-year terms (July 1 - June 30)."
        },
        {
            "name": "Hampton",
            "type": "city",
            "school_division": "Hampton City Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Dr. Reginald C. Woodhouse",
            "vice_chair": "Stephanie Jackson Afonja",
            "members": [
                {"name": "Dr. Reginald C. Woodhouse", "seat": "At-Large", "role": "Chair", "first_elected": 2024},
                {"name": "Stephanie Jackson Afonja", "seat": "At-Large", "role": "Vice Chair", "first_elected": 2024},
                {"name": "Ann B. Cherry", "seat": "At-Large", "first_elected": 2024},
                {"name": "Dr. Tina Banks-Gray", "seat": "At-Large", "first_elected": 2024},
                {"name": "Jason S. Samuels", "seat": "At-Large", "first_elected": 2022},
                {"name": "Joseph C. Kilgore", "seat": "At-Large", "first_elected": 2022},
                {"name": "Dr. Richard M. Mason", "seat": "At-Large", "first_elected": 2022}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan."
        },
        {
            "name": "Harrisonburg",
            "type": "city",
            "school_division": "Harrisonburg City Public Schools",
            "shared_with": None,
            "total_seats": 6,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Tim Howley",
            "vice_chair": "Matt Snyder",
            "members": [
                {"name": "Tim Howley", "seat": "At-Large", "role": "Chair", "first_elected": 2024},
                {"name": "Matt Snyder", "seat": "At-Large", "role": "Vice Chair", "first_elected": 2024},
                {"name": "Kaylene Seigle", "seat": "At-Large", "first_elected": 2024},
                {"name": "Andrew Kohen", "seat": "At-Large", "first_elected": 2014, "term_expires": 2026},
                {"name": "Kristen Loflin", "seat": "At-Large", "first_elected": 2018, "term_expires": 2026},
                {"name": "Emma Phillips", "seat": "At-Large", "first_elected": 2022, "term_expires": 2026}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan."
        },
        {
            "name": "Hopewell",
            "type": "city",
            "school_division": "Hopewell City Public Schools",
            "shared_with": None,
            "total_seats": 5,
            "selection_method": "appointed",
            "appointed_by": "City Council",
            "term_years": 3,
            "chair": "John Griffin Jr.",
            "vice_chair": "Christopher G. Reber",
            "members": [
                {"name": "John Griffin Jr.", "seat": "At-Large", "role": "Chair", "term_expires": 2028},
                {"name": "Christopher G. Reber", "seat": "At-Large", "role": "Vice Chair", "term_expires": 2028},
                {"name": "Heather A. Bennett", "seat": "At-Large", "term_expires": 2028},
                {"name": "William Butler", "seat": "At-Large", "term_expires": 2029},
                {"name": "Brenda Pelham", "seat": "At-Large", "term_expires": 2029}
            ],
            "notes": "Appointed by City Council majority vote. 3-year terms."
        },
        {
            "name": "Lexington",
            "type": "city",
            "school_division": "Lexington City Schools",
            "shared_with": "Rockbridge County (shared high school only)",
            "total_seats": 5,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Tammy Dunn",
            "vice_chair": "Katie Shester",
            "members": [
                {"name": "Tammy Dunn", "seat": "At-Large", "role": "Chair", "first_elected": 2024},
                {"name": "Kasey Potter", "seat": "At-Large", "first_elected": 2024},
                {"name": "Katie Masey", "seat": "At-Large", "first_elected": 2024},
                {"name": "Katie Shester", "seat": "At-Large", "role": "Vice Chair", "notes": "Last appointed member; seat up for election 2026"},
                {"name": "LaTonya Douglas", "seat": "At-Large", "notes": "Last appointed member; seat up for election 2026"}
            ],
            "notes": "Transitioned from appointed to elected via 2022 referendum. First election Nov 2024. K-8 only; high school students attend Rockbridge County HS."
        },
        {
            "name": "Lynchburg",
            "type": "city",
            "school_division": "Lynchburg City Schools",
            "shared_with": None,
            "total_seats": 9,
            "selection_method": "appointed",
            "appointed_by": "City Council",
            "term_years": 3,
            "chair": "Dr. Atul Gupta",
            "vice_chair": "Daryl Conner",
            "members": [
                {"name": "Nigel Alleyne", "seat": "District 1"},
                {"name": "Daryl Conner", "seat": "District 1", "role": "Vice Chair"},
                {"name": "Jack Schewel", "seat": "District 1", "term_expires": 2029},
                {"name": "Myke Barron", "seat": "District 2"},
                {"name": "Letitia Lowery", "seat": "District 2", "term_expires": 2029},
                {"name": "Jibri Poe", "seat": "District 2"},
                {"name": "Dr. Atul Gupta", "seat": "District 3", "role": "Chair"},
                {"name": "Dr. Brenda Farmer", "seat": "District 3"},
                {"name": "Tiersha Royal", "seat": "District 3", "term_expires": 2029}
            ],
            "notes": "Appointed by City Council. 3 members per district (3 districts). 3-year terms, max 3 consecutive terms. One seat per district appointed annually."
        },
        {
            "name": "Manassas",
            "type": "city",
            "school_division": "Manassas City Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Jill Spall",
            "vice_chair": "Dr. Zella Jones",
            "members": [
                {"name": "Jill Spall", "seat": "At-Large", "role": "Chair", "term_expires": 2027},
                {"name": "Dr. Zella Jones", "seat": "At-Large", "role": "Vice Chair", "first_elected": 2024},
                {"name": "Diana Brown", "seat": "At-Large", "first_elected": 2024},
                {"name": "Dayna-Marie Miles", "seat": "At-Large", "first_elected": 2024},
                {"name": "Suzanne Seaberg", "seat": "At-Large", "first_elected": 2024},
                {"name": "Sara Brescia", "seat": "At-Large", "term_expires": 2027},
                {"name": "Lisa Stevens", "seat": "At-Large", "term_expires": 2027}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan."
        },
        {
            "name": "Manassas Park",
            "type": "city",
            "school_division": "Manassas Park City Schools",
            "shared_with": None,
            "total_seats": 5,
            "selection_method": "appointed",
            "appointed_by": "City Council",
            "term_years": 3,
            "chair": "Paul Alexander",
            "vice_chair": "Dr. Shaunte Jones",
            "members": [
                {"name": "Paul Alexander", "seat": "At-Large", "role": "Chair"},
                {"name": "Dr. Shaunte Jones", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Michael Cummings", "seat": "At-Large"},
                {"name": "Zach Graham", "seat": "At-Large", "term_expires": 2026},
                {"name": "Ellen Slobodnik", "seat": "At-Large"}
            ],
            "notes": "Appointed by City Council. 3-year terms. City explored charter amendment in 2024 but remains appointed."
        },
        {
            "name": "Martinsville",
            "type": "city",
            "school_division": "Martinsville City Public Schools",
            "shared_with": None,
            "total_seats": 5,
            "selection_method": "appointed",
            "appointed_by": "City Council",
            "term_years": 3,
            "chair": "Yvonne Givens",
            "vice_chair": "Michael Williamson",
            "members": [
                {"name": "Yvonne Givens", "seat": "At-Large", "role": "Chair"},
                {"name": "Michael Williamson", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Nekia Blackwell", "seat": "At-Large", "term_expires": 2026},
                {"name": "Heather Blankenbaker", "seat": "At-Large", "term_expires": 2026},
                {"name": "Cody Williams", "seat": "At-Large"}
            ],
            "notes": "Appointed by City Council. 3-year terms, max 3 consecutive terms."
        },
        {
            "name": "Newport News",
            "type": "city",
            "school_division": "Newport News Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "mixed",
            "term_years": 4,
            "chair": "Dr. Terri L. Best",
            "vice_chair": "Maritsa Alger",
            "members": [
                {"name": "Dr. Terri L. Best", "seat": "South District", "role": "Chair", "term_expires": 2026},
                {"name": "Maritsa Alger", "seat": "South District", "role": "Vice Chair", "term_expires": 2028},
                {"name": "Rebecca Aman", "seat": "Central District", "term_expires": 2028},
                {"name": "Douglas C. Brown", "seat": "North District", "term_expires": 2026},
                {"name": "Rasheena D. Harris", "seat": "North District", "term_expires": 2028},
                {"name": "Gary B. Hunter", "seat": "At-Large", "term_expires": 2026},
                {"name": "Lisa R. Surles-Law", "seat": "Central District", "term_expires": 2026}
            ],
            "notes": "2 members each from North, Central, South districts + 1 at-large. Staggered 4-year terms."
        },
        {
            "name": "Norfolk",
            "type": "city",
            "school_division": "Norfolk Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "by_district",
            "term_years": 4,
            "chair": "Tiffany Moore-Buffaloe",
            "vice_chair": "Sarah E. DiCalogero",
            "members": [
                {"name": "Dr. Adale M. Martin", "seat": "Ward 1"},
                {"name": "Tanya K. Bhasin", "seat": "Ward 2"},
                {"name": "Jodi M. Slaughter", "seat": "Ward 3"},
                {"name": "Tiffany Moore-Buffaloe", "seat": "Ward 4", "role": "Chair"},
                {"name": "Kenneth Paulson", "seat": "Ward 5"},
                {"name": "Sarah E. DiCalogero", "seat": "Superward 6", "role": "Vice Chair"},
                {"name": "Alfreda A. Thomas", "seat": "Superward 7"}
            ],
            "notes": "5 wards + 2 superwards. Transitioned from appointed to elected 2016-2018. Nonpartisan."
        },
        {
            "name": "Norton",
            "type": "city",
            "school_division": "Norton City Schools",
            "shared_with": None,
            "total_seats": 5,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Cody McElroy",
            "vice_chair": "Dr. Wes Campbell",
            "members": [
                {"name": "Cody McElroy", "seat": "At-Large", "role": "Chair", "first_elected": 2022},
                {"name": "Dr. Wes Campbell", "seat": "At-Large", "role": "Vice Chair", "first_elected": 2022},
                {"name": "Jonathan Broskey", "seat": "At-Large", "first_elected": 2022},
                {"name": "Madison Adams", "seat": "At-Large", "first_elected": 2024},
                {"name": "Mark Sturgill", "seat": "At-Large", "first_elected": 2024}
            ],
            "notes": "Staggered 4-year terms. Nonpartisan. VA's smallest independent city."
        }
    ]


def build_cities_pw():
    """Cities P-W: Petersburg, Poquoson, Portsmouth, Radford, Richmond, Roanoke,
    Salem, Staunton, Suffolk, Virginia Beach, Waynesboro, Williamsburg, Winchester."""
    return [
        {
            "name": "Petersburg",
            "type": "city",
            "school_division": "Petersburg City Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "by_ward",
            "term_years": 4,
            "chair": "Kenneth L. Pritchett",
            "vice_chair": "Steven L. Pierce Sr.",
            "members": [
                {"name": "Steven L. Pierce Sr.", "seat": "Ward 1", "role": "Vice Chair"},
                {"name": "Hal B. Miles", "seat": "Ward 2"},
                {"name": "Kenneth L. Pritchett", "seat": "Ward 3", "role": "Chair"},
                {"name": "Taccarri Tucker", "seat": "Ward 4"},
                {"name": "E. Joyce Proctor", "seat": "Ward 5"},
                {"name": "Bernard J. Lundy Jr.", "seat": "Ward 6"},
                {"name": "Adrian T. Dance Sr.", "seat": "Ward 7"}
            ],
            "notes": "Elected by ward. 4-year staggered terms. Nonpartisan."
        },
        {
            "name": "Poquoson",
            "type": "city",
            "school_division": "Poquoson City Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "appointed",
            "appointed_by": "City Council",
            "term_years": 4,
            "chair": "Christopher D. Burbage",
            "vice_chair": None,
            "members": [
                {"name": "Christopher D. Burbage", "seat": "Western Precinct", "role": "Chair", "term_expires": 2027},
                {"name": "Kristen Jones", "seat": "Western Precinct", "term_expires": 2028},
                {"name": "Jesse Maxwell", "seat": "Central Precinct", "term_expires": 2027},
                {"name": "Caitlin Orsborne", "seat": "Central Precinct", "term_expires": 2030},
                {"name": "Andrew Dowd", "seat": "Eastern Precinct", "term_expires": 2028},
                {"name": "Lauren Gilbert", "seat": "Eastern Precinct", "term_expires": 2027},
                {"name": "Joseph Coccimiglio", "seat": "At-Large", "term_expires": 2030}
            ],
            "notes": "Appointed by City Council."
        },
        {
            "name": "Portsmouth",
            "type": "city",
            "school_division": "Portsmouth Public Schools",
            "shared_with": None,
            "total_seats": 9,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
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
                {"name": "Dr. Jaclyn T. Walker", "seat": "At-Large", "term_expires": 2028}
            ],
            "notes": "Elected at-large. 4-year staggered terms. Nonpartisan."
        },
        {
            "name": "Radford",
            "type": "city",
            "school_division": "Radford City Public Schools",
            "shared_with": None,
            "total_seats": 5,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Gloria Boyd",
            "vice_chair": "Jane Swing",
            "members": [
                {"name": "Gloria Boyd", "seat": "At-Large", "role": "Chair"},
                {"name": "Jane Swing", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Chris Calfee", "seat": "At-Large"},
                {"name": "Brian Dobbins", "seat": "At-Large"},
                {"name": "Amanda Winter", "seat": "At-Large"}
            ],
            "notes": "Elected at-large. 4-year staggered terms. Nonpartisan."
        },
        {
            "name": "Richmond",
            "type": "city",
            "school_division": "Richmond Public Schools",
            "shared_with": None,
            "total_seats": 9,
            "selection_method": "elected",
            "election_type": "by_district",
            "term_years": 4,
            "chair": "Shavonda Fernandez",
            "vice_chair": "Matthew Percival",
            "members": [
                {"name": "Matthew Percival", "seat": "District 1", "role": "Vice Chair", "term_expires": 2029},
                {"name": "Katie Ricard", "seat": "District 2", "term_expires": 2029},
                {"name": "Ali Faruk", "seat": "District 3", "term_expires": 2029},
                {"name": "Wesley Hedgepeth", "seat": "District 4", "term_expires": 2029},
                {"name": "Stephanie Rizzi", "seat": "District 5", "term_expires": 2029},
                {"name": "Anne Holton", "seat": "District 6"},
                {"name": "Cheryl Burke", "seat": "District 7", "term_expires": 2029},
                {"name": "Emmett Jafari", "seat": "District 8", "term_expires": 2029},
                {"name": "Shavonda Fernandez", "seat": "District 9", "role": "Chair", "term_expires": 2029}
            ],
            "notes": "Elected by district (9 districts matching city council). 4-year terms. Nonpartisan."
        },
        {
            "name": "Roanoke",
            "type": "city",
            "school_division": "Roanoke City Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "appointed",
            "appointed_by": "City Council",
            "term_years": 3,
            "chair": "Rosalyn Houston Langston",
            "vice_chair": "Steve Burns",
            "members": [
                {"name": "Rosalyn Houston Langston", "seat": "At-Large", "role": "Chair"},
                {"name": "Steve Burns", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Tracy Brown", "seat": "At-Large"},
                {"name": "Regina Joiner", "seat": "At-Large"},
                {"name": "Kara Hare", "seat": "At-Large"},
                {"name": "Donna Littlepage", "seat": "At-Large"},
                {"name": "Derek Kaknes", "seat": "At-Large"}
            ],
            "notes": "Appointed by City Council. 3-year terms."
        },
        {
            "name": "Salem",
            "type": "city",
            "school_division": "Salem City Public Schools",
            "shared_with": None,
            "total_seats": 5,
            "selection_method": "appointed",
            "appointed_by": "City Council",
            "term_years": 3,
            "chair": "Andy Raines",
            "vice_chair": "Macel Janoschka",
            "members": [
                {"name": "Andy Raines", "seat": "At-Large", "role": "Chair", "term_expires": 2028},
                {"name": "Macel Janoschka", "seat": "At-Large", "role": "Vice Chair", "term_expires": 2026},
                {"name": "Teresa Sizemore", "seat": "At-Large", "term_expires": 2027},
                {"name": "Mike Crawley", "seat": "At-Large", "term_expires": 2028},
                {"name": "Chris King", "seat": "At-Large", "term_expires": 2027}
            ],
            "notes": "Appointed by City Council. 3-year terms."
        },
        {
            "name": "Staunton",
            "type": "city",
            "school_division": "Staunton City Public Schools",
            "shared_with": None,
            "total_seats": 6,
            "selection_method": "elected",
            "election_type": "at_large",
            "term_years": 4,
            "chair": "Kristin Siegel",
            "vice_chair": None,
            "members": [
                {"name": "Kristin Siegel", "seat": "At-Large", "role": "Chair", "term_expires": 2026},
                {"name": "Ronald Ramsey", "seat": "At-Large", "term_expires": 2028},
                {"name": "Joann Jeter", "seat": "At-Large", "term_expires": 2028},
                {"name": "Michele Kielty", "seat": "At-Large", "term_expires": 2028},
                {"name": "Fontella Brown-Bundy", "seat": "At-Large", "term_expires": 2026},
                {"name": "Stephanie Mason", "seat": "At-Large", "term_expires": 2026}
            ],
            "notes": "Elected at-large. 4-year staggered terms. Nonpartisan."
        },
        {
            "name": "Suffolk",
            "type": "city",
            "school_division": "Suffolk Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "by_borough",
            "term_years": 4,
            "chair": "Sean P. McGee",
            "vice_chair": "Heather S. Howell",
            "members": [
                {"name": "Kimberly A. Slingluff", "seat": "Chuckatuck Borough", "term_expires": 2026},
                {"name": "Karen L. Jenkins", "seat": "Cypress Borough", "term_expires": 2026},
                {"name": "Dawn Marie Brittingham", "seat": "Holy Neck Borough", "term_expires": 2026},
                {"name": "Valerie B. Fields", "seat": "Nansemond Borough", "term_expires": 2028},
                {"name": "Heather S. Howell", "seat": "Sleepy Hole Borough", "role": "Vice Chair", "term_expires": 2028},
                {"name": "Tyron D. Riddick", "seat": "Suffolk Borough", "term_expires": 2026},
                {"name": "Sean P. McGee", "seat": "Whaleyville Borough", "role": "Chair", "term_expires": 2028}
            ],
            "notes": "Elected by borough (7 boroughs). 4-year staggered terms. Nonpartisan."
        },
        {
            "name": "Virginia Beach",
            "type": "city",
            "school_division": "Virginia Beach City Public Schools",
            "shared_with": None,
            "total_seats": 11,
            "selection_method": "elected",
            "election_type": "mixed",
            "term_years": 4,
            "chair": None,
            "vice_chair": None,
            "members": [
                {"name": "Rose Dwyer", "seat": "District 1", "term_expires": 2028},
                {"name": "Kim Melnyk", "seat": "District 2", "term_expires": 2026},
                {"name": "Mark Bohenstiel", "seat": "District 3", "term_expires": 2028},
                {"name": "Dr. Alveta J. Green", "seat": "District 4", "term_expires": 2026},
                {"name": "Melinda Rogers", "seat": "District 5", "term_expires": 2028},
                {"name": "Michael Callan", "seat": "District 6", "term_expires": 2026},
                {"name": "Matt Cummings", "seat": "District 7", "term_expires": 2028},
                {"name": "David Culpepper", "seat": "District 8", "term_expires": 2026},
                {"name": "Carolyn D. Weems", "seat": "District 9", "term_expires": 2026},
                {"name": "Kathleen Brown", "seat": "District 10", "term_expires": 2026},
                {"name": "Sharon Felton", "seat": "At-Large", "term_expires": 2028}
            ],
            "notes": "10 districts + 1 at-large. 4-year staggered terms. Nonpartisan."
        },
        {
            "name": "Waynesboro",
            "type": "city",
            "school_division": "Waynesboro Public Schools",
            "shared_with": None,
            "total_seats": 5,
            "selection_method": "elected",
            "election_type": "mixed",
            "term_years": 4,
            "chair": "Amber Lipscomb",
            "vice_chair": None,
            "members": [
                {"name": "Diana Williams", "seat": "Ward A"},
                {"name": "Erika Smith", "seat": "Ward B"},
                {"name": "Debra Freeman", "seat": "Ward C"},
                {"name": "Amber Lipscomb", "seat": "Ward D", "role": "Chair"},
                {"name": "Nigel Stewart", "seat": "At-Large"}
            ],
            "notes": "4 wards + 1 at-large. 4-year staggered terms. Nonpartisan."
        },
        {
            "name": "Williamsburg",
            "type": "city",
            "school_division": "Williamsburg-James City County Public Schools",
            "shared_with": "James City County",
            "total_seats": 7,
            "williamsburg_seats": 2,
            "selection_method": "hybrid",
            "term_years": 4,
            "chair": "Andrea M. Donnor",
            "vice_chair": "Randy J. Riffle",
            "members": [
                {"name": "Andrea M. Donnor", "seat": "City of Williamsburg", "role": "Chair", "selection": "appointed", "term_expires": 2026},
                {"name": "Amy Chen", "seat": "City of Williamsburg", "selection": "appointed", "term_expires": 2027},
                {"name": "Sarah G. Ortego", "seat": "Jamestown District (JCC)", "selection": "elected"},
                {"name": "Randy J. Riffle", "seat": "Berkeley District (JCC)", "role": "Vice Chair", "selection": "elected", "term_expires": 2027},
                {"name": "Daniel R. Cavazos", "seat": "Roberts District (JCC)", "selection": "elected"},
                {"name": "Lisa Tait", "seat": "Stonehouse District (JCC)", "selection": "elected"},
                {"name": "Barbara Null", "seat": "Powhatan District (JCC)", "selection": "elected"}
            ],
            "notes": "Hybrid: 2 Williamsburg members appointed by City Council + 5 JCC members elected by district. Joint division since 1950s."
        },
        {
            "name": "Winchester",
            "type": "city",
            "school_division": "Winchester Public Schools",
            "shared_with": None,
            "total_seats": 7,
            "selection_method": "elected",
            "election_type": "mixed",
            "term_years": 4,
            "chair": "Bryan Pearce-Gonzales",
            "vice_chair": "Michael Birchenough",
            "members": [
                {"name": "Michael Birchenough", "seat": "Ward 1", "role": "Vice Chair", "term_expires": 2028},
                {"name": "Karen Burrough", "seat": "Ward 2", "term_expires": 2028},
                {"name": "Benjamin Rothermel", "seat": "Ward 3", "term_expires": 2028},
                {"name": "Bryan Pearce-Gonzales", "seat": "Ward 4", "role": "Chair", "term_expires": 2026},
                {"name": "Mary Tedrow", "seat": "At-Large", "term_expires": 2028},
                {"name": "Melissa Harris", "seat": "At-Large", "term_expires": 2026},
                {"name": "Kylie Zoller", "seat": "At-Large", "term_expires": 2026}
            ],
            "notes": "4 ward seats + 3 at-large. 4-year staggered terms. Nonpartisan."
        }
    ]


def build_counties_ac():
    """Counties A-C: Accomack through Cumberland (25 counties)."""
    return [
        {"name": "Accomack County", "type": "county", "school_division": "Accomack County Public Schools", "shared_with": None, "total_seats": 9, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Janet Martin-Turner", "vice_chair": "Edward F. Taylor",
         "members": [
             {"name": "Jesse W. Speidel", "seat": "District 1"},
             {"name": "Edward F. Taylor", "seat": "District 2", "role": "Vice Chair"},
             {"name": "Lisa M. Cropper Johnson", "seat": "District 3"},
             {"name": "P. Glenn Neal", "seat": "District 4"},
             {"name": "Camesha A. Handy", "seat": "District 5"},
             {"name": "Jason Weippert", "seat": "District 6"},
             {"name": "Janet Martin-Turner", "seat": "District 7", "role": "Chair"},
             {"name": "Stefanie Bowmann", "seat": "District 8"},
             {"name": "Malcolm White", "seat": "District 9"}
         ], "notes": "Transitioned from judicial appointment to elected in 2016 via referendum."},
        {"name": "Albemarle County", "type": "county", "school_division": "Albemarle County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Kate Acuff", "vice_chair": "Allison Spillman",
         "members": [
             {"name": "Kate Acuff", "seat": "Jack Jouett District", "role": "Chair"},
             {"name": "Allison Spillman", "seat": "At-Large", "role": "Vice Chair"},
             {"name": "Rebecca Berlin", "seat": "White Hall District"},
             {"name": "Bob Beard", "seat": "Samuel Miller District"},
             {"name": "Leslie Pryor", "seat": "Rio District", "notes": "Appointed Jan 2025 to fill vacancy"},
             {"name": "Judy Le", "seat": "Rivanna District"},
             {"name": "Ellen Moore Osborne", "seat": "Scottsville District"}
         ], "notes": "6 magisterial districts + 1 at-large. Nonpartisan."},
        {"name": "Alleghany County", "type": "county", "school_division": "Alleghany Highlands Public Schools", "shared_with": "Covington", "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Jon Lanford", "vice_chair": "Jay Woodson",
         "members": [
             {"name": "Jon Lanford", "seat": "Alleghany County", "role": "Chair"},
             {"name": "Jay Woodson", "seat": "Covington", "role": "Vice Chair"},
             {"name": "Bob Umstead", "seat": "Alleghany County"},
             {"name": "John Littleton", "seat": "Alleghany County"},
             {"name": "Danielle Morgan", "seat": "Alleghany County"},
             {"name": "Jonathan Arritt", "seat": "Covington"},
             {"name": "Nicole Clemons", "seat": "Covington"}
         ], "notes": "Merged with Covington City schools July 1, 2023. 4 county + 3 city seats."},
        {"name": "Amelia County", "type": "county", "school_division": "Amelia County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Dr. Sarah Tanner-Anderson", "vice_chair": "Dr. David Geraghty",
         "members": [
             {"name": "Dr. David Geraghty", "seat": "District 1", "role": "Vice Chair"},
             {"name": "Robyn Whittington", "seat": "District 2"},
             {"name": "Dr. Wes Eary", "seat": "District 3"},
             {"name": "Kay Fletcher", "seat": "District 4"},
             {"name": "Dr. Sarah Tanner-Anderson", "seat": "District 5", "role": "Chair"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Amherst County", "type": "county", "school_division": "Amherst County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "David Childress", "vice_chair": "Eric Orasi",
         "members": [
             {"name": "Lori R. Saunders", "seat": "District 1"},
             {"name": "Dawn Justice", "seat": "District 2"},
             {"name": "Chris Terry", "seat": "District 3"},
             {"name": "Priscilla M. Liggon", "seat": "District 4"},
             {"name": "Eric Orasi", "seat": "District 5", "role": "Vice Chair"},
             {"name": "David Childress", "seat": "At-Large", "role": "Chair"},
             {"name": "Jason Childress", "seat": "At-Large"}
         ], "notes": "5 district + 2 at-large. Transitioned from appointed to elected ~2021 via referendum."},
        {"name": "Appomattox County", "type": "county", "school_division": "Appomattox County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Jason L. Wells", "vice_chair": "Bobby K. Waddell",
         "members": [
             {"name": "Jason L. Wells", "seat": "Wreck Island District", "role": "Chair"},
             {"name": "Bobby K. Waddell", "seat": "Piney Mountain District", "role": "Vice Chair"},
             {"name": "Roger B. Stough", "seat": "Falling River District"},
             {"name": "Wyatt Torrence", "seat": "Appomattox River District"},
             {"name": "Gregory Smith", "seat": "Courthouse District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Arlington County", "type": "county", "school_division": "Arlington Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "at_large", "term_years": 4,
         "chair": "Miranda Turner", "vice_chair": "Kathleen Clark",
         "members": [
             {"name": "Miranda Turner", "seat": "At-Large", "role": "Chair"},
             {"name": "Kathleen Clark", "seat": "At-Large", "role": "Vice Chair", "first_elected": 2024},
             {"name": "Zuraya Tapia-Hadley", "seat": "At-Large", "first_elected": 2025},
             {"name": "Mary Kadera", "seat": "At-Large"},
             {"name": "Bethany Zecher Sutton", "seat": "At-Large"}
         ], "notes": "All at-large. Candidates often receive party endorsements but ballot is nonpartisan."},
        {"name": "Augusta County", "type": "county", "school_division": "Augusta County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "David Shiflett", "vice_chair": "Tim Swortzel",
         "members": [
             {"name": "David Shiflett", "seat": "Middle River District", "role": "Chair"},
             {"name": "Tim Swortzel", "seat": "Wayne District", "role": "Vice Chair"},
             {"name": "Dr. Sharon Griffin", "seat": "North River District"},
             {"name": "Mike Lawson", "seat": "South River District"},
             {"name": "Dr. John Ocheltree Jr.", "seat": "Pastures District"},
             {"name": "John Ward", "seat": "Riverheads District"},
             {"name": "Daniel Whitmire", "seat": "Beverley Manor District"}
         ], "notes": "Elected by magisterial district. Nonpartisan."},
        {"name": "Bath County", "type": "county", "school_division": "Bath County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": None, "vice_chair": None,
         "members": [
             {"name": "Zachary Burns", "seat": "District seat"},
             {"name": "Karen Hise", "seat": "District seat"},
             {"name": "Cathy Lowry", "seat": "District seat"},
             {"name": "Linda Puhle", "seat": "District seat"},
             {"name": "Clara Tennant", "seat": "District seat"}
         ], "notes": "Elected by district. Districts: Cedar Creek, Millboro, Warm Springs, Williamsville, Valley Springs."},
        {"name": "Bedford County", "type": "county", "school_division": "Bedford County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Christopher Daniels", "vice_chair": "Kurt Hubach",
         "members": [
             {"name": "Jordan Karnes", "seat": "District 1"},
             {"name": "Matthew Holbrook", "seat": "District 2"},
             {"name": "Steven Hill", "seat": "District 3"},
             {"name": "Jill Dobson", "seat": "District 4"},
             {"name": "Dora Purvis", "seat": "District 5"},
             {"name": "Kurt Hubach", "seat": "District 6", "role": "Vice Chair"},
             {"name": "Christopher Daniels", "seat": "District 7", "role": "Chair"}
         ], "notes": "Elected by district. Former City of Bedford reverted to town status in 2013."},
        {"name": "Bland County", "type": "county", "school_division": "Bland County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Phillip Buttery", "vice_chair": None,
         "members": [
             {"name": "Dave Andrews", "seat": "Seddon District"},
             {"name": "J.P. Agee", "seat": "Bland District"},
             {"name": "Duane Bailey", "seat": "Mechanicsburg District"},
             {"name": "Phillip Buttery", "seat": "Sharon District", "role": "Chair"},
             {"name": "Jerri Harman", "seat": "Rocky Gap District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Botetourt County", "type": "county", "school_division": "Botetourt County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Anna Weddle", "vice_chair": "Matthew East",
         "members": [
             {"name": "Anna Weddle", "seat": "Amsterdam District", "role": "Chair"},
             {"name": "Matthew East", "seat": "Blue Ridge District", "role": "Vice Chair"},
             {"name": "Dana McCaleb", "seat": "Fincastle District"},
             {"name": "Jenny Wilson", "seat": "Buchanan District"},
             {"name": "Tim Davidick", "seat": "Valley District"}
         ], "notes": "Elected by magisterial district. Nonpartisan."},
        {"name": "Brunswick County", "type": "county", "school_division": "Brunswick County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Tracie Seward", "vice_chair": "Timothy F. Puryear",
         "members": [
             {"name": "Tracie Seward", "seat": "Sturgeon District", "role": "Chair"},
             {"name": "Timothy F. Puryear", "seat": "Totaro District", "role": "Vice Chair"},
             {"name": "Dr. Elizabeth Burns", "seat": "Red Oak District"},
             {"name": "Monica McMillan", "seat": "Powellton District"},
             {"name": "Roy Warwick", "seat": "Meherrin District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Buchanan County", "type": "county", "school_division": "Buchanan County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "David Thornbury", "vice_chair": "Mike Thompson",
         "members": [
             {"name": "David Thornbury", "seat": "South Grundy District", "role": "Chair"},
             {"name": "Mike Thompson", "seat": "Hurricane District", "role": "Vice Chair"},
             {"name": "Ray Blankenship", "seat": "Garden District"},
             {"name": "Jack Compton", "seat": "Prater District"},
             {"name": "Angie McClanahan", "seat": "North Grundy District"},
             {"name": "Tommy Blankenship", "seat": "Knox District"},
             {"name": "Brian Looney", "seat": "Rocklick District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Buckingham County", "type": "county", "school_division": "Buckingham County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Theresa D. Bryant", "vice_chair": "Pamela P. Morris",
         "members": [
             {"name": "Jacqueline J. Newton", "seat": "District 1"},
             {"name": "Rachel M. Castello-Dunn", "seat": "District 2"},
             {"name": "Pamela P. Morris", "seat": "District 3", "role": "Vice Chair"},
             {"name": "Joii W. Goodman", "seat": "District 4"},
             {"name": "Sherry S. Ragland", "seat": "District 5"},
             {"name": "Michelle Ford", "seat": "District 6"},
             {"name": "Theresa D. Bryant", "seat": "District 7", "role": "Chair"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Campbell County", "type": "county", "school_division": "Campbell County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "David Phillips", "vice_chair": "Karen Tanner",
         "members": [
             {"name": "Barry Jones", "seat": "Concord District"},
             {"name": "Gary Mattox", "seat": "Altavista District"},
             {"name": "Dr. Scott Miller", "seat": "Brookneal District"},
             {"name": "Ann Parker", "seat": "Timberlake District"},
             {"name": "David Phillips", "seat": "Rustburg District", "role": "Chair"},
             {"name": "Karen Tanner", "seat": "Sunburst District", "role": "Vice Chair"},
             {"name": "Kristen Vaughan", "seat": "Spring Hill District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Caroline County", "type": "county", "school_division": "Caroline County Public Schools", "shared_with": None, "total_seats": 6, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Michele Wayman", "vice_chair": "Mark Jones",
         "members": [
             {"name": "Dr. JoWanda Rollins-Fells", "seat": "Reedy Church District"},
             {"name": "Calvin Taylor Sr.", "seat": "Port Royal District"},
             {"name": "Shawn Kelley", "seat": "Madison District"},
             {"name": "Lydell Fortune", "seat": "Mattaponi District", "first_elected": 2023},
             {"name": "Dr. Michael Hubbard", "seat": "Bowling Green District", "first_elected": 2023},
             {"name": "Allison Sears", "seat": "Western Caroline District", "first_elected": 2023}
         ], "notes": "Uses titles President/Vice President. Elected by district. Nonpartisan."},
        {"name": "Carroll County", "type": "county", "school_division": "Carroll County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Brian Spencer", "vice_chair": "Jennifer Sowers",
         "members": [
                {"name": "Jennifer Sowers", "seat": "Laurel Fork District", "role": "Chair"},
                {"name": "Joey Haynes", "seat": "Fancy Gap District", "role": "Vice Chair"},
                {"name": "Abigail Burnette", "seat": "Pine Creek District"},
                {"name": "Alvin Davidson", "seat": "Sulphur Springs District"},
                {"name": "Lindsey Utt", "seat": "Pipers Gap District"}
            ], "notes": "Elected by district. Nonpartisan. Some recent turnover."},
        {"name": "Charles City County", "type": "county", "school_division": "Charles City County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "appointed", "appointed_by": "governing body", "term_years": 4,
         "chair": "Rodney Tyler", "vice_chair": "Joy Harris",
         "members": [
             {"name": "Rodney Tyler", "seat": "At-Large", "role": "Chair"},
             {"name": "Joy Harris", "seat": "At-Large", "role": "Vice Chair"},
             {"name": "Marchelle Hampton", "seat": "At-Large"},
             {"name": "Royce Paige", "seat": "At-Large"},
             {"name": "Donna Harwood", "seat": "At-Large"}
         ], "notes": "One of few remaining Virginia counties with an appointed school board."},
        {"name": "Charlotte County", "type": "county", "school_division": "Charlotte County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Scotty Hamlett", "vice_chair": "R.B. Jay George",
         "members": [
             {"name": "Scotty Hamlett", "seat": "Cullen/Red House District", "role": "Chair"},
             {"name": "R.B. Jay George", "seat": "Keysville District", "role": "Vice Chair"},
             {"name": "Gloria Talbott", "seat": "Drakes Branch District"},
             {"name": "Lauren Willis", "seat": "Bacon/Saxe District"},
             {"name": "Dr. Elise A. Green", "seat": "Aspen/Phenix District"},
             {"name": "Rick Brown", "seat": "County Seat District"},
             {"name": "Teresa Dunaway", "seat": "Red Oak/Wylliesburg District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Chesterfield County", "type": "county", "school_division": "Chesterfield County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Ann Crawley Coker", "vice_chair": "Lisa Martin Hudgins",
         "members": [
             {"name": "Ann Crawley Coker", "seat": "Bermuda District", "role": "Chair"},
             {"name": "Dr. Jenna Darby", "seat": "Clover Hill District", "notes": "Interim appointee replacing Dot Heffron"},
             {"name": "Dominique Renee Chatters", "seat": "Dale District"},
             {"name": "Steven Paranto", "seat": "Matoaca District"},
             {"name": "Lisa Martin Hudgins", "seat": "Midlothian District", "role": "Vice Chair"}
         ], "notes": "Elected by magisterial district. Nonpartisan."},
        {"name": "Clarke County", "type": "county", "school_division": "Clarke County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Katie Kerr-Hobert", "vice_chair": "Clay Brumback",
         "members": [
             {"name": "Katie Kerr-Hobert", "seat": "Berryville District", "role": "Chair"},
             {"name": "Clay Brumback", "seat": "White Post District", "role": "Vice Chair"},
             {"name": "Mike Sipe", "seat": "Buckmarsh District", "first_elected": 2025},
             {"name": "Casey Kennedy", "seat": "Russell District"},
             {"name": "Michael Wilson", "seat": "Millwood District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Craig County", "type": "county", "school_division": "Craig County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Trace Bellassai", "vice_chair": "Darren Gilreath",
         "members": [
             {"name": "Trace Bellassai", "seat": "Craig City District", "role": "Chair"},
             {"name": "Darren Gilreath", "seat": "Simmonsville District", "role": "Vice Chair"},
             {"name": "Y. Kevin Altizer", "seat": "Craig Creek District"},
             {"name": "Faye Powers", "seat": "Potts Mountain District"},
             {"name": "Shannon Whitlock", "seat": "New Castle District", "first_elected": 2025}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Culpeper County", "type": "county", "school_division": "Culpeper County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Barbara Brown", "vice_chair": "Kelley A. Pearson",
         "members": [
             {"name": "Barbara Brown", "seat": "Catalpa District", "role": "Chair"},
             {"name": "Kelley A. Pearson", "seat": "Salem District", "role": "Vice Chair"},
             {"name": "Elizabeth S. Hutchins", "seat": "Stevensburg District"},
             {"name": "Patricia A. Baker", "seat": "East Fairfax District"},
             {"name": "Christina H. Burnett", "seat": "West Fairfax District"},
             {"name": "Toni G. Sheads", "seat": "Jefferson District", "first_elected": 2025},
             {"name": "Elizabeth Howard Smith", "seat": "Cedar Mountain District"}
         ], "notes": "Elected by magisterial district. Nonpartisan."},
        {"name": "Cumberland County", "type": "county", "school_division": "Cumberland County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Ginger Sanderson", "vice_chair": None,
         "members": [
             {"name": "Ginger Sanderson", "seat": "District 1", "role": "Chair"},
             {"name": "Yvonne Earvin", "seat": "District 2", "first_elected": 2025},
             {"name": "Latesha Anderson", "seat": "District 3"},
             {"name": "Leigh McCrea", "seat": "District 4"},
             {"name": "Everleane R. Randolph", "seat": "District 5"}
         ], "notes": "Elected by district. Nonpartisan."}
    ]


def build_counties_dh():
    """Counties D-H: Dickenson through Highland (20 counties)."""
    return [
        {"name": "Dickenson County", "type": "county", "school_division": "Dickenson County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Jason Hicks", "vice_chair": "Jamie Hackney",
         "members": [
             {"name": "Jason Hicks", "seat": "Kennedy District", "role": "Chair"},
             {"name": "Jamie Hackney", "seat": "Sandlick District", "role": "Vice Chair"},
             {"name": "Rick Mullins", "seat": "Willis District"},
             {"name": "David Vanover", "seat": "Clintwood District"},
             {"name": "Damon Rasnick", "seat": "Ervinton District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Dinwiddie County", "type": "county", "school_division": "Dinwiddie County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Mary M. Benjamin", "vice_chair": "Dwayne G. Walker",
         "members": [
             {"name": "Dr. Elaine J. Pearson", "seat": "District 1"},
             {"name": "Dwayne G. Walker", "seat": "District 2", "role": "Vice Chair"},
             {"name": "Barbara T. Pittman", "seat": "District 3"},
             {"name": "Mary M. Benjamin", "seat": "District 4", "role": "Chair"},
             {"name": "Jason L. Brown II", "seat": "District 5", "notes": "Newly elected"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Essex County", "type": "county", "school_division": "Essex County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Jaime Gomes", "vice_chair": "Roger Gross",
         "members": [
             {"name": "Jaime Gomes", "seat": "Greater Tappahannock", "role": "Chair"},
             {"name": "Roger Gross", "seat": "At-Large", "role": "Vice Chair"},
             {"name": "Garlyn Bundy", "seat": "North District"},
             {"name": "Christopher Hundley", "seat": "South District"},
             {"name": "Charmaine Young-Waddy", "seat": "Central District"}
         ], "notes": "Mixed: district + at-large. Nonpartisan."},
        {"name": "Fairfax County", "type": "county", "school_division": "Fairfax County Public Schools", "shared_with": "Fairfax City (contract)", "total_seats": 12, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Sandy Anderson", "vice_chair": "Robyn Lady",
         "members": [
             {"name": "Sandy Anderson", "seat": "Springfield District", "role": "Chair"},
             {"name": "Robyn Lady", "seat": "Dranesville District", "role": "Vice Chair"},
             {"name": "Karl Frisch", "seat": "Providence District"},
             {"name": "Kyle McDaniel", "seat": "At-Large"},
             {"name": "Ryan McElveen", "seat": "At-Large"},
             {"name": "Ilryong Moon", "seat": "At-Large"},
             {"name": "Rachna Sizemore Heizer", "seat": "Braddock District"},
             {"name": "Melanie Meren", "seat": "Hunter Mill District"},
             {"name": "Marcia St. John-Cunning", "seat": "Franconia District"},
             {"name": "Dr. Ricardy Anderson", "seat": "Mason District"},
             {"name": "Mateo Dunne", "seat": "Mount Vernon District"},
             {"name": "Seema Dixit", "seat": "Sully District"}
         ], "notes": "VA's largest school board: 9 district + 3 at-large. Also serves Fairfax City students. ~180,000 students."},
        {"name": "Fauquier County", "type": "county", "school_division": "Fauquier County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Susan Pauling", "vice_chair": "Donna Grove",
         "members": [
             {"name": "Susan Pauling", "seat": "Center District", "role": "Chair"},
             {"name": "Donna Grove", "seat": "Cedar Run District", "role": "Vice Chair"},
             {"name": "Clay Campbell", "seat": "Scott District"},
             {"name": "Dr. Danielle Dean", "seat": "Marshall District"},
             {"name": "Steve Lewis", "seat": "Lee District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Floyd County", "type": "county", "school_division": "Floyd County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "James Ingram", "vice_chair": "Laura H. Leroy",
         "members": [
             {"name": "James Ingram", "seat": "Little River District", "role": "Chair"},
             {"name": "Laura H. Leroy", "seat": "Burks Fork District", "role": "Vice Chair"},
             {"name": "Kirsten M. Vest", "seat": "Locust Grove District"},
             {"name": "Deborah Snellings", "seat": "Court House District", "first_elected": 2025},
             {"name": "C. Gene Bishop", "seat": "Indian Valley District", "first_elected": 2025}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Fluvanna County", "type": "county", "school_division": "Fluvanna County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Andre Key", "vice_chair": "Charles Rittenhouse",
         "members": [
             {"name": "Andre Key", "seat": "Rivanna District", "role": "Chair"},
             {"name": "Charles Rittenhouse", "seat": "Cunningham District", "role": "Vice Chair"},
             {"name": "Sean Brennan", "seat": "Columbia District", "first_elected": 2025},
             {"name": "R. Anthony Edmonds", "seat": "Fork Union District", "first_elected": 2025},
             {"name": "Dr. James Kelley", "seat": "Palmyra District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Franklin County", "type": "county", "school_division": "Franklin County Public Schools", "shared_with": None, "total_seats": 8, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Dawn McCray", "vice_chair": "Jeff Worley",
         "members": [
             {"name": "Dawn McCray", "seat": "Boone District", "role": "Chair"},
             {"name": "Jeff Worley", "seat": "Rocky Mount District", "role": "Vice Chair"},
             {"name": "Danny Agee", "seat": "Union Hall District"},
             {"name": "Kevin David", "seat": "At-Large"},
             {"name": "Arlet Greer", "seat": "Blackwater District"},
             {"name": "Jonathan Holley", "seat": "Blue Ridge District"},
             {"name": "Rebekah Slocum", "seat": "Gills Creek District"},
             {"name": "Carletta Whiting", "seat": "Snow Creek District"}
         ], "notes": "7 district + 1 at-large. Nonpartisan."},
        {"name": "Frederick County", "type": "county", "school_division": "Frederick County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Marina Caruso", "vice_chair": "Patrick North",
         "members": [
             {"name": "Marina Caruso", "seat": "Gainesboro District", "role": "Chair"},
             {"name": "Patrick North", "seat": "Shawnee District", "role": "Vice Chair"},
             {"name": "Daryl Bell", "seat": "Opequon District"},
             {"name": "Dianna Klein", "seat": "At-Large"},
             {"name": "Joe Moran", "seat": "Stonewall District"},
             {"name": "Mike Procuk", "seat": "Redbud District"},
             {"name": "Scott Sturdivant", "seat": "Back Creek District"}
         ], "notes": "6 district + 1 at-large. Nonpartisan."},
        {"name": "Giles County", "type": "county", "school_division": "Giles County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Jason B. Buckland", "vice_chair": None,
         "members": [
             {"name": "Jason B. Buckland", "seat": "Western District", "role": "Chair"},
             {"name": "Larry Jay Williams", "seat": "Eastern District"},
             {"name": "Nicole Price", "seat": "Central District"},
             {"name": "Melissa Guynn", "seat": "At-Large"},
             {"name": "William Davy Price", "seat": "At-Large"}
         ], "notes": "3 district + 2 at-large. Nonpartisan."},
        {"name": "Gloucester County", "type": "county", "school_division": "Gloucester County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Leonne M. Arsenovic", "vice_chair": "Anita Parker",
         "members": [
             {"name": "Leonne M. Arsenovic", "seat": "Ware District", "role": "Chair"},
             {"name": "Anita Parker", "seat": "Petsworth District", "role": "Vice Chair"},
             {"name": "Troy M. Andersen", "seat": "Gloucester Point District"},
             {"name": "Carlton L. Drew", "seat": "York District"},
             {"name": "Kari E. Scruggs", "seat": "Abingdon District"},
             {"name": "Nicole T. McPherson", "seat": "At-Large"},
             {"name": "Cindy M. Saulman", "seat": "At-Large"}
         ], "notes": "5 district + 2 at-large. Nonpartisan."},
        {"name": "Goochland County", "type": "county", "school_division": "Goochland County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "L. Meredith Moses", "vice_chair": "Karen M. Wirsing",
         "members": [
             {"name": "L. Meredith Moses", "seat": "District 1", "role": "Chair"},
             {"name": "Karen M. Wirsing", "seat": "District 2", "role": "Vice Chair"},
             {"name": "Angela S. Allen", "seat": "District 3"},
             {"name": "Michelle F. Maxwell", "seat": "District 4"},
             {"name": "M. Ellen Robinson", "seat": "District 5"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Grayson County", "type": "county", "school_division": "Grayson County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Diane Haynes", "vice_chair": None,
         "members": [
             {"name": "Diane Haynes", "seat": "Oldtown District", "role": "Chair"},
             {"name": "Jody Poole", "seat": "Providence District"},
             {"name": "Troy Sage", "seat": "Wilson District"},
             {"name": "Jonathan Warren", "seat": "At-Large"},
             {"name": "Kevin Weatherman", "seat": "Elk Creek District", "first_elected": 2025}
         ], "notes": "4 district + 1 at-large. Nonpartisan."},
        {"name": "Greene County", "type": "county", "school_division": "Greene County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Kelly Greer", "vice_chair": "Cara Bickers",
         "members": [
             {"name": "Kelly Greer", "seat": "At-Large", "role": "Chair"},
             {"name": "Cara Bickers", "seat": "Monroe District", "role": "Vice Chair"},
             {"name": "Cherish Alberts", "seat": "Ruckersville District"},
             {"name": "Rebecca Roach", "seat": "Stanardsville District", "first_elected": 2025},
             {"name": "David Mastervich", "seat": "Midway District", "first_elected": 2025}
         ], "notes": "4 district + 1 at-large. Nonpartisan."},
        {"name": "Greensville County", "type": "county", "school_division": "Greensville County Public Schools", "shared_with": "Emporia", "total_seats": 6, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Janet Roberts", "vice_chair": "Rustin R. Jessee",
         "members": [
             {"name": "Janet Roberts", "seat": "District 1", "role": "Chair"},
             {"name": "Ronnel E. Pearson", "seat": "District 2"},
             {"name": "Bessie Reed-Moore", "seat": "District 3"},
             {"name": "Rustin R. Jessee", "seat": "District 4", "role": "Vice Chair"},
             {"name": "Marva Dunn", "seat": "City of Emporia"},
             {"name": "Vacant", "seat": "City of Emporia", "notes": "Second city seat status uncertain"}
         ], "notes": "Shared division serving Greensville County and Emporia. 4 county districts + 2 Emporia seats."},
        {"name": "Halifax County", "type": "county", "school_division": "Halifax County Public Schools", "shared_with": None, "total_seats": 8, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Derek C. Mason", "vice_chair": "Jimmy Clay",
         "members": [
             {"name": "Stacy J. Runion", "seat": "District 1"},
             {"name": "Roy Keith Lloyd", "seat": "District 2"},
             {"name": "Melissa E. Hicks", "seat": "District 3"},
             {"name": "Derek C. Mason", "seat": "District 4", "role": "Chair"},
             {"name": "Jimmy Clay", "seat": "District 5", "role": "Vice Chair"},
             {"name": "Mark A. Gosney", "seat": "District 6", "first_elected": 2025},
             {"name": "Holly Comer", "seat": "District 7"},
             {"name": "Walter Potts Jr.", "seat": "District 8"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Hanover County", "type": "county", "school_division": "Hanover County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "appointed", "appointed_by": "Board of Supervisors", "term_years": 4,
         "chair": "Whitney Welsh", "vice_chair": "Dr. William D. Sroufe",
         "members": [
             {"name": "Whitney Welsh", "seat": "Henry District", "role": "Chair"},
             {"name": "Dr. William D. Sroufe", "seat": "Cold Harbor District", "role": "Vice Chair"},
             {"name": "Karen Lynne", "seat": "Ashland District"},
             {"name": "Greg Coleman", "seat": "Beaverdam District"},
             {"name": "Bob Seifert", "seat": "Chickahominy District"},
             {"name": "Ryan Martin", "seat": "Mechanicsville District"},
             {"name": "Frank E. Shelp", "seat": "South Anna District"}
         ], "notes": "One of ~11 VA localities with appointed school board. Appointed by Board of Supervisors. 4-year terms (July 1 - June 30)."},
        {"name": "Henrico County", "type": "county", "school_division": "Henrico County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Marcie Shea", "vice_chair": "Madison Irving",
         "members": [
             {"name": "Marcie Shea", "seat": "Tuckahoe District", "role": "Chair"},
             {"name": "Madison Irving", "seat": "Three Chopt District", "role": "Vice Chair"},
             {"name": "Alicia Atkins", "seat": "Varina District"},
             {"name": "Kristi Briggs Kinsella", "seat": "Brookland District"},
             {"name": "Ryan Young", "seat": "Fairfield District"}
         ], "notes": "Elected by magisterial district. Nonpartisan."},
        {"name": "Henry County", "type": "county", "school_division": "Henry County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Teddy Martin II", "vice_chair": "Ben Gravely",
         "members": [
             {"name": "Teddy Martin II", "seat": "Reed Creek District", "role": "Chair"},
             {"name": "Ben Gravely", "seat": "Iriswood District", "role": "Vice Chair"},
             {"name": "Sherry Vestal", "seat": "Blackberry District"},
             {"name": "Cherie Whitlow", "seat": "Collinsville District"},
             {"name": "Valeria Edwards", "seat": "Horsepasture District"},
             {"name": "Champ Hardie", "seat": "Ridgeway District"},
             {"name": "Jonathan Martin", "seat": "At-Large"}
         ], "notes": "6 district + 1 at-large. Nonpartisan."},
        {"name": "Highland County", "type": "county", "school_division": "Highland County Public Schools", "shared_with": None, "total_seats": 3, "selection_method": "elected", "election_type": "at_large", "term_years": 4,
         "chair": "Sherry Sullenberger", "vice_chair": "Jason Wilfong",
         "members": [
             {"name": "Sherry Sullenberger", "seat": "At-Large", "role": "Chair"},
             {"name": "Jason Wilfong", "seat": "At-Large", "role": "Vice Chair"},
             {"name": "Kenny Hodges", "seat": "At-Large"}
         ], "notes": "VA's smallest school board (3 seats). All elected at-large. VA's least populous county."}
    ]


def build_counties_in():
    """Counties I-N: Isle of Wight through Nottoway (20 counties)."""
    return [
        {"name": "Isle of Wight County", "type": "county", "school_division": "Isle of Wight County Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Jarad Ford", "vice_chair": "Mark Wooster",
         "members": [
                {"name": "Vacant", "seat": "District 1 (Smithfield)", "notes": "Seat vacant as of 2026"},
                {"name": "Mark Wooster", "seat": "District 2 (Windsor)"},
                {"name": "Jarad Ford", "seat": "District 3 (Newport)", "role": "Vice Chair"},
                {"name": "Jason Maresh", "seat": "District 4 (Hardy)"},
                {"name": "Stella Bradshaw", "seat": "District 5 (Carrsville)"}
            ], "notes": "Elected by district. Nonpartisan."},
        {"name": "James City County", "type": "county", "school_division": "Williamsburg-James City County Public Schools", "shared_with": "Williamsburg", "total_seats": 7, "selection_method": "hybrid", "term_years": 4,
         "chair": "Andrea M. Donnor", "vice_chair": "Randy J. Riffle",
         "members": [
             {"name": "Andrea M. Donnor", "seat": "City of Williamsburg", "role": "Chair", "selection": "appointed"},
             {"name": "Amy Chen", "seat": "City of Williamsburg", "selection": "appointed"},
             {"name": "Sarah G. Ortego", "seat": "Jamestown District", "selection": "elected"},
             {"name": "Randy J. Riffle", "seat": "Berkeley District", "role": "Vice Chair", "selection": "elected"},
             {"name": "Daniel R. Cavazos", "seat": "Roberts District", "selection": "elected"},
             {"name": "Lisa Tait", "seat": "Stonehouse District", "selection": "elected"},
             {"name": "Barbara Null", "seat": "Powhatan District", "selection": "elected"}
         ], "notes": "Shared with Williamsburg. 5 JCC members elected by district + 2 Williamsburg members appointed by City Council."},
        {"name": "King and Queen County", "type": "county", "school_division": "King and Queen County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Celestine Gaines", "vice_chair": "Harwood Hall",
         "members": [
                {"name": "Celestine Gaines", "seat": "Newtown District", "role": "Chair"},
                {"name": "Harwood Hall", "seat": "Shanghai District", "role": "Vice Chair"},
                {"name": "Daryl Oakley", "seat": "Buena Vista District"},
                {"name": "Howard Hill", "seat": "St. Stephens District"},
                {"name": "Brenda Lee", "seat": "Stevensville District"}
            ], "notes": "Elected by district. Nonpartisan."},
        {"name": "King George County", "type": "county", "school_division": "King George County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Colleen Davis", "vice_chair": "Carrie Cleveland",
         "members": [
                {"name": "Colleen Davis", "seat": "Dahlgren District", "role": "Chair", "term_expires": 2027},
                {"name": "Carrie Cleveland", "seat": "James Monroe District", "role": "Vice Chair", "term_expires": 2029},
                {"name": "Ed Frank", "seat": "At-Large", "term_expires": 2027},
                {"name": "Cathy Hoover", "seat": "James Madison District", "term_expires": 2027},
                {"name": "Rachel Scott", "seat": "Shiloh District", "term_expires": 2029}
            ], "notes": "4 district + 1 at-large. Nonpartisan."},
        {"name": "King William County", "type": "county", "school_division": "King William County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Eric Farmer", "vice_chair": "Veda G. Frazier",
         "members": [
                {"name": "Eric Farmer", "seat": "District 2 - Sweet Hall/Courthouse", "role": "Chair"},
                {"name": "Veda G. Frazier", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Lindsey Catlett", "seat": "District 3 - Aylett"},
                {"name": "Scott Wassenberg", "seat": "District 4 - Manquin"},
                {"name": "Patricia Atkins", "seat": "District 5 - Mangohick"}
            ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Lancaster County", "type": "county", "school_division": "Lancaster County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Joan Gravatt", "vice_chair": "Cindy Clarke",
         "members": [
                {"name": "Faith Kemp", "seat": "District 1"},
                {"name": "Kenya Moody", "seat": "District 2"},
                {"name": "Cindy Clarke", "seat": "District 3", "role": "Vice Chair"},
                {"name": "Joan Gravatt", "seat": "District 4", "role": "Chair"},
                {"name": "Margaret Socey", "seat": "District 5"}
            ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Lee County", "type": "county", "school_division": "Lee County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Armor Persons", "vice_chair": "William F. Ribble Jr.",
         "members": [
                {"name": "Samuel Fisher", "seat": "District 1"},
                {"name": "Melisa W. Giovannelli", "seat": "District 2"},
                {"name": "William F. Ribble Jr.", "seat": "District 3", "role": "Vice Chair"},
                {"name": "Debbie Jordan", "seat": "District 4"},
                {"name": "Armor Persons", "seat": "District 5", "role": "Chair"}
            ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Loudoun County", "type": "county", "school_division": "Loudoun County Public Schools", "shared_with": None, "total_seats": 9, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "April Chandler", "vice_chair": "Anne Donohue",
         "members": [
                {"name": "April Chandler", "seat": "Algonkian District", "role": "Chair"},
                {"name": "Anne Donohue", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Deana Griffiths", "seat": "Ashburn District"},
                {"name": "Ross Svenson", "seat": "Broad Run District"},
                {"name": "Kari LaBell", "seat": "Catoctin District"},
                {"name": "Jon Pepper", "seat": "Dulles District"},
                {"name": "Lauren Shernoff", "seat": "Leesburg District"},
                {"name": "Dr. Sumera Rashid", "seat": "Little River District"},
                {"name": "Amy Riccardi", "seat": "Sterling District"}
            ], "notes": "8 district + 1 at-large. ~80,000+ students. Nonpartisan."},
        {"name": "Louisa County", "type": "county", "school_division": "Louisa County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Gregory V. Strickland", "vice_chair": "Gail O. Proffitt",
         "members": [
                {"name": "Gregory V. Strickland", "seat": "Patrick Henry District", "role": "Chair"},
                {"name": "Gail O. Proffitt", "seat": "Mountain Road District", "role": "Vice Chair"},
                {"name": "Billy A. Seay", "seat": "Louisa District"},
                {"name": "Lloyd Runnett", "seat": "Mineral District"},
                {"name": "Stephen C. Harris", "seat": "Cuckoo District"},
                {"name": "Debbie Hoffman", "seat": "Green Springs District"},
                {"name": "Bernie Hill", "seat": "Jackson District"}
            ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Lunenburg County", "type": "county", "school_division": "Lunenburg County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": None, "vice_chair": None,
         "members": [
                {"name": "Tony Craven", "seat": "District 1"},
                {"name": "Karen Champion", "seat": "District 2"},
                {"name": "Ruby Ingram", "seat": "District 3"},
                {"name": "Melanie Currin", "seat": "District 4"},
                {"name": "Kendall Lee", "seat": "District 5"},
                {"name": "Doug Aubel", "seat": "District 6"},
                {"name": "Cheryl Berumen-Rivas", "seat": "District 7"}
            ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Madison County", "type": "county", "school_division": "Madison County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "at_large", "term_years": 4,
         "chair": "Gregory Martz", "vice_chair": "Graham Davidson",
         "members": [
                {"name": "Gregory Martz", "seat": "At-Large", "role": "Chair"},
                {"name": "Graham Davidson", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Mitch Dickey", "seat": "At-Large"},
                {"name": "Lauran Gordon", "seat": "At-Large"},
                {"name": "Susanna Wood", "seat": "At-Large"}
            ], "notes": "All 5 members elected at-large countywide. Nonpartisan."},
        {"name": "Mathews County", "type": "county", "school_division": "Mathews County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "at_large", "term_years": 4,
         "chair": "Dr. Marianne Gibbs", "vice_chair": "Linda G. Hodges",
         "members": [
                {"name": "Dr. Marianne Gibbs", "seat": "At-Large", "role": "Chair"},
                {"name": "Linda G. Hodges", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Mary K. Diggs", "seat": "At-Large"},
                {"name": "Robert A. Dobson", "seat": "At-Large"},
                {"name": "Calvin G. Morgan", "seat": "At-Large"}
            ], "notes": "All 5 members elected at-large countywide. Nonpartisan."},
        {"name": "Mecklenburg County", "type": "county", "school_division": "Mecklenburg County Public Schools", "shared_with": None, "total_seats": 9, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": None, "vice_chair": None,
         "members": [
                {"name": "Lindell Palmer", "seat": "District 1"},
                {"name": "Dora Garner", "seat": "District 2"},
                {"name": "Donna Coleman", "seat": "District 3"},
                {"name": "Travis Wright", "seat": "District 4"},
                {"name": "Eleesha Chaney", "seat": "District 5"},
                {"name": "Jason Winter", "seat": "District 6"},
                {"name": "Dan Arnold", "seat": "District 7"},
                {"name": "Ricky Allgood", "seat": "District 8"},
                {"name": "Glenn Edwards", "seat": "District 9"}
            ], "notes": "One of VA's largest school boards. Elected by district. Nonpartisan."},
        {"name": "Middlesex County", "type": "county", "school_division": "Middlesex County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Dr. Dana Burnett", "vice_chair": "Tiffany Robins",
         "members": [
                {"name": "Karen McMinn", "seat": "Hartfield District"},
                {"name": "Dr. Dana Burnett", "seat": "Saluda District", "role": "Chair"},
                {"name": "Tiffany Robins", "seat": "Pinetop District", "role": "Vice Chair"},
                {"name": "Elliott Reed", "seat": "Jamaica District"},
                {"name": "Thomas Kennedy", "seat": "Harmony Village District"}
            ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Montgomery County", "type": "county", "school_division": "Montgomery County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Laura Purcell", "vice_chair": "Derek Rountree",
         "members": [
             {"name": "Matthew Roberts", "seat": "District A", "term_expires": 2029},
             {"name": "Penny Franklin", "seat": "District B", "term_expires": 2027},
             {"name": "Dana Partin", "seat": "District C", "term_expires": 2029},
             {"name": "Jamie M. Bond", "seat": "District D", "term_expires": 2029},
             {"name": "Derek Rountree", "seat": "District E", "role": "Vice Chair", "term_expires": 2027},
             {"name": "Laura Purcell", "seat": "District F", "role": "Chair", "term_expires": 2027},
             {"name": "Ed Gitre", "seat": "District G", "term_expires": 2027}
         ], "notes": "Elected by district (A-G). Home to Virginia Tech. Nonpartisan."},
        {"name": "Nelson County", "type": "county", "school_division": "Nelson County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": None, "vice_chair": None,
         "members": [
                {"name": "Joe Kennedy", "seat": "East District"},
                {"name": "Dr. Stacy Rush", "seat": "Central District"},
                {"name": "Joe Richardson", "seat": "North District"},
                {"name": "Shannon Powell", "seat": "South District"},
                {"name": "Ceaser Perkins", "seat": "West District"}
            ], "notes": "Elected by district. Nonpartisan."},
        {"name": "New Kent County", "type": "county", "school_division": "New Kent County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Ron Vaught", "vice_chair": "Heather Mae Donbrosky",
         "members": [
                {"name": "Jessica Stewart", "seat": "District 1"},
                {"name": "Helena Cunha", "seat": "District 2"},
                {"name": "Heather Mae Donbrosky", "seat": "District 3", "role": "Vice Chair"},
                {"name": "Ron Vaught", "seat": "District 4", "role": "Chair"},
                {"name": "Gregory B. Reimer", "seat": "District 5"}
            ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Northampton County", "type": "county", "school_division": "Northampton County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Ron Vaught", "vice_chair": None,
         "members": [
                {"name": "Liz Jones", "seat": "District 1"},
                {"name": "Wayne Bell Jr.", "seat": "District 2"},
                {"name": "Betty Borden", "seat": "District 3"},
                {"name": "Jo Ann Pennington-Molera", "seat": "District 4"},
                {"name": "Ian Brenson", "seat": "District 5"},
                {"name": "Joseph E. Andrews", "seat": "At-Large"},
                {"name": "Jill Bieri", "seat": "At-Large"}
            ], "notes": "Eastern Shore county. Elected by district. Nonpartisan."},
        {"name": "Northumberland County", "type": "county", "school_division": "Northumberland County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Betty Christopher", "vice_chair": "Dana O'Bier",
         "members": [
                {"name": "Dana O'Bier", "seat": "District 1", "role": "Vice Chair"},
                {"name": "Dr. Cheryl Davis", "seat": "District 2"},
                {"name": "Denise Mazyck", "seat": "District 3"},
                {"name": "Betty Christopher", "seat": "District 4", "role": "Chair"},
                {"name": "Dr. Dave Curran", "seat": "District 5"}
            ], "notes": "Elected by district. Voters rejected Nov 2025 referendum to switch to appointed board (62% no). Nonpartisan."},
        {"name": "Nottoway County", "type": "county", "school_division": "Nottoway County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Shelli Hinton", "vice_chair": "James Higgins",
         "members": [
                {"name": "William Outlaw", "seat": "District 1"},
                {"name": "James Higgins", "seat": "District 2", "role": "Vice Chair"},
                {"name": "Damien M. Rowe", "seat": "District 3"},
                {"name": "James Fowlkes III", "seat": "District 4"},
                {"name": "Shelli Hinton", "seat": "District 5", "role": "Chair"}
            ], "notes": "Elected by district. Nonpartisan."}
    ]


def build_counties_or():
    """Counties O-R: Orange through Russell (15 counties)."""
    return [
        {"name": "Orange County", "type": "county", "school_division": "Orange County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "R. Darlene Dawson", "vice_chair": "Jack L. Rickett Jr.",
         "members": [
             {"name": "Rod C. Hawkins", "seat": "District 1", "first_elected": 2025},
             {"name": "R. Darlene Dawson", "seat": "District 2", "role": "Chair"},
             {"name": "Jack L. Rickett Jr.", "seat": "District 3", "role": "Vice Chair"},
             {"name": "A. Tina Whittington", "seat": "District 4", "first_elected": 2025},
             {"name": "Sandy J. Harrington", "seat": "District 5"}
         ], "notes": "Elected by district. Board disaffiliated from VSBA in May 2024."},
        {"name": "Page County", "type": "county", "school_division": "Page County Public Schools", "shared_with": None, "total_seats": 6, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Megan Gordon", "vice_chair": "Jackie Sullivan-Smoot",
         "members": [
             {"name": "Megan Gordon", "seat": "At-Large Chairman", "role": "Chair"},
             {"name": "Taylor Alger", "seat": "District 1", "notes": "Appointed to fill vacancy"},
             {"name": "Michael Overfelt", "seat": "District 2"},
             {"name": "Renee Bryant", "seat": "District 3"},
             {"name": "Duane Painter", "seat": "District 4"},
             {"name": "Jackie Sullivan-Smoot", "seat": "District 5", "role": "Vice Chair"}
         ], "notes": "5 district + 1 at-large chairman elected countywide."},
        {"name": "Patrick County", "type": "county", "school_division": "Patrick County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Amy E. Walker", "vice_chair": "Shannon R. Harrell",
         "members": [
             {"name": "Amy E. Walker", "seat": "Mayo River District", "role": "Chair"},
             {"name": "Shannon R. Harrell", "seat": "Blue Ridge District", "role": "Vice Chair"},
             {"name": "Lester G. Harrell", "seat": "Peters Creek District"},
             {"name": "Robert S. Martin", "seat": "Dan River District"},
             {"name": "Walter L. Scott", "seat": "Smith River District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Pittsylvania County", "type": "county", "school_division": "Pittsylvania County Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Mark R. Shields", "vice_chair": "Calvin D. Doss",
         "members": [
             {"name": "Mark R. Shields", "seat": "Chatham-Blairs District", "role": "Chair"},
             {"name": "Calvin D. Doss", "seat": "Callands-Gretna District", "role": "Vice Chair"},
             {"name": "Willie T. Fitzgerald", "seat": "Banister District"},
             {"name": "Kelly H. Merricks", "seat": "Dan River District"},
             {"name": "George V. Henderson", "seat": "Tunstall District"},
             {"name": "Don C. Moon", "seat": "Staunton River District"},
             {"name": "Kevin W. Mills", "seat": "Westover District"}
         ], "notes": "Elected by district. Staggered biennially."},
        {"name": "Powhatan County", "type": "county", "school_division": "Powhatan County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Susan Smith", "vice_chair": "Jeanne Wade",
         "members": [
             {"name": "Vicki R. Hurt", "seat": "District 1"},
             {"name": "Susan Smith", "seat": "District 2", "role": "Chair"},
             {"name": "Jeanne Wade", "seat": "District 3", "role": "Vice Chair"},
             {"name": "Dr. James Taylor", "seat": "District 4"},
             {"name": "Michele Ward", "seat": "District 5"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Prince Edward County", "type": "county", "school_division": "Prince Edward County Public Schools", "shared_with": None, "total_seats": 8, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Lucy B. Carson", "vice_chair": "Susan Kimbrough",
         "members": [
             {"name": "Harvey Tackett", "seat": "District 1"},
             {"name": "Doug S. Farley", "seat": "District 2"},
             {"name": "Timothy W. Corbett Sr., M.D.", "seat": "District 3"},
             {"name": "Dr. James A. Arieti", "seat": "District 4"},
             {"name": "Lucy B. Carson", "seat": "District 5", "role": "Chair"},
             {"name": "Robyn Simpson", "seat": "District 6"},
             {"name": "Susan Kimbrough", "seat": "District 7", "role": "Vice Chair"},
             {"name": "Cainan Townsend", "seat": "District 8"}
         ], "notes": "8 members. Historic site of Massive Resistance school closures (1959-1964)."},
        {"name": "Prince George County", "type": "county", "school_division": "Prince George County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Jill A. Andrews", "vice_chair": "Robert E.L. Eley III",
         "members": [
             {"name": "Michelle Crist", "seat": "District 1"},
             {"name": "Robert E.L. Eley III", "seat": "District 1", "role": "Vice Chair"},
             {"name": "Jill A. Andrews", "seat": "District 2", "role": "Chair"},
             {"name": "Sherry Taylor", "seat": "District 2"},
             {"name": "Jessica Vlkojan", "seat": "District 2", "first_elected": 2025}
         ], "notes": "Only 2 election districts with multiple members each."},
        {"name": "Prince William County", "type": "county", "school_division": "Prince William County Public Schools", "shared_with": None, "total_seats": 8, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Babur B. Lateef, M.D.", "vice_chair": "Richard M. Jessie Jr.",
         "members": [
             {"name": "Babur B. Lateef, M.D.", "seat": "At-Large Chairman", "role": "Chair"},
             {"name": "Richard M. Jessie Jr.", "seat": "Occoquan District", "role": "Vice Chair"},
             {"name": "Tracy LaMar Blake", "seat": "Neabsco District"},
             {"name": "Erica C. Tredinnick", "seat": "Brentsville District"},
             {"name": "Jennifer T. Wall", "seat": "Gainesville District"},
             {"name": "Lisa A. Zargarpur", "seat": "Coles District"},
             {"name": "Justin David Wilk", "seat": "Potomac District"},
             {"name": "Loree Y. Williams", "seat": "Woodbridge District"}
         ], "notes": "7 district + 1 at-large chairman. ~90,000+ students."},
        {"name": "Pulaski County", "type": "county", "school_division": "Pulaski County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Josh Taylor", "vice_chair": "Gina Paine",
         "members": [
             {"name": "Josh Taylor", "seat": "Massie District", "role": "Chair"},
             {"name": "Gina Paine", "seat": "Ingles District", "role": "Vice Chair"},
             {"name": "Sabrina Smith Cox", "seat": "Robinson District"},
             {"name": "Jacob W. Price", "seat": "Cloyd District"},
             {"name": "Billy Williams", "seat": "Draper District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Rappahannock County", "type": "county", "school_division": "Rappahannock County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "John Wesley Mills", "vice_chair": "Rachel Bynum",
         "members": [
             {"name": "John Wesley Mills", "seat": "Jackson District", "role": "Chair"},
             {"name": "Rachel Bynum", "seat": "Piedmont District", "role": "Vice Chair"},
             {"name": "Chris Ubben", "seat": "Wakefield District"},
             {"name": "Melissa McCool", "seat": "Hampton District"},
             {"name": "Lynnie Genho", "seat": "Stonewall-Hawthorne District"}
         ], "notes": "Changed from appointed to elected via 1992 referendum."},
        {"name": "Richmond County", "type": "county", "school_division": "Richmond County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Vivian G. Wood", "vice_chair": "Kathleen F. Beane",
         "members": [
             {"name": "Vivian G. Wood", "seat": "District 1", "role": "Chair"},
             {"name": "Frank A. Johnson Jr.", "seat": "District 2"},
             {"name": "Patricia P. Pugh", "seat": "District 3"},
             {"name": "Kathleen F. Beane", "seat": "District 4", "role": "Vice Chair"},
             {"name": "Shawn M. France", "seat": "District 5"}
         ], "notes": "2025 VSBA School Board of the Year. Not Richmond City."},
        {"name": "Roanoke County", "type": "county", "school_division": "Roanoke County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Shelley W.H. Clemons", "vice_chair": "Brent T. Hudson",
         "members": [
             {"name": "Shelley W.H. Clemons", "seat": "Cave Spring District", "role": "Chair"},
             {"name": "Brent T. Hudson", "seat": "Catawba District", "role": "Vice Chair"},
             {"name": "Tim D. Greenway", "seat": "Vinton District"},
             {"name": "David M. Linden", "seat": "Hollins District"},
             {"name": "Dr. Ryan M. White", "seat": "Windsor Hills District"}
         ], "notes": "Elected by district. Nonpartisan."},
        {"name": "Rockbridge County", "type": "county", "school_division": "Rockbridge County Public Schools", "shared_with": "Lexington (shared high school)", "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Kathy Burant", "vice_chair": "Neil Whitmore",
         "members": [
             {"name": "Kathy Burant", "seat": "Natural Bridge District", "role": "Chair"},
             {"name": "Neil Whitmore", "seat": "Walkers Creek District", "role": "Vice Chair"},
             {"name": "Catie Brown", "seat": "Kerrs Creek District"},
             {"name": "Corey Berkstresser", "seat": "South River District"},
             {"name": "Lenna P. Ojure", "seat": "Buffalo District"}
         ], "notes": "Separate from Lexington City Schools but shares Rockbridge County HS for grades 9-12."},
        {"name": "Rockingham County", "type": "county", "school_division": "Rockingham County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Sara Horst", "vice_chair": "Ashley Burgoyne",
         "members": [
             {"name": "Jacqueline Lohr", "seat": "District 1", "first_elected": 2025},
             {"name": "Ashley Burgoyne", "seat": "District 2", "role": "Vice Chair"},
             {"name": "Hilary Irons", "seat": "District 3", "first_elected": 2025},
             {"name": "Sara Horst", "seat": "District 4", "role": "Chair"},
             {"name": "Hollie Cave", "seat": "District 5"}
         ], "notes": "Elected by district. Board left VSBA in 2024."},
        {"name": "Russell County", "type": "county", "school_division": "Russell County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Cynthia Compton", "vice_chair": "Christy Perkins",
         "members": [
             {"name": "Cynthia K. Compton", "seat": "At-Large", "role": "Chair"},
             {"name": "Christy D. Perkins", "seat": "Swords Creek/Drill/Honaker", "role": "Vice Chair"},
             {"name": "Tim W. Ball", "seat": "East Lebanon/Elk Garden"},
             {"name": "Jonathan D. Eaton", "seat": "Cleveland/Cooks Mill"},
             {"name": "Linda Taylor Garrett", "seat": "West Lebanon"},
             {"name": "Robert H. Gibson", "seat": "South Castlewood/Copper Creek"},
             {"name": "Eric Kip Parsons", "seat": "North Castlewood/Dante"}
         ], "notes": "6 district + 1 at-large."}
    ]


def build_counties_sy():
    """Counties S-Y: Scott through York (15 counties)."""
    return [
        {"name": "Scott County", "type": "county", "school_division": "Scott County Public Schools", "shared_with": None, "total_seats": 6, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "David M. Templeton", "vice_chair": "L. Stephen Sallee Jr.",
         "members": [
                {"name": "David M. Templeton", "seat": "District 1", "role": "Chair"},
                {"name": "L. Stephen Sallee Jr.", "seat": "District 2", "role": "Vice Chair"},
                {"name": "Daniel Meade", "seat": "District 3"},
                {"name": "William Houseright", "seat": "District 4"},
                {"name": "Patricia Edwards", "seat": "District 5"},
                {"name": "Robin Hood", "seat": "District 6"}
            ], "notes": "Elected by district."},
        {"name": "Shenandoah County", "type": "county", "school_division": "Shenandoah County Public Schools", "shared_with": None, "total_seats": 6, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "David M. Templeton", "vice_chair": "Whitney L. Pence",
         "members": [
                {"name": "Lewis Michael Scheibe II", "seat": "District 1", "term_expires": 2029},
                {"name": "Thomas A. B. Streett", "seat": "District 2", "term_expires": 2027},
                {"name": "Gloria E. Carlineo", "seat": "District 3", "term_expires": 2027},
                {"name": "Whitney L. Pence", "seat": "District 4", "role": "Vice Chair", "term_expires": 2029},
                {"name": "Larry E. Vance", "seat": "District 5", "role": "Chair", "term_expires": 2029},
                {"name": "Michael D. Rickard", "seat": "District 6"}
            ], "notes": "Elected by district."},
        {"name": "Smyth County", "type": "county", "school_division": "Smyth County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Larry E. Vance", "vice_chair": "Dr. Paul L. Grinstead",
         "members": [
                {"name": "Susan B. Williams", "seat": "Atkins District", "role": "Chair", "term_expires": 2027},
                {"name": "Benjamen L. Adams", "seat": "Chilhowie District", "term_expires": 2029},
                {"name": "Charles Buchanan Jr.", "seat": "North Fork District", "term_expires": 2027},
                {"name": "Lynn M. White", "seat": "Park District", "term_expires": 2027},
                {"name": "Dr. Paul L. Grinstead", "seat": "Royal Oak District", "role": "Vice Chair", "term_expires": 2029},
                {"name": "Sue D. Tilson", "seat": "Rye Valley District", "term_expires": 2027},
                {"name": "Joseph D. Johnson", "seat": "Saltville District", "term_expires": 2029}
            ], "notes": "Elected by district."},
        {"name": "Southampton County", "type": "county", "school_division": "Southampton County Public Schools", "shared_with": None, "total_seats": 9, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Brandon Rodgers", "vice_chair": "Dr. Jennifer Tindle",
         "members": [
                {"name": "Brandon Rodgers", "seat": "District seat", "role": "Chair"},
                {"name": "Dr. Jennifer Tindle", "seat": "At-Large", "role": "Vice Chair"},
                {"name": "Dr. Deborah Goodwyn", "seat": "District seat"},
                {"name": "Michael T. Grizzard", "seat": "District seat"},
                {"name": "Cassandra Hobbs", "seat": "District seat"},
                {"name": "Natalie Dever King", "seat": "District seat"},
                {"name": "Orris Lane", "seat": "District seat"},
                {"name": "Christopher Smith Sr.", "seat": "District seat"},
                {"name": "Jayson C. Williams", "seat": "At-Large"}
            ], "notes": "5 district + 4 at-large. Transitioned from appointed to elected 2022 (80.2% yes). Phased transition ongoing."},
        {"name": "Spotsylvania County", "type": "county", "school_division": "Spotsylvania County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": None, "vice_chair": None,
         "members": [
                {"name": "Jennifer Craig-Ford", "seat": "Battlefield District"},
                {"name": "Lawrence DiBella", "seat": "Berkeley District"},
                {"name": "Belen Rodas", "seat": "Chancellor District"},
                {"name": "Carol Medawar", "seat": "Courtland District"},
                {"name": "Rich Lieberman", "seat": "Lee Hill District"},
                {"name": "Megan Jackson", "seat": "Livingston District"},
                {"name": "Lorita Daniels", "seat": "Salem District"}
            ], "notes": "Elected by district."},
        {"name": "Stafford County", "type": "county", "school_division": "Stafford County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Maureen Siegmund", "vice_chair": "Maya Guy",
         "members": [
                {"name": "Maya Guy", "seat": "Aquia District", "role": "Vice Chair"},
                {"name": "Dr. Sarah Chase", "seat": "Falmouth District"},
                {"name": "Susan Randall", "seat": "George Washington District"},
                {"name": "Maureen Siegmund", "seat": "Garrisonville District", "role": "Chair"},
                {"name": "Dr. Elizabeth Warner", "seat": "Griffis-Widewater District"},
                {"name": "Alyssa Halstead", "seat": "Hartwood District"},
                {"name": "Patricia Healy", "seat": "Rock Hill District"}
            ], "notes": "Elected by district."},
        {"name": "Surry County", "type": "county", "school_division": "Surry County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Roxanne Marr-Shears", "vice_chair": None,
         "members": [
                {"name": "Roxanne Marr-Shears", "seat": "District seat", "role": "Chair"},
                {"name": "Sophenia Pierce", "seat": "District seat"},
                {"name": "Faye Perkins", "seat": "District seat"},
                {"name": "Valencia Jones Williams", "seat": "District seat"},
                {"name": "Anthony Washington", "seat": "Claremont District"}
            ], "notes": "Elected by district."},
        {"name": "Sussex County", "type": "county", "school_division": "Sussex County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Roxanne Marr-Shears", "vice_chair": None,
         "members": [
                {"name": "Laurie S. Latham", "seat": "Blackwater District"},
                {"name": "Jeffery L. Gary", "seat": "Courthouse District"},
                {"name": "Roslyn C. Tyler", "seat": "Henry District"},
                {"name": "Linda J. Skipper", "seat": "Stony Creek District"},
                {"name": "Katrina L. Faltz", "seat": "Wakefield District"},
                {"name": "Doris C. Hamlin", "seat": "Waverly District"},
                {"name": "M. E. Morris Jr.", "seat": "Yale District"}
            ], "notes": "Elected by district."},
        {"name": "Tazewell County", "type": "county", "school_division": "Tazewell County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Irene Mullins", "vice_chair": "Erik Robinson",
         "members": [
                {"name": "Irene Mullins", "seat": "District seat", "role": "Chair"},
                {"name": "Erik Robinson", "seat": "District seat", "role": "Vice Chair"},
                {"name": "Chris Moir", "seat": "District seat"},
                {"name": "Donna Whittington", "seat": "District seat"},
                {"name": "David Woodard", "seat": "District seat"}
            ], "notes": "Elected by district."},
        {"name": "Warren County", "type": "county", "school_division": "Warren County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Dr. Kristen Pence", "vice_chair": "Tom McFadden Jr.",
         "members": [
                {"name": "Dr. Kristen Pence", "seat": "South River District", "role": "Chair"},
                {"name": "Tom McFadden Jr.", "seat": "Shenandoah District", "role": "Vice Chair"},
                {"name": "Melanie Salins", "seat": "North River District"},
                {"name": "Sara Jones", "seat": "Happy Creek District"},
                {"name": "George Cline Jr.", "seat": "Fork District"}
            ], "notes": "Elected by district."},
        {"name": "Washington County", "type": "county", "school_division": "Washington County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": None, "vice_chair": None,
         "members": [
                {"name": "Sandy Frederick", "seat": "District seat"},
                {"name": "Jenny Nichols", "seat": "Wilson District"},
                {"name": "Crystal Rasnake", "seat": "District seat"},
                {"name": "Debbie Anderson", "seat": "District seat"},
                {"name": "Andy Puckett", "seat": "District seat"},
                {"name": "Adam Wilson", "seat": "District seat"},
                {"name": "Sanders Henderson", "seat": "District seat"}
            ], "notes": "Elected by district."},
        {"name": "Westmoreland County", "type": "county", "school_division": "Westmoreland County Public Schools", "shared_with": None, "total_seats": 5, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Ralph Fallin", "vice_chair": "Rosemary Mahan",
         "members": [
                {"name": "Rebecca Minor", "seat": "District 1"},
                {"name": "Rosemary Mahan", "seat": "District 2", "role": "Vice Chair"},
                {"name": "Amy Richards", "seat": "District 3"},
                {"name": "Dr. Daniel Wallace", "seat": "District 4"},
                {"name": "Ralph Fallin", "seat": "At-Large", "role": "Chair"}
            ], "notes": "4 district + 1 at-large."},
        {"name": "Wise County", "type": "county", "school_division": "Wise County Public Schools", "shared_with": None, "total_seats": 8, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Ralph Fallin", "vice_chair": "Rosemary Mahan",
         "members": [
                {"name": "Larry Greear", "seat": "District seat", "role": "Chair"},
                {"name": "Vicki Williams", "seat": "District seat"},
                {"name": "Sandra Adkins", "seat": "District seat"},
                {"name": "Justin Bevins", "seat": "District seat"},
                {"name": "Mary Dora Smith", "seat": "District seat"},
                {"name": "Angela Owens", "seat": "District seat"},
                {"name": "Martha Jett", "seat": "District seat"},
                {"name": "Stephanie Kern", "seat": "District seat"}
            ], "notes": "8 members (2 per magisterial district, 4 districts)."},
        {"name": "Wythe County", "type": "county", "school_division": "Wythe County Public Schools", "shared_with": None, "total_seats": 7, "selection_method": "elected", "election_type": "mixed", "term_years": 4,
         "chair": "Peggy A. Wagy", "vice_chair": "Chalmer L. Frye",
         "members": [
                {"name": "Rusty S. Rhea", "seat": "Blacklick District"},
                {"name": "Don L. Goode", "seat": "West Wytheville District"},
                {"name": "Peggy A. Wagy", "seat": "East Wytheville District", "role": "Chair"},
                {"name": "Hillary R. Billings", "seat": "Fort Chiswell District"},
                {"name": "Pamela S. Blair", "seat": "Lead Mines District"},
                {"name": "Chalmer L. Frye", "seat": "Speedwell District", "role": "Vice Chair"},
                {"name": "Julia A. Tomiak", "seat": "At-Large"}
            ], "notes": "6 district + 1 at-large."},
        {"name": "York County", "type": "county", "school_division": "York County School Division", "shared_with": "Poquoson (service area)", "total_seats": 5, "selection_method": "elected", "election_type": "by_district", "term_years": 4,
         "chair": "Zoran Pajevic", "vice_chair": "James E. Richardson",
         "members": [
                {"name": "Mark J. Shafer", "seat": "District 1"},
                {"name": "Zoran Pajevic", "seat": "District 2", "role": "Chair"},
                {"name": "Kimberly S. Goodwin", "seat": "District 3"},
                {"name": "James E. Richardson", "seat": "District 4", "role": "Vice Chair"},
                {"name": "Lynda J. Fairman", "seat": "District 5"}
            ], "notes": "Serves York County and Poquoson students. Poquoson has its own separate school board."}
    ]


def main():
    """Combine all school board data and write JSON."""
    all_localities = (
        build_cities_af() + build_cities_gn() + build_cities_pw() +
        build_counties_ac() + build_counties_dh() + build_counties_in() +
        build_counties_or() + build_counties_sy()
    )

    total_seats = sum(loc["total_seats"] for loc in all_localities)
    total_members = sum(len(loc["members"]) for loc in all_localities)
    cities = [loc for loc in all_localities if loc["type"] == "city"]
    counties = [loc for loc in all_localities if loc["type"] == "county"]
    elected = [loc for loc in all_localities if loc["selection_method"] == "elected"]
    appointed = [loc for loc in all_localities if loc["selection_method"] == "appointed"]
    hybrid = [loc for loc in all_localities if loc["selection_method"] == "hybrid"]
    shared = [loc for loc in all_localities if loc.get("shared_with")]

    output = {
        "schema": "wecanvote-school-boards-v1",
        "generated": datetime.now().strftime("%Y-%m-%d"),
        "state": "Virginia",
        "description": "School board members for all 133 Virginia localities",
        "notes": [
            "Virginia school board elections are nonpartisan by state law (Code of Virginia 22.1-57.3)",
            "Most boards transitioned from appointed to elected after 1992 constitutional amendment",
            "Members listed as 'Member N' have confirmed seats but individual names require additional verification"
        ],
        "summary": {
            "total_localities": len(all_localities),
            "total_cities": len(cities),
            "total_counties": len(counties),
            "total_seats": total_seats,
            "total_members_listed": total_members,
            "selection_methods": {"elected": len(elected), "appointed": len(appointed), "hybrid": len(hybrid)},
            "appointed_localities": [loc["name"] for loc in appointed],
            "hybrid_localities": [loc["name"] for loc in hybrid],
            "shared_divisions": [{"locality": loc["name"], "shared_with": loc["shared_with"]} for loc in shared],
            "seat_range": {
                "smallest": min(loc["total_seats"] for loc in all_localities),
                "largest": max(loc["total_seats"] for loc in all_localities),
                "smallest_locality": min(all_localities, key=lambda x: x["total_seats"])["name"],
                "largest_locality": max(all_localities, key=lambda x: x["total_seats"])["name"]
            }
        },
        "localities": all_localities
    }

    names = [loc["name"] for loc in all_localities]
    assert len(names) == len(set(names)), f"Duplicate names: {len(names)} vs {len(set(names))} unique"
    print(f"[OK] {len(all_localities)} localities ({len(cities)} cities + {len(counties)} counties)")
    print(f"[OK] {total_seats} total seats, {total_members} members listed")
    print(f"[OK] Selection: {len(elected)} elected, {len(appointed)} appointed, {len(hybrid)} hybrid")
    print(f"[OK] Appointed: {', '.join(loc['name'] for loc in appointed)}")
    print(f"[OK] Shared divisions: {len(shared)}")

    outpath = str(ROOT / "virginia-school-boards.json")
    with open(outpath, "w") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print(f"\n[DONE] Wrote {outpath}")


if __name__ == "__main__":
    main()
