#!/usr/bin/env python3
"""Build virginia-local-constitutional-officers.json from compiled research data."""
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

def build():
    data = {
        "schema": "wecanvote-virginia-local-constitutional-officers-v1",
        "generated": "2026-11-11",
        "state": "Virginia",
        "description": "Constitutional officers for all 133 Virginia localities (95 counties + 38 independent cities)",
        "notes": {
            "officer_types": [
                "Commonwealth's Attorney",
                "Sheriff",
                "Commissioner of the Revenue",
                "Treasurer",
                "Clerk of the Circuit Court"
            ],
            "election_cycle": "Constitutional officers serve 4-year terms (last general election Nov 2023, next Nov 2027). Clerks of Circuit Court serve 8-year terms (last elected Nov 2023, next Nov 2031).",
            "party_codes": {
                "D": "Democrat",
                "R": "Republican",
                "I": "Independent",
                "N/A": "Position abolished or not elected",
                "NC": "Not confirmed - party affiliation not found in public records"
            },
            "abolished_positions": "Some localities operating under alternate government forms have abolished Commissioner of Revenue and/or Treasurer positions. Functions are handled by appointed staff.",
            "shared_officers": "Some smaller independent cities share constitutional officers with adjacent counties."
        },
        "summary": {
            "total_localities": 133,
            "counties": 95,
            "independent_cities": 38,
            "theoretical_positions": 665,
            "positions_abolished": 10,
            "active_positions": 655,
            "localities_with_abolished_positions": [
                {"name": "Albemarle County", "abolished": ["Commissioner of the Revenue", "Treasurer"]},
                {"name": "Fairfax County", "abolished": ["Commissioner of the Revenue", "Treasurer"]},
                {"name": "Henrico County", "abolished": ["Commissioner of the Revenue", "Treasurer"]},
                {"name": "Prince William County", "abolished": ["Commissioner of the Revenue", "Treasurer"]},
                {"name": "Alexandria (City)", "abolished": ["Commissioner of the Revenue", "Treasurer"]},
                {"name": "Richmond (City)", "abolished": ["Commissioner of the Revenue"]}
            ],
            "shared_officer_arrangements": [
                {"cities": ["Covington"], "county": "Alleghany County", "shared": ["Commonwealth's Attorney", "Sheriff", "Clerk of the Circuit Court"]},
                {"cities": ["Emporia"], "county": "Greensville County", "shared": ["Commonwealth's Attorney", "Sheriff", "Clerk of the Circuit Court"]},
                {"cities": ["Fairfax City"], "county": "Fairfax County", "shared": ["Commonwealth's Attorney", "Sheriff", "Clerk of the Circuit Court"]},
                {"cities": ["Falls Church"], "county": "Arlington County", "shared": ["Commonwealth's Attorney", "Clerk of the Circuit Court"]},
                {"cities": ["Franklin"], "county": "Southampton County", "shared": ["Commonwealth's Attorney", "Sheriff", "Clerk of the Circuit Court"]},
                {"cities": ["Galax"], "county": "Grayson County", "shared": ["Commonwealth's Attorney", "Sheriff", "Treasurer"]},
                {"cities": ["Harrisonburg"], "county": "Rockingham County", "shared": ["Clerk of the Circuit Court"]},
                {"cities": ["Lexington"], "county": "Rockbridge County", "shared": ["Commonwealth's Attorney", "Sheriff", "Clerk of the Circuit Court"]},
                {"cities": ["Manassas", "Manassas Park"], "county": "Prince William County", "shared": ["Commonwealth's Attorney", "Sheriff", "Clerk of the Circuit Court"]},
                {"cities": ["Norton"], "county": "Wise County", "shared": ["Commonwealth's Attorney", "Clerk of the Circuit Court"]},
                {"cities": ["Poquoson"], "county": "York County", "shared": ["Commonwealth's Attorney", "Sheriff", "Clerk of the Circuit Court"]},
                {"cities": ["Salem"], "county": "Roanoke County", "shared": ["Clerk of the Circuit Court"]},
                {"cities": ["Williamsburg"], "county": "James City County", "shared": ["Commonwealth's Attorney", "Sheriff", "Treasurer", "Clerk of the Circuit Court"]}
            ]
        },
        "localities": []
    }

    # Helper to build officer dict
    def off(office, name, party, notes=None):
        o = {"office": office, "name": name, "party": party}
        if notes:
            o["notes"] = notes
        return o

    def abolished(office, notes=None):
        return {"office": office, "name": None, "party": "N/A", "status": "abolished", "notes": notes or "Position abolished; functions handled by appointed staff"}

    def locality(name, ltype, officers, notes=None):
        l = {"name": name, "type": ltype, "officers": officers}
        if notes:
            l["notes"] = notes
        return l

    locs = data["localities"]

    # ===== INDEPENDENT CITIES (38) =====

    locs.append(locality("Alexandria", "independent_city", [
        off("Commonwealth's Attorney", "Bryan L. Porter", "D"),
        off("Sheriff", "Sean Casey", "D"),
        abolished("Commissioner of the Revenue", "Abolished by charter 1974; functions handled by Director of Finance"),
        abolished("Treasurer", "Abolished by charter 1974; functions handled by Director of Finance"),
        off("Clerk of the Circuit Court", "J. Greg Parks", "D")
    ]))

    locs.append(locality("Bristol", "independent_city", [
        off("Commonwealth's Attorney", "Jerry Allen Wolfe", "R"),
        off("Sheriff", "R. Tyrone Foster", "I"),
        off("Commissioner of the Revenue", "Cloe-Eva Barker", "D"),
        off("Treasurer", "Angelia 'Angel' Britt", "R"),
        off("Clerk of the Circuit Court", "Kelly L. Flannagan", "NC")
    ]))

    locs.append(locality("Buena Vista", "independent_city", [
        off("Commonwealth's Attorney", "Joshua Elrod", "NC"),
        off("Sheriff", "Randy Hamilton", "NC"),
        off("Commissioner of the Revenue", "Ashton C. Beverley", "NC"),
        off("Treasurer", "Amarilis 'Amy' Hudson", "NC"),
        off("Clerk of the Circuit Court", "Christopher W. Coleman", "NC")
    ]))

    locs.append(locality("Charlottesville", "independent_city", [
        off("Commonwealth's Attorney", "Joseph D. Platania", "D"),
        off("Sheriff", "James E. Brown III", "D"),
        off("Commissioner of the Revenue", "Todd D. Divers", "D"),
        off("Treasurer", "Jason A. Vandever", "D"),
        off("Clerk of the Circuit Court", "Llezelle Agustin Dugger", "NC")
    ]))

    locs.append(locality("Chesapeake", "independent_city", [
        off("Commonwealth's Attorney", "Matthew Hamel", "R"),
        off("Sheriff", "Wallace Chadwick III", "R", "Elected Nov 2025, succeeding Dave Rosado"),
        off("Commissioner of the Revenue", "Victoria Proffitt", "R"),
        off("Treasurer", "Corrie Kring", "D"),
        off("Clerk of the Circuit Court", "Alan P. Krasnoff", "NC")
    ]))

    locs.append(locality("Colonial Heights", "independent_city", [
        off("Commonwealth's Attorney", "A. Gray Collins III", "R"),
        off("Sheriff", "Todd B. Wilson", "I"),
        off("Commissioner of the Revenue", "Bill Feasenmyer Jr.", "NC", "Re-elected 2025"),
        off("Treasurer", "Teresa H. Cherry", "NC"),
        off("Clerk of the Circuit Court", "Stacy L. Stafford", "NC")
    ]))

    locs.append(locality("Covington", "independent_city", [
        off("Commonwealth's Attorney", "Ann Gardner", "NC", "Shared with Alleghany County"),
        off("Sheriff", "Kyle Matt Moore", "NC", "Shared with Alleghany County"),
        off("Commissioner of the Revenue", "Crystal Hoke", "NC", "Sworn in Dec 2025"),
        off("Treasurer", "Gisela Roldan", "NC", "Sworn in 2025"),
        off("Clerk of the Circuit Court", "Debra N. Byer", "NC", "Shared with Alleghany County")
    ]))

    locs.append(locality("Danville", "independent_city", [
        off("Commonwealth's Attorney", "Michael J. Newman", "NC"),
        off("Sheriff", "Michael S. Mondul", "NC"),
        off("Commissioner of the Revenue", "Jack Thomson III", "NC", "Sworn in 2026"),
        off("Treasurer", "Sheila Williamson-Branch", "NC"),
        off("Clerk of the Circuit Court", "Gerald A. Gibson", "NC")
    ]))

    locs.append(locality("Emporia", "independent_city", [
        off("Commonwealth's Attorney", "Phillip J. Nichols Jr.", "NC", "Shared with Greensville County"),
        off("Sheriff", "William T. 'Tim' Jarratt Jr.", "NC", "Shared with Greensville County"),
        off("Commissioner of the Revenue", "Joyce Prince", "NC"),
        off("Treasurer", "Karen Taylor", "NC"),
        off("Clerk of the Circuit Court", "Linda B. Edwards", "NC", "Shared with Greensville County")
    ]))

    locs.append(locality("Fairfax City", "independent_city", [
        off("Commonwealth's Attorney", "Steve T. Descano", "D", "Shared with Fairfax County"),
        off("Sheriff", "Stacey Kincaid", "D", "Shared with Fairfax County"),
        off("Commissioner of the Revenue", "William Page Johnson II", "NC"),
        off("Treasurer", "Tom Scibilia", "NC"),
        off("Clerk of the Circuit Court", "Christopher J. Falcon", "NC", "Shared with Fairfax County")
    ]))

    locs.append(locality("Falls Church", "independent_city", [
        off("Commonwealth's Attorney", "Parisa Dehghani-Tafti", "D", "Shared with Arlington County"),
        off("Sheriff", "Metin 'Matt' Cay", "D"),
        off("Commissioner of the Revenue", "Tom Clinton", "NC"),
        off("Treasurer", "Jody Acosta", "NC"),
        off("Clerk of the Circuit Court", "Paul Ferguson", "NC", "Shared with Arlington County")
    ]))

    locs.append(locality("Franklin", "independent_city", [
        off("Commonwealth's Attorney", "Eric A. Cooke", "NC", "Shared with Southampton County"),
        off("Sheriff", "Josh A. Wyche Sr.", "NC", "Shared with Southampton County"),
        off("Commissioner of the Revenue", "Selenia Boone", "NC"),
        off("Treasurer", "Dinah Babb", "NC"),
        off("Clerk of the Circuit Court", "Rick Francis", "NC", "Shared with Southampton County")
    ]))

    locs.append(locality("Fredericksburg", "independent_city", [
        off("Commonwealth's Attorney", "Elizabeth K. 'Libby' Humphries", "NC"),
        off("Sheriff", "Rashawn D. Cowles", "NC"),
        off("Commissioner of the Revenue", "Tamara Stuart", "NC"),
        off("Treasurer", "Marion Bowman", "NC"),
        off("Clerk of the Circuit Court", "Jeff Small", "NC")
    ]))

    locs.append(locality("Galax", "independent_city", [
        off("Commonwealth's Attorney", "Brandon R. Boyles", "NC", "Shared with Grayson County"),
        off("Sheriff", "Richard A. Vaughan", "NC", "Shared with Grayson County"),
        off("Commissioner of the Revenue", "Rene' H. Funk", "NC"),
        off("Treasurer", "R. Pete Hall Jr.", "NC", "Shared with Grayson County"),
        off("Clerk of the Circuit Court", "Gerald Goad / Susan M. Herrington", "NC", "Depends on property location; shared with Carroll/Grayson Counties")
    ]))

    locs.append(locality("Hampton", "independent_city", [
        off("Commonwealth's Attorney", "Anton A. Bell", "D"),
        off("Sheriff", "Karen E. Bowden", "D"),
        off("Commissioner of the Revenue", "Michael Harris", "D", "Elected 2025"),
        off("Treasurer", "Christine 'Chris' Snead", "D"),
        off("Clerk of the Circuit Court", "Linda Batchelor Smith", "NC")
    ]))

    locs.append(locality("Harrisonburg", "independent_city", [
        off("Commonwealth's Attorney", "Marsha Garst", "R"),
        off("Sheriff", "Bryan Hutcheson", "R"),
        off("Commissioner of the Revenue", "Dan Cullers", "R"),
        off("Treasurer", "L. Todd Garber", "R"),
        off("Clerk of the Circuit Court", "Chaz W. Haywood", "R", "Shared with Rockingham County")
    ]))

    locs.append(locality("Hopewell", "independent_city", [
        off("Commonwealth's Attorney", "Richard K. 'Rick' Newman", "I"),
        off("Sheriff", "Travis L. Stanley", "I"),
        off("Commissioner of the Revenue", "Debra Kloske Reason", "I"),
        off("Treasurer", "Jason A. Yancey", "I", "Elected 2025"),
        off("Clerk of the Circuit Court", "Tamara J. Ward", "NC")
    ]))

    locs.append(locality("Lexington", "independent_city", [
        off("Commonwealth's Attorney", "Jared L. Moon", "R", "Shared with Rockbridge County"),
        off("Sheriff", "Tony A. McFaddin Jr.", "I", "Shared with Rockbridge County"),
        off("Commissioner of the Revenue", "Kelly Glass", "NC"),
        off("Treasurer", "Pat DeLaney", "NC"),
        off("Clerk of the Circuit Court", "Michelle M. Trout", "NC", "Shared with Rockbridge County")
    ]))

    locs.append(locality("Lynchburg", "independent_city", [
        off("Commonwealth's Attorney", "Bethany Harrison", "R"),
        off("Sheriff", "Donald Sloan", "R"),
        off("Commissioner of the Revenue", "Mitchell Nuckles", "R"),
        off("Treasurer", "Brian Triplett", "R", "Elected 2025"),
        off("Clerk of the Circuit Court", "Kenneth T. Swisher", "NC")
    ]))

    locs.append(locality("Manassas", "independent_city", [
        off("Commonwealth's Attorney", "Amy Ashworth", "D", "Shared with Prince William County/Manassas Park"),
        off("Sheriff", "Glendell Hill", "R", "Shared with Prince William County/Manassas Park"),
        off("Commissioner of the Revenue", "Tim Demeria", "D", "Re-elected 2025"),
        off("Treasurer", "Patricia Richie-Folks", "D", "Re-elected 2025"),
        off("Clerk of the Circuit Court", "Jacqueline C. Smith", "D", "Shared with Prince William County/Manassas Park")
    ]))

    locs.append(locality("Manassas Park", "independent_city", [
        off("Commonwealth's Attorney", "Amy Ashworth", "D", "Shared with Prince William County/Manassas"),
        off("Sheriff", "Glendell Hill", "R", "Shared with Prince William County/Manassas"),
        off("Commissioner of the Revenue", "Lucy Pullen", "NC"),
        off("Treasurer", "Donald Shuemaker", "NC"),
        off("Clerk of the Circuit Court", "Jacqueline C. Smith", "D", "Shared with Prince William County/Manassas")
    ]))

    locs.append(locality("Martinsville", "independent_city", [
        off("Commonwealth's Attorney", "Patrick Flinn", "I", "Elected 2025"),
        off("Sheriff", "Michael Law", "NC", "Appointed after Steve Draper deceased Aug 2026"),
        off("Commissioner of the Revenue", "Ruth Easley", "I", "Re-elected 2025"),
        off("Treasurer", "Sheila Clark", "I", "Elected 2025"),
        off("Clerk of the Circuit Court", "Jean P. Nunn", "NC")
    ]))

    locs.append(locality("Newport News", "independent_city", [
        off("Commonwealth's Attorney", "Shannon Jones", "D", "Elected 2025"),
        off("Sheriff", "Gabriel A. 'Gabe' Morgan", "D"),
        off("Commissioner of the Revenue", "Tiffany M. Boyle", "D"),
        off("Treasurer", "Sanu Y. Dieng-Cooper", "D", "Elected 2025"),
        off("Clerk of the Circuit Court", "Angela F. Reason", "NC")
    ]))

    locs.append(locality("Norfolk", "independent_city", [
        off("Commonwealth's Attorney", "Ramin Fatehi", "D"),
        off("Sheriff", "Joseph P. 'Joe' Baron", "D"),
        off("Commissioner of the Revenue", "Blythe A. Scott", "D"),
        off("Treasurer", "Daun Sessoms Hester", "D"),
        off("Clerk of the Circuit Court", "George E. Schaefer III", "D")
    ]))

    locs.append(locality("Norton", "independent_city", [
        off("Commonwealth's Attorney", "Steven Craig Davis", "NC", "Shared with Wise County"),
        off("Sheriff", "Jason F. McConnell", "I"),
        off("Commissioner of the Revenue", "Marcus L. Adkins Jr.", "I", "Elected 2025"),
        off("Treasurer", "Kristy L. Wells", "I"),
        off("Clerk of the Circuit Court", "Dezarah Hall", "NC", "Shared with Wise County")
    ]))

    locs.append(locality("Petersburg", "independent_city", [
        off("Commonwealth's Attorney", "Tiffany Buckner", "D"),
        off("Sheriff", "Vanessa Reese Crawford", "D"),
        off("Commissioner of the Revenue", "Brittany C. Flowers", "D"),
        off("Treasurer", "Paul Z. Mullin Jr.", "D"),
        off("Clerk of the Circuit Court", "Maytee E. Parham", "NC")
    ]))

    locs.append(locality("Poquoson", "independent_city", [
        off("Commonwealth's Attorney", "Krystyn Reid", "R", "Shared with York County"),
        off("Sheriff", "Ron Montgomery", "R", "Shared with York County"),
        off("Commissioner of the Revenue", "Joseph 'Joe' Coccimiglio", "NC"),
        off("Treasurer", "Steven D. Clarke", "NC"),
        off("Clerk of the Circuit Court", "Kristen N. Nelson", "NC", "Shared with York County")
    ]))

    locs.append(locality("Portsmouth", "independent_city", [
        off("Commonwealth's Attorney", "Stephanie N. Morales", "D"),
        off("Sheriff", "Michael A. Moore", "NC"),
        off("Commissioner of the Revenue", "Franklin D. Edmondson", "NC"),
        off("Treasurer", "Paige D. Cherry", "NC"),
        off("Clerk of the Circuit Court", "Cynthia P. Morrison", "I")
    ]))

    locs.append(locality("Radford", "independent_city", [
        off("Commonwealth's Attorney", "Chris Rehak", "R"),
        off("Sheriff", "Mark R. Armentrout", "R"),
        off("Commissioner of the Revenue", "Kelsey Marletta", "D", "Elected 2025"),
        off("Treasurer", "Joy Morrison", "D", "Elected 2025"),
        off("Clerk of the Circuit Court", "Ann Howard", "NC")
    ]))

    locs.append(locality("Richmond City", "independent_city", [
        off("Commonwealth's Attorney", "Colette W. McEachin", "D"),
        off("Sheriff", "Antionette Irving", "D"),
        abolished("Commissioner of the Revenue", "Not elected in Richmond; assessment functions handled by appointed City Assessor"),
        off("Treasurer", "Nichole Armstead", "D"),
        off("Clerk of the Circuit Court", "Edward Jewett", "D")
    ]))

    locs.append(locality("Roanoke City", "independent_city", [
        off("Commonwealth's Attorney", "John M. McNeil Jr.", "NC"),
        off("Sheriff", "Antonio D. Hash", "NC"),
        off("Commissioner of the Revenue", "Ryan S. LaFountain", "NC"),
        off("Treasurer", "Tasha L. Burkett", "NC"),
        off("Clerk of the Circuit Court", "Brenda S. Hamilton", "D")
    ]))

    locs.append(locality("Salem", "independent_city", [
        off("Commonwealth's Attorney", "Matthew J. Pollard", "NC", "Elected 2025"),
        off("Sheriff", "Christopher G. 'Chris' Shelor", "NC", "Elected 2025"),
        off("Commissioner of the Revenue", "Kristie D. Chittum", "NC"),
        off("Treasurer", "Danielle C. Crawford", "NC", "Elected 2025"),
        off("Clerk of the Circuit Court", "W. Michael Galliher", "R", "Shared with Roanoke County")
    ]))

    locs.append(locality("Staunton", "independent_city", [
        off("Commonwealth's Attorney", "John Baber II", "NC", "Elected 2025"),
        off("Sheriff", "Chris M. Hartless", "I"),
        off("Commissioner of the Revenue", "Maggie Ragon", "NC"),
        off("Treasurer", "Richard R. 'Rick' Johnson", "NC"),
        off("Clerk of the Circuit Court", "Staci N. Falls", "NC")
    ]))

    locs.append(locality("Suffolk", "independent_city", [
        off("Commonwealth's Attorney", "Narendra R. Pleas", "D"),
        off("Sheriff", "David D. Miles", "NC"),
        off("Commissioner of the Revenue", "Susan L. Draper", "NC"),
        off("Treasurer", "Andrew Owen", "NC", "Elected 2025"),
        off("Clerk of the Circuit Court", "W. Randolph Carter Jr.", "NC")
    ]))

    locs.append(locality("Virginia Beach", "independent_city", [
        off("Commonwealth's Attorney", "Colin Stolle", "R"),
        off("Sheriff", "Rocky Holcomb", "R"),
        off("Commissioner of the Revenue", "Philip Kellam", "NC"),
        off("Treasurer", "Leigh Henderson", "NC"),
        off("Clerk of the Circuit Court", "Tina Sinnen", "NC")
    ]))

    locs.append(locality("Waynesboro", "independent_city", [
        off("Commonwealth's Attorney", "David L. Ledbetter", "NC"),
        off("Sheriff", "Christopher Johnson Jr.", "NC"),
        off("Commissioner of the Revenue", "Sabrina von Schilling", "NC"),
        off("Treasurer", "Stephanie M. Beverage", "NC"),
        off("Clerk of the Circuit Court", "Nicole A. Briggs", "NC")
    ]))

    locs.append(locality("Williamsburg", "independent_city", [
        off("Commonwealth's Attorney", "Nate Green", "R", "Shared with James City County"),
        off("Sheriff", "David J. Hardin", "R", "Shared with James City County"),
        off("Commissioner of the Revenue", "Cash Arehart", "NC"),
        off("Treasurer", "Jennifer Tomes", "R", "Shared with James City County"),
        off("Clerk of the Circuit Court", "Elizabeth O'Connor", "R", "Shared with James City County")
    ]))

    locs.append(locality("Winchester", "independent_city", [
        off("Commonwealth's Attorney", "Heather D. Hovermale", "NC"),
        off("Sheriff", "William E. Sales Jr.", "NC", "Elected 2025"),
        off("Commissioner of the Revenue", "Ann T. Burkholder", "NC"),
        off("Treasurer", "Gregory E. Price", "NC", "Elected 2025"),
        off("Clerk of the Circuit Court", "William D. Gardner", "NC")
    ]))

    # ===== COUNTIES A-C (25) =====

    locs.append(locality("Accomack County", "county", [
        off("Commonwealth's Attorney", "J. Spencer Morgan III", "I"),
        off("Sheriff", "W. Todd Wessells", "I"),
        off("Commissioner of the Revenue", "Kimberly A. Satterwhite", "I"),
        off("Treasurer", "James A. Lilliston Sr.", "I"),
        off("Clerk of the Circuit Court", "Talia Custis Taylor", "I")
    ]))

    locs.append(locality("Albemarle County", "county", [
        off("Commonwealth's Attorney", "Jim Hingeley", "D"),
        off("Sheriff", "Chan Bryant", "D"),
        abolished("Commissioner of the Revenue", "Abolished under alternate government form; functions handled by Director of Finance"),
        abolished("Treasurer", "Abolished under alternate government form; functions handled by Director of Finance"),
        off("Clerk of the Circuit Court", "Jon R. Zug", "D")
    ]))

    locs.append(locality("Alleghany County", "county", [
        off("Commonwealth's Attorney", "Ann Gardner", "I"),
        off("Sheriff", "Kyle Moore", "I"),
        off("Commissioner of the Revenue", "Sheila K. Selleck", "I"),
        off("Treasurer", "Teresa S. Brown", "I"),
        off("Clerk of the Circuit Court", "Debra N. Byer", "I")
    ]))

    locs.append(locality("Amelia County", "county", [
        off("Commonwealth's Attorney", "Lee R. Harrison", "I"),
        off("Sheriff", "Ricky L. Walker", "I"),
        off("Commissioner of the Revenue", "Laura M. Walsh", "I"),
        off("Treasurer", "Stephanie Gough Coleman", "I"),
        off("Clerk of the Circuit Court", "Marilyn L. Wilson", "I")
    ]))

    locs.append(locality("Amherst County", "county", [
        off("Commonwealth's Attorney", "W. Lyle Carver", "I", "R-endorsed"),
        off("Sheriff", "L.J. 'Jimmy' Ayers III", "I"),
        off("Commissioner of the Revenue", "Jane L. Irby", "I"),
        off("Treasurer", "Joanne A. Carden", "I"),
        off("Clerk of the Circuit Court", "Deborah C. Mozingo", "I")
    ]))

    locs.append(locality("Appomattox County", "county", [
        off("Commonwealth's Attorney", "Leslie M. 'Les' Fleet", "I"),
        off("Sheriff", "R.N. 'Robby' Richardson", "I"),
        off("Commissioner of the Revenue", "Sara R. Henderson", "I"),
        off("Treasurer", "Victoria C. Phelps", "I"),
        off("Clerk of the Circuit Court", "Janet A. Hix", "I")
    ]))

    locs.append(locality("Arlington County", "county", [
        off("Commonwealth's Attorney", "Parisa Dehghani-Tafti", "D"),
        off("Sheriff", "Jose Quiroz", "D"),
        off("Commissioner of the Revenue", "Kim Klingler", "D"),
        off("Treasurer", "Kim Rucker", "D", "Succeeded Carla de la Pava (retired Jul 2026); won Nov 2026 special election"),
        off("Clerk of the Circuit Court", "Paul F. Ferguson", "D")
    ]))

    locs.append(locality("Augusta County", "county", [
        off("Commonwealth's Attorney", "Timothy A. Martin", "R"),
        off("Sheriff", "Donald L. Smith", "I"),
        off("Commissioner of the Revenue", "George E. Price", "R"),
        off("Treasurer", "David L. Bourne", "R"),
        off("Clerk of the Circuit Court", "Steve Landes", "R", "Former Virginia House of Delegates member")
    ]))

    locs.append(locality("Bath County", "county", [
        off("Commonwealth's Attorney", "Charles S. Moore", "I"),
        off("Sheriff", "Robert W. Plecker", "I"),
        off("Commissioner of the Revenue", "Angel M. Grimm", "I"),
        off("Treasurer", "Pamela H. Webb", "I"),
        off("Clerk of the Circuit Court", "Annette T. Loan", "I")
    ]))

    locs.append(locality("Bedford County", "county", [
        off("Commonwealth's Attorney", "Christopher Dolen", "R", "Acting; W.W. 'Wes' Nance (R) elevated to circuit court judge"),
        off("Sheriff", "Mike W. Miller", "R"),
        off("Commissioner of the Revenue", "Tracy T. Patterson", "R"),
        off("Treasurer", "William M. Perrow", "R"),
        off("Clerk of the Circuit Court", "Judy E. Reynolds", "R")
    ]))

    locs.append(locality("Bland County", "county", [
        off("Commonwealth's Attorney", "Patrick D. White", "R"),
        off("Sheriff", "Jason R. Ramsey", "R"),
        off("Commissioner of the Revenue", "Cindy U. Wright", "I"),
        off("Treasurer", "K. Adam Kidd", "R"),
        off("Clerk of the Circuit Court", "Lisa A. Hall", "I")
    ]))

    locs.append(locality("Botetourt County", "county", [
        off("Commonwealth's Attorney", "John R.H. Alexander II", "R"),
        off("Sheriff", "Matthew T. Ward", "R"),
        off("Commissioner of the Revenue", "Christopher T. Booth", "R"),
        off("Treasurer", "Donna C. Boothe", "R"),
        off("Clerk of the Circuit Court", "Tommy L. Moore", "I")
    ]))

    locs.append(locality("Brunswick County", "county", [
        off("Commonwealth's Attorney", "Meredith A. Smith", "I"),
        off("Sheriff", "Brian K. Roberts", "I"),
        off("Commissioner of the Revenue", "Camilla Clayton-Bright", "I"),
        off("Treasurer", "Jacqueline K. Mangrum", "I"),
        off("Clerk of the Circuit Court", "Jacqueline S. Morgan", "I")
    ]))

    locs.append(locality("Buchanan County", "county", [
        off("Commonwealth's Attorney", "M. Nikki Stiltner", "R"),
        off("Sheriff", "John C. McClanahan", "R"),
        off("Commissioner of the Revenue", "A. Ruth Horn", "R"),
        off("Treasurer", "Lonnie Keith Boyd", "R"),
        off("Clerk of the Circuit Court", "Beverly S. Tiller", "D")
    ]))

    locs.append(locality("Buckingham County", "county", [
        off("Commonwealth's Attorney", "Kemper M. Beasley III", "I"),
        off("Sheriff", "William G. 'Billy' Kidd Jr.", "I"),
        off("Commissioner of the Revenue", "Stephanie D. Love", "I"),
        off("Treasurer", "Christy L. Christian", "I"),
        off("Clerk of the Circuit Court", "Justin D. Midkiff", "I")
    ]))

    locs.append(locality("Campbell County", "county", [
        off("Commonwealth's Attorney", "Paul A. McAndrews", "I"),
        off("Sheriff", "Winston W. 'Whit' Clark III", "I"),
        off("Commissioner of the Revenue", "Michele L. Roakes", "I"),
        off("Treasurer", "Manda R. Witkowski", "I"),
        off("Clerk of the Circuit Court", "Valerie P. Younger", "I")
    ]))

    locs.append(locality("Caroline County", "county", [
        off("Commonwealth's Attorney", "Benjamin P. Heidt", "I"),
        off("Sheriff", "C. Scott Moser", "I"),
        off("Commissioner of the Revenue", "Mark R. Bissoon", "I"),
        off("Treasurer", "Brittany E. Eisenbrown", "I"),
        off("Clerk of the Circuit Court", "Susan W. Minarchi", "R")
    ]))

    locs.append(locality("Carroll County", "county", [
        off("Commonwealth's Attorney", "Roger D. Brooks", "R"),
        off("Sheriff", "Kevin A. Kemp", "R"),
        off("Commissioner of the Revenue", "A. Wade Marion", "R"),
        off("Treasurer", "Malette A. Pickett", "R"),
        off("Clerk of the Circuit Court", "Gerald R. Goad", "I")
    ]))

    locs.append(locality("Charles City County", "county", [
        off("Commonwealth's Attorney", "Tyler A. Klink", "I"),
        off("Sheriff", "Jayson T. Crawley", "I"),
        off("Commissioner of the Revenue", "Candice J. Jones", "I"),
        off("Treasurer", "Kourtney B. Brown", "I"),
        off("Clerk of the Circuit Court", "Victoria E. Cox-Washington", "I")
    ]))

    locs.append(locality("Charlotte County", "county", [
        off("Commonwealth's Attorney", "Daniel J. Farnsworth Jr.", "R", "Elected Nov 2025"),
        off("Sheriff", "James R. 'Randy' Grissom", "I"),
        off("Commissioner of the Revenue", "Naisha Pridgen Carter", "I"),
        off("Treasurer", "Sara E. Crawford", "I", "Interim; appointed Oct 2025"),
        off("Clerk of the Circuit Court", "Annette Clowdis", "I")
    ]))

    locs.append(locality("Chesterfield County", "county", [
        off("Commonwealth's Attorney", "Erin B. Barr", "I"),
        off("Sheriff", "Karl S. Leonard", "R"),
        off("Commissioner of the Revenue", "Jenefer Hughes", "D"),
        off("Treasurer", "Rebecca Longnaker", "R"),
        off("Clerk of the Circuit Court", "Amanda L. Pohl", "D")
    ]))

    locs.append(locality("Clarke County", "county", [
        off("Commonwealth's Attorney", "Matthew E. Bass", "NC"),
        off("Sheriff", "Travis Sumption", "NC"),
        off("Commissioner of the Revenue", "Donna Peake", "NC"),
        off("Treasurer", "Sharon E. Keeler", "NC"),
        off("Clerk of the Circuit Court", "April Wilkerson", "NC")
    ]))

    locs.append(locality("Craig County", "county", [
        off("Commonwealth's Attorney", "Matthew Dunne", "R"),
        off("Sheriff", "Trevor Craddock", "R"),
        off("Commissioner of the Revenue", "Danielle H. Snider", "R"),
        off("Treasurer", "Jackie Myers Parsons", "I"),
        off("Clerk of the Circuit Court", "Sharon P. Oliver", "I")
    ]))

    locs.append(locality("Culpeper County", "county", [
        off("Commonwealth's Attorney", "Russell L. 'Russ' Rabb III", "R"),
        off("Sheriff", "Timothy W. Chilton", "I"),
        off("Commissioner of the Revenue", "Terry Leigh Yowell", "I"),
        off("Treasurer", "Missy Norris White", "I"),
        off("Clerk of the Circuit Court", "Carson W. Beard", "I")
    ]))

    locs.append(locality("Cumberland County", "county", [
        off("Commonwealth's Attorney", "Wendy J. Hannah", "I"),
        off("Sheriff", "Darrell L. Hodges", "I"),
        off("Commissioner of the Revenue", "Julie A. Phillips", "I"),
        off("Treasurer", "L.O. Pfeiffer Jr.", "I"),
        off("Clerk of the Circuit Court", "Deidre D. Martin", "I")
    ]))

    # ===== COUNTIES D-H (20) =====

    locs.append(locality("Dickenson County", "county", [
        off("Commonwealth's Attorney", "Stephen W. Mullins", "I"),
        off("Sheriff", "Jeremy D. Fleming", "I", "Formerly Democrat; left party 2021"),
        off("Commissioner of the Revenue", "Shelly B. Mullins", "NC"),
        off("Treasurer", "Angela Rakes", "NC"),
        off("Clerk of the Circuit Court", "Joshua R. Evans", "R")
    ]))

    locs.append(locality("Dinwiddie County", "county", [
        off("Commonwealth's Attorney", "Amanda N. Mann", "I"),
        off("Sheriff", "D.T. 'Duck' Adams", "D"),
        off("Commissioner of the Revenue", "Lori K. Stevens", "R"),
        off("Treasurer", "Jennifer Carraway Perkins", "D"),
        off("Clerk of the Circuit Court", "Barrett Chappell", "D")
    ]))

    locs.append(locality("Essex County", "county", [
        off("Commonwealth's Attorney", "James M. Sitton II", "NC"),
        off("Sheriff", "Walter 'Arnie' Holmes", "I"),
        off("Commissioner of the Revenue", "Kristen Andrews Foster", "I"),
        off("Treasurer", "Penny Davis", "NC"),
        off("Clerk of the Circuit Court", "Christina Ambrose", "NC", "Appointed Jul 2023")
    ]))

    locs.append(locality("Fairfax County", "county", [
        off("Commonwealth's Attorney", "Steve T. Descano", "D"),
        off("Sheriff", "Stacey Kincaid", "D"),
        abolished("Commissioner of the Revenue", "Abolished under Urban County Executive government form; functions handled by Director of Finance"),
        abolished("Treasurer", "Abolished under Urban County Executive government form; functions handled by Director of Finance"),
        off("Clerk of the Circuit Court", "Christopher J. Falcon", "D")
    ]))

    locs.append(locality("Fauquier County", "county", [
        off("Commonwealth's Attorney", "Scott C. Hook", "R"),
        off("Sheriff", "Robert P. 'Bob' Mosier", "R"),
        off("Commissioner of the Revenue", "Eric Maybach", "R"),
        off("Treasurer", "Tanya Remson Wilcox", "R"),
        off("Clerk of the Circuit Court", "Gail H. Barb", "R")
    ]))

    locs.append(locality("Floyd County", "county", [
        off("Commonwealth's Attorney", "William Eric Branscom", "I"),
        off("Sheriff", "Brian Craig", "R"),
        off("Commissioner of the Revenue", "Lisa D. Baker", "NC"),
        off("Treasurer", "Melissa M. Keith", "NC"),
        off("Clerk of the Circuit Court", "Rhonda T. Vaughn", "NC")
    ]))

    locs.append(locality("Fluvanna County", "county", [
        off("Commonwealth's Attorney", "Jeff Haislip", "I"),
        off("Sheriff", "Eric Hess", "I"),
        off("Commissioner of the Revenue", "Lauren R. Sheridan", "NC"),
        off("Treasurer", "Debbie Rittenhouse", "NC"),
        off("Clerk of the Circuit Court", "Tristana Treadway", "NC")
    ]))

    locs.append(locality("Franklin County", "county", [
        off("Commonwealth's Attorney", "W. Cooper Brown", "NC", "Won 2022 special election"),
        off("Sheriff", "W.Q. 'Bill' Overton Jr.", "I"),
        off("Commissioner of the Revenue", "Margaret S. Torrence", "NC"),
        off("Treasurer", "Susan Wray", "NC"),
        off("Clerk of the Circuit Court", "Teresa J. Brown", "NC")
    ]))

    locs.append(locality("Frederick County", "county", [
        off("Commonwealth's Attorney", "Ross P. Spicer", "R"),
        off("Sheriff", "L.W. 'Lenny' Millholland", "I"),
        off("Commissioner of the Revenue", "Tonya C. Sibert", "NC"),
        off("Treasurer", "C. William 'Bill' Orndoff Jr.", "NC"),
        off("Clerk of the Circuit Court", "Sarah J. Kahle", "NC")
    ]))

    locs.append(locality("Giles County", "county", [
        off("Commonwealth's Attorney", "Robert M. Lilly Jr.", "I"),
        off("Sheriff", "W. Morgan Millirons", "I"),
        off("Commissioner of the Revenue", "Lisa Corell", "I"),
        off("Treasurer", "Angela L. Higginbotham", "NC"),
        off("Clerk of the Circuit Court", "Sherry E. Gautier", "I")
    ]))

    locs.append(locality("Gloucester County", "county", [
        off("Commonwealth's Attorney", "John T. Dusewicz", "R"),
        off("Sheriff", "Darrell W. Warren Jr.", "R"),
        off("Commissioner of the Revenue", "JoAnne Harris", "R"),
        off("Treasurer", "Tara L. Thomas", "R"),
        off("Clerk of the Circuit Court", "Gloria J. Owens", "NC", "Interim; special election scheduled Nov 2026")
    ]))

    locs.append(locality("Goochland County", "county", [
        off("Commonwealth's Attorney", "John Lumpkins", "I", "R-endorsed"),
        off("Sheriff", "Steven N. Creasey", "I"),
        off("Commissioner of the Revenue", "Jennifer Brown", "R"),
        off("Treasurer", "Pamela E. Duncan", "R"),
        off("Clerk of the Circuit Court", "Amanda Adams", "R")
    ]))

    locs.append(locality("Grayson County", "county", [
        off("Commonwealth's Attorney", "Brandon Boyles", "NC"),
        off("Sheriff", "Gary C. Hash", "NC", "Interim Jan 2026; won Nov 2026 special election"),
        off("Commissioner of the Revenue", "Jessica Vaughan", "NC"),
        off("Treasurer", "Sarah Hash-Trimble", "NC"),
        off("Clerk of the Circuit Court", "Renee Hall Nester", "NC")
    ]))

    locs.append(locality("Greene County", "county", [
        off("Commonwealth's Attorney", "Edwin 'Win' Consolvo", "I"),
        off("Sheriff", "Steven S. Smith", "I"),
        off("Commissioner of the Revenue", "Kim Tate", "NC"),
        off("Treasurer", "Stephanie Deal", "NC"),
        off("Clerk of the Circuit Court", "Ashby Lamb-Gomez", "NC")
    ]))

    locs.append(locality("Greensville County", "county", [
        off("Commonwealth's Attorney", "Phillip J. Nichols Jr.", "NC"),
        off("Sheriff", "William T. 'Tim' Jarratt Jr.", "I"),
        off("Commissioner of the Revenue", "Martha S. Swenson", "NC"),
        off("Treasurer", "Pamela A. Lifsey", "NC"),
        off("Clerk of the Circuit Court", "Linda B. Edwards", "NC")
    ]))

    locs.append(locality("Halifax County", "county", [
        off("Commonwealth's Attorney", "Tracy Q. Martin", "NC"),
        off("Sheriff", "Fred S. Clark", "I"),
        off("Commissioner of the Revenue", "Brenda P. Powell", "NC"),
        off("Treasurer", "Shana Hetzell", "NC", "Interim"),
        off("Clerk of the Circuit Court", "Cathy Cosby", "NC")
    ]))

    locs.append(locality("Hanover County", "county", [
        off("Commonwealth's Attorney", "Mackenzie K. Babichenko", "R"),
        off("Sheriff", "Gregory W. Six", "NC", "Appointed interim Mar 2026; won Nov 2026 special election"),
        off("Commissioner of the Revenue", "T. Scott Harris", "R"),
        off("Treasurer", "Timothy R. Boschen", "R"),
        off("Clerk of the Circuit Court", "Frank D. Hargrove Jr.", "R")
    ]))

    locs.append(locality("Henrico County", "county", [
        off("Commonwealth's Attorney", "Shannon L. Taylor", "D"),
        off("Sheriff", "Alisa A. Gregory", "D"),
        abolished("Commissioner of the Revenue", "Abolished under County Manager government form (adopted 1934); functions handled by Department of Finance"),
        abolished("Treasurer", "Abolished under County Manager government form (adopted 1934); functions handled by Department of Finance"),
        off("Clerk of the Circuit Court", "Heidi S. Barshinger", "R")
    ]))

    locs.append(locality("Henry County", "county", [
        off("Commonwealth's Attorney", "M. Andrew Nester", "NC"),
        off("Sheriff", "Wayne Davis", "I", "Appointed interim Jul 2023; elected Nov 2023"),
        off("Commissioner of the Revenue", "Tiffany R. Hairston", "NC"),
        off("Treasurer", "Tiffanie Seay Hairston", "NC", "Assumed role Feb 2026"),
        off("Clerk of the Circuit Court", "Katherine Minter Salgado", "NC")
    ]))

    locs.append(locality("Highland County", "county", [
        off("Commonwealth's Attorney", "Megan Yelen", "R"),
        off("Sheriff", "Robert W. 'Bob' Kelly", "I"),
        off("Commissioner of the Revenue", "Yvonne Wimer", "NC"),
        off("Treasurer", "Christy Harper", "NC"),
        off("Clerk of the Circuit Court", "Judy W. Hupman", "NC")
    ], "Virginia's least-populated county"))

    # ===== COUNTIES I-N (20) =====

    locs.append(locality("Isle of Wight County", "county", [
        off("Commonwealth's Attorney", "Georgette C. Phillips", "I"),
        off("Sheriff", "James R. Clarke Jr.", "I"),
        off("Commissioner of the Revenue", "Gerald H. Gwaltney", "I"),
        off("Treasurer", "Julie D. Slye", "I"),
        off("Clerk of the Circuit Court", "Laura E. Smith", "I")
    ]))

    locs.append(locality("James City County", "county", [
        off("Commonwealth's Attorney", "Nathan R. 'Nate' Green", "R"),
        off("Sheriff", "David J. Hardin", "R"),
        off("Commissioner of the Revenue", "Richard W. Bradshaw", "D"),
        off("Treasurer", "Jennifer D. 'Jenni' Tomes", "R"),
        off("Clerk of the Circuit Court", "Elizabeth O'Connor", "R")
    ]))

    locs.append(locality("King and Queen County", "county", [
        off("Commonwealth's Attorney", "Meredith Adkins", "I"),
        off("Sheriff", "William R. 'Rob' Balderson", "I"),
        off("Commissioner of the Revenue", "Kelly Norman Lumpkin", "I"),
        off("Treasurer", "Stephanie H. Sears", "I"),
        off("Clerk of the Circuit Court", "Hattie M. Robinson", "I")
    ]))

    locs.append(locality("King George County", "county", [
        off("Commonwealth's Attorney", "Keri A. Gusmann", "I"),
        off("Sheriff", "Chris A. Giles", "I"),
        off("Commissioner of the Revenue", "Regina K. Puckett", "I"),
        off("Treasurer", "Randy R. Jones", "I"),
        off("Clerk of the Circuit Court", "Jessica M. Mattingly", "I")
    ]))

    locs.append(locality("King William County", "county", [
        off("Commonwealth's Attorney", "Tiffany M. Webb", "I"),
        off("Sheriff", "Thomas D. 'Don' Lumpkin Jr.", "I"),
        off("Commissioner of the Revenue", "Karena Funkhouser", "I"),
        off("Treasurer", "Abbi N. Carlton", "I"),
        off("Clerk of the Circuit Court", "Tina Glazebrook", "I")
    ]))

    locs.append(locality("Lancaster County", "county", [
        off("Commonwealth's Attorney", "Anthony Spencer", "I"),
        off("Sheriff", "Patrick McCranie", "I"),
        off("Commissioner of the Revenue", "Elizabeth 'Beth' Cornwell", "NC"),
        off("Treasurer", "Bonnie J. Dickson", "I"),
        off("Clerk of the Circuit Court", "Diane H. Mumford", "I")
    ]))

    locs.append(locality("Lee County", "county", [
        off("Commonwealth's Attorney", "H. Fuller Cridlin", "D"),
        off("Sheriff", "Gary B. Parsons", "R"),
        off("Commissioner of the Revenue", "Christopher R. Jones", "R"),
        off("Treasurer", "Nathan P. Cope", "R"),
        off("Clerk of the Circuit Court", "L. Rene Lamey", "I")
    ]))

    locs.append(locality("Loudoun County", "county", [
        off("Commonwealth's Attorney", "Robert D. 'Bob' Anderson", "R"),
        off("Sheriff", "Michael L. 'Mike' Chapman", "R"),
        off("Commissioner of the Revenue", "Robert S. Wertz", "R"),
        off("Treasurer", "Henry 'H. Roger' Eickelberg", "R"),
        off("Clerk of the Circuit Court", "Gary Clemens", "R")
    ]))

    locs.append(locality("Louisa County", "county", [
        off("Commonwealth's Attorney", "R.E. 'Rusty' McGuire", "R"),
        off("Sheriff", "Donald A. 'Donnie' Lowe", "R"),
        off("Commissioner of the Revenue", "Stacey Coleman Fletcher", "I"),
        off("Treasurer", "Henry B. Wash", "I"),
        off("Clerk of the Circuit Court", "Patty Coleman Madison", "I")
    ]))

    locs.append(locality("Lunenburg County", "county", [
        off("Commonwealth's Attorney", "Rhonda K. Alexander", "NC"),
        off("Sheriff", "Arthur Townsend Jr.", "I"),
        off("Commissioner of the Revenue", "Elizabeth Y. 'Liz' Hamlett", "I"),
        off("Treasurer", "Wanda B. Barnes", "I"),
        off("Clerk of the Circuit Court", "Gordon F. Erby", "I")
    ]))

    locs.append(locality("Madison County", "county", [
        off("Commonwealth's Attorney", "Clarissa T. Berry", "NC"),
        off("Sheriff", "Erik J. Weaver", "I"),
        off("Commissioner of the Revenue", "Brian L. Daniel", "I"),
        off("Treasurer", "Stephanie G. Murray", "I"),
        off("Clerk of the Circuit Court", "Leeta D. Louk", "I")
    ]))

    locs.append(locality("Mathews County", "county", [
        off("Commonwealth's Attorney", "Kimberly Hensley", "NC", "Appointed interim Feb 2026 following death of T. Marie Walls"),
        off("Sheriff", "L. April Edwards", "I"),
        off("Commissioner of the Revenue", "Les Hall", "NC"),
        off("Treasurer", "Wendy Stewart", "I"),
        off("Clerk of the Circuit Court", "Elizabeth Brown", "NC")
    ]))

    locs.append(locality("Mecklenburg County", "county", [
        off("Commonwealth's Attorney", "R. Allen Nash", "I"),
        off("Sheriff", "Robert W. 'Bobby' Hawkins Jr.", "I"),
        off("Commissioner of the Revenue", "Lisa Carlton Wagstaff", "I"),
        off("Treasurer", "Marsha Coleman Seamans", "I"),
        off("Clerk of the Circuit Court", "Michelle Gregory Gordon", "I")
    ]))

    locs.append(locality("Middlesex County", "county", [
        off("Commonwealth's Attorney", "Michael T. Hurd", "I"),
        off("Sheriff", "Christopher J. Easter", "I", "Won Nov 2026 special election; succeeded David P. Bushey"),
        off("Commissioner of the Revenue", "Mae Burke Diggs", "NC"),
        off("Treasurer", "Traci Wright", "NC"),
        off("Clerk of the Circuit Court", "Rachel Hartenbach", "NC")
    ]))

    locs.append(locality("Montgomery County", "county", [
        off("Commonwealth's Attorney", "Patrick Jensen", "R", "Took office Aug 2026; won Nov 2026 special election"),
        off("Sheriff", "Robert G. Page", "R", "Interim; Tim Brown (D) won Nov 2026 special election, pending swearing-in"),
        off("Commissioner of the Revenue", "Brenda H. Winkle", "D"),
        off("Treasurer", "Mary M. Weaver", "R"),
        off("Clerk of the Circuit Court", "Tiffany M. Couch", "D")
    ]))

    locs.append(locality("Nelson County", "county", [
        off("Commonwealth's Attorney", "Daniel L. Rutherford", "R"),
        off("Sheriff", "Mark Embrey", "I"),
        off("Commissioner of the Revenue", "Kimberly T. 'Kim' Goff", "NC"),
        off("Treasurer", "Neely T. Hull", "I"),
        off("Clerk of the Circuit Court", "Lisa D. Bryant", "I")
    ]))

    locs.append(locality("New Kent County", "county", [
        off("Commonwealth's Attorney", "T. Scott Renick", "I"),
        off("Sheriff", "Lee S. Bailey", "I"),
        off("Commissioner of the Revenue", "Laura M. Ecimovic", "R"),
        off("Treasurer", "Charles H. Evelyn III", "R"),
        off("Clerk of the Circuit Court", "Amy P. Crump", "R")
    ]))

    locs.append(locality("Northampton County", "county", [
        off("Commonwealth's Attorney", "Jack A. Thornton III", "I"),
        off("Sheriff", "David L. Doughty Jr.", "I"),
        off("Commissioner of the Revenue", "Consuelo Gonzalez", "I"),
        off("Treasurer", "Kristin N. Willis", "I", "Outgoing; Nolan Rayfield won Nov 2026 election"),
        off("Clerk of the Circuit Court", "Traci L. Johnson", "I")
    ]))

    locs.append(locality("Northumberland County", "county", [
        off("Commonwealth's Attorney", "Jane Blackwell Wrightson", "I"),
        off("Sheriff", "John Beauchamp", "I"),
        off("Commissioner of the Revenue", "Todd E. Thomas", "I"),
        off("Treasurer", "Pamela A. 'Pam' King", "I"),
        off("Clerk of the Circuit Court", "Deborah T. Bingham", "I")
    ]))

    locs.append(locality("Nottoway County", "county", [
        off("Commonwealth's Attorney", "Leanne E. Watrous", "I"),
        off("Sheriff", "Robert L. Jones Sr.", "I"),
        off("Commissioner of the Revenue", "Christy A. Hudson", "NC"),
        off("Treasurer", "Tammie Raiford", "NC"),
        off("Clerk of the Circuit Court", "Kathryn L. 'Kate' Spence", "I")
    ]))

    # ===== COUNTIES O-R (15) =====

    locs.append(locality("Orange County", "county", [
        off("Commonwealth's Attorney", "S. Page Higginbotham III", "I"),
        off("Sheriff", "Jason C. Smith", "I"),
        off("Commissioner of the Revenue", "Renee Lloyd Pope", "I"),
        off("Treasurer", "Dawn W. Herndon", "I"),
        off("Clerk of the Circuit Court", "Melissa Morris", "I")
    ]))

    locs.append(locality("Page County", "county", [
        off("Commonwealth's Attorney", "Chapman Good", "R", "Elected Nov 2025"),
        off("Sheriff", "Chad Cubbage", "R"),
        off("Commissioner of the Revenue", "Rebecca Smith", "NC"),
        off("Treasurer", "Penny Gray", "NC"),
        off("Clerk of the Circuit Court", "C. Grayson Markowitz", "NC")
    ]))

    locs.append(locality("Patrick County", "county", [
        off("Commonwealth's Attorney", "Dayna K. Bobbitt", "I"),
        off("Sheriff", "Daniel M. 'Dan' Smith", "I"),
        off("Commissioner of the Revenue", "Glennda Morse", "NC"),
        off("Treasurer", "Sandra K. Stone", "NC"),
        off("Clerk of the Circuit Court", "Morgan Boothe", "NC")
    ]))

    locs.append(locality("Pittsylvania County", "county", [
        off("Commonwealth's Attorney", "Bryan Haskins", "R"),
        off("Sheriff", "Mike Taylor", "I"),
        off("Commissioner of the Revenue", "Robin Goard", "NC"),
        off("Treasurer", "Vanessa Reynolds Scearce", "NC", "Elected Nov 2025 special election"),
        off("Clerk of the Circuit Court", "Angie Reece Harris", "R")
    ]))

    locs.append(locality("Powhatan County", "county", [
        off("Commonwealth's Attorney", "Robert 'Rob' Cerullo", "NC"),
        off("Sheriff", "Brad W. Nunnally", "I"),
        off("Commissioner of the Revenue", "J.B. 'Jamie' Timberlake II", "NC"),
        off("Treasurer", "Becky Nunnally", "NC"),
        off("Clerk of the Circuit Court", "Teresa Dobbins", "NC")
    ]))

    locs.append(locality("Prince Edward County", "county", [
        off("Commonwealth's Attorney", "Megan L. Clark", "D"),
        off("Sheriff", "L.A. 'Tony' Epps", "I"),
        off("Commissioner of the Revenue", "Crystal M. Hensley", "NC"),
        off("Treasurer", "Donna B. Nunnally", "NC"),
        off("Clerk of the Circuit Court", "D. Lynnette Coe", "NC")
    ]))

    locs.append(locality("Prince George County", "county", [
        off("Commonwealth's Attorney", "Susan O'Prandy Fierro", "R"),
        off("Sheriff", "R.W. 'Buck' Vargo", "I"),
        off("Commissioner of the Revenue", "Lindsay A. Lane", "I", "Interim; succeeded Darlene Rowsey (retired Dec 2025)"),
        off("Treasurer", "Susan Clark Vargo", "I"),
        off("Clerk of the Circuit Court", "Deborah H. 'Debbie' Edwards", "NC")
    ]))

    locs.append(locality("Prince William County", "county", [
        off("Commonwealth's Attorney", "Amy Ashworth", "D"),
        off("Sheriff", "Glendell Hill Sr.", "R"),
        abolished("Commissioner of the Revenue", "Position does not exist; functions handled by appointed Director of Finance"),
        abolished("Treasurer", "Position does not exist; functions handled by appointed Director of Finance"),
        off("Clerk of the Circuit Court", "Jacqueline C. Smith", "D")
    ]))

    locs.append(locality("Pulaski County", "county", [
        off("Commonwealth's Attorney", "Justin L. Griffith", "R", "Formerly D; switched to R in 2022"),
        off("Sheriff", "Michael W. 'Mike' Worrell", "R", "Formerly D; switched to R in 2022"),
        off("Commissioner of the Revenue", "Kim Matthews", "NC"),
        off("Treasurer", "Melinda Worrell", "NC"),
        off("Clerk of the Circuit Court", "Spencer A. Rygas", "NC")
    ]))

    locs.append(locality("Rappahannock County", "county", [
        off("Commonwealth's Attorney", "Arthur L. Goff", "I"),
        off("Sheriff", "Connie S. Compton", "I"),
        off("Commissioner of the Revenue", "Mary A. Graham", "NC"),
        off("Treasurer", "Debra L. Knick", "NC"),
        off("Clerk of the Circuit Court", "Kaitlin R. Struckmann", "NC")
    ]))

    locs.append(locality("Richmond County", "county", [
        off("Commonwealth's Attorney", "Elizabeth A. 'Libby' Trible", "I"),
        off("Sheriff", "Stephan B. 'Steve' Smith", "I"),
        off("Commissioner of the Revenue", "Jennifer W. Delano", "NC"),
        off("Treasurer", "Kristie S. Brann", "I"),
        off("Clerk of the Circuit Court", "Cheryl B. Pierson", "NC")
    ]))

    locs.append(locality("Roanoke County", "county", [
        off("Commonwealth's Attorney", "Brian T. Holohan", "R"),
        off("Sheriff", "J. Eric Orange", "R"),
        off("Commissioner of the Revenue", "P. Jason Peters", "R"),
        off("Treasurer", "F. Kevin Hutchins", "R"),
        off("Clerk of the Circuit Court", "W. Michael Galliher", "R")
    ], "All-Republican slate since 2023"))

    locs.append(locality("Rockbridge County", "county", [
        off("Commonwealth's Attorney", "Jared L. Moon", "R"),
        off("Sheriff", "Tony A. McFaddin Jr.", "I", "Elected Nov 2025"),
        off("Commissioner of the Revenue", "Brooke N. Tomlin", "NC"),
        off("Treasurer", "Melissa A. 'Missy' Whitesell", "I"),
        off("Clerk of the Circuit Court", "Michelle M. Trout", "NC")
    ]))

    locs.append(locality("Rockingham County", "county", [
        off("Commonwealth's Attorney", "Marsha L. Garst", "R"),
        off("Sheriff", "Bryan F. Hutcheson", "R"),
        off("Commissioner of the Revenue", "J. Daniel Cullers", "R"),
        off("Treasurer", "L. Todd Garber", "R"),
        off("Clerk of the Circuit Court", "Chaz W. Haywood", "R")
    ]))

    locs.append(locality("Russell County", "county", [
        off("Commonwealth's Attorney", "Zack A. Stoots", "R"),
        off("Sheriff", "William J. 'Bill' Watson", "I"),
        off("Commissioner of the Revenue", "Randy Williams", "NC"),
        off("Treasurer", "Alicia McGlothlin", "NC"),
        off("Clerk of the Circuit Court", "M. Katie Crabtree Patton", "R")
    ]))

    # ===== COUNTIES S-Y (15) =====

    locs.append(locality("Scott County", "county", [
        off("Commonwealth's Attorney", "Kyle B. Kilgore", "R"),
        off("Sheriff", "Jeff B. Edds", "R"),
        off("Commissioner of the Revenue", "Tammy Tiller", "NC"),
        off("Treasurer", "Kevin Helms", "NC"),
        off("Clerk of the Circuit Court", "Mark 'Bo' Taylor", "NC")
    ]))

    locs.append(locality("Shenandoah County", "county", [
        off("Commonwealth's Attorney", "Elizabeth H. 'Lizzy' Cooper", "R"),
        off("Sheriff", "Timothy C. Carter", "R"),
        off("Commissioner of the Revenue", "Melissa D. Hockman", "NC"),
        off("Treasurer", "Cindy A. George", "D"),
        off("Clerk of the Circuit Court", "Karla S. Ortts", "NC")
    ]))

    locs.append(locality("Smyth County", "county", [
        off("Commonwealth's Attorney", "Phillip L. 'Bucky' Blevins Jr.", "R"),
        off("Sheriff", "B.C. 'Chip' Shuler", "R"),
        off("Commissioner of the Revenue", "Bradley Powers", "NC"),
        off("Treasurer", "Tom Burkett", "NC"),
        off("Clerk of the Circuit Court", "John H. Graham", "NC")
    ]))

    locs.append(locality("Southampton County", "county", [
        off("Commonwealth's Attorney", "Eric A. Cooke", "NC"),
        off("Sheriff", "Josh A. Wyche Sr.", "D"),
        off("Commissioner of the Revenue", "Amy Carr", "NC"),
        off("Treasurer", "Cindy Edwards", "NC"),
        off("Clerk of the Circuit Court", "Richard L. Francis", "NC")
    ]))

    locs.append(locality("Spotsylvania County", "county", [
        off("Commonwealth's Attorney", "Ryan G. Mehaffey", "R"),
        off("Sheriff", "Roger L. Harris", "I"),
        off("Commissioner of the Revenue", "Shellie Bowman", "NC", "Won Nov 2026 special election; succeeded Deborah Williams (deceased Feb 2026)"),
        off("Treasurer", "Larry Pritchett", "NC"),
        off("Clerk of the Circuit Court", "Christalyn M. Jett", "NC")
    ]))

    locs.append(locality("Stafford County", "county", [
        off("Commonwealth's Attorney", "Eric Olsen", "R"),
        off("Sheriff", "David P. Decatur", "R"),
        off("Commissioner of the Revenue", "Scott Mayausky", "NC"),
        off("Treasurer", "Michael O. Sienkowski", "NC"),
        off("Clerk of the Circuit Court", "Kathy Sterne", "NC")
    ]))

    locs.append(locality("Surry County", "county", [
        off("Commonwealth's Attorney", "Derek A. Davis", "I"),
        off("Sheriff", "Carlos L. Turner", "I"),
        off("Commissioner of the Revenue", "Jonathan F. Judkins", "NC"),
        off("Treasurer", "Onike Ruffin", "NC"),
        off("Clerk of the Circuit Court", "Thomas L.S. Mayes", "NC")
    ]))

    locs.append(locality("Sussex County", "county", [
        off("Commonwealth's Attorney", "Regina T. Sykes", "NC"),
        off("Sheriff", "Ernest L. Giles Sr.", "I"),
        off("Commissioner of the Revenue", "Ellen G. Boone", "NC"),
        off("Treasurer", "Deste J. Cox", "NC"),
        off("Clerk of the Circuit Court", "Gary Williams", "NC")
    ]))

    locs.append(locality("Tazewell County", "county", [
        off("Commonwealth's Attorney", "J. Chris Plaster", "R"),
        off("Sheriff", "Brian Hieatt", "R", "Formerly D; switched to R in 2020"),
        off("Commissioner of the Revenue", "David R. Anderson", "NC"),
        off("Treasurer", "David T. Larimer II", "NC"),
        off("Clerk of the Circuit Court", "Charity D. Hurst", "NC")
    ]))

    locs.append(locality("Warren County", "county", [
        off("Commonwealth's Attorney", "John S. Bell", "R"),
        off("Sheriff", "Crystal M. Cline", "R"),
        off("Commissioner of the Revenue", "Sherry T. Sours", "NC"),
        off("Treasurer", "Janice M. Shanks", "R"),
        off("Clerk of the Circuit Court", "Angela 'Angie' M. Moore", "NC")
    ]))

    locs.append(locality("Washington County", "county", [
        off("Commonwealth's Attorney", "Joshua S. Cumbow", "D"),
        off("Sheriff", "Blake Andis", "R"),
        off("Commissioner of the Revenue", "April Hamby Crabtree", "NC"),
        off("Treasurer", "Fred W. Parker", "NC"),
        off("Clerk of the Circuit Court", "Patricia S. Moore", "NC")
    ]))

    locs.append(locality("Westmoreland County", "county", [
        off("Commonwealth's Attorney", "Christopher D. Robison", "NC"),
        off("Sheriff", "C.O. Balderson", "I"),
        off("Commissioner of the Revenue", "William K. Hoover", "NC"),
        off("Treasurer", "Bonnie Self", "NC"),
        off("Clerk of the Circuit Court", "Anne B. Garner", "NC")
    ]))

    locs.append(locality("Wise County", "county", [
        off("Commonwealth's Attorney", "M. Brett Hall", "NC"),
        off("Sheriff", "E. Grant Kilgore", "R"),
        off("Commissioner of the Revenue", "Douglas Mullins Jr.", "NC"),
        off("Treasurer", "Delores W. Smith", "NC"),
        off("Clerk of the Circuit Court", "Dezarah Hall", "NC")
    ]))

    locs.append(locality("Wythe County", "county", [
        off("Commonwealth's Attorney", "Gerald E. Mabe II", "R", "Acting"),
        off("Sheriff", "Anthony Cline", "R"),
        off("Commissioner of the Revenue", "Adam Linkous", "NC"),
        off("Treasurer", "Lori Guynn", "NC"),
        off("Clerk of the Circuit Court", "Jeremiah Musser", "NC")
    ]))

    locs.append(locality("York County", "county", [
        off("Commonwealth's Attorney", "Krystyn L. Reid", "R"),
        off("Sheriff", "Ron Montgomery", "R"),
        off("Commissioner of the Revenue", "Sarah K. Webb", "NC"),
        off("Treasurer", "Candice Kelley", "NC"),
        off("Clerk of the Circuit Court", "Kristen N. Nelson", "NC")
    ]))

    # Validate count
    counties = [l for l in locs if l["type"] == "county"]
    cities = [l for l in locs if l["type"] == "independent_city"]
    print(f"Counties: {len(counties)}, Independent Cities: {len(cities)}, Total: {len(locs)}")

    with open(str(ROOT / "virginia-local-constitutional-officers.json"), "w") as f:
        json.dump(data, f, indent=2)
    print("Written to virginia-local-constitutional-officers.json")

if __name__ == "__main__":
    build()
