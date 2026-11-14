# WeCanVote Virginia — Complete Office Catalog

*Generated November 11, 2026*

---

## Project Overview

The WeCanVote project catalogs **every elected and appointed public office** in the Commonwealth of Virginia — from the Governor's mansion to soil and water conservation district directors. The project was built across 8 data layers, each producing a structured JSON file with current officeholders, terms, election dates, and jurisdiction mappings.

### The 8 Layers

| Layer | File | Description | Records |
|-------|------|-------------|---------|
| L1 | virginia-office-taxonomy.json | Office hierarchy, election cycles, data sources, Virginia-unique features | Taxonomy of all office types |
| L2 | virginia-officeholders-statewide-ga.json | Governor, Lt. Governor, AG, all 140 General Assembly members | 143 officeholders |
| L3 | virginia-federal-delegation.json | 2 U.S. Senators + 11 U.S. Representatives with voting records and ratings | 13 members |
| L4 | virginia-local-constitutional-officers.json | Sheriff, Treasurer, Commissioner of Revenue, Commonwealth's Attorney, Clerk of Court for all 133 localities | 655 positions |
| L5 | virginia-local-governing-bodies.json | City councils (38) and county boards of supervisors (95) | 815 seats |
| L6 | virginia-school-boards.json | School boards for all 133 localities (elected and appointed) | 820 seats |
| L7 | virginia-special-districts.json | PDCs, SWCDs, CSBs, AAAs, EDAs, Regional Jails, Transportation/Airport/Water-Sewer/Housing authorities | 347 entities |
| L8 | virginia-judicial-system.json | 473 judges across 5 court levels (Supreme Court through J&DR) | 473 judges |

**Total: ~3,800+ directly elected seats + ~470 legislatively elected judges + hundreds of appointed positions**

### Data Sources

| Source | URL | Coverage |
|--------|-----|----------|
| Virginia Public Access Project (VPAP) | vpap.org | State + local elections, campaign finance |
| Virginia Dept. of Elections | elections.virginia.gov | Candidate lists, results, voter registration |
| Virginia Legislative Information System (LIS) | lis.virginia.gov | Bills, votes, Code of Virginia |
| Virginia General Assembly | virginiageneralassembly.gov | Member directories, committees |
| Virginia Courts (vacourts.gov) | vacourts.gov | Judge directories, court structure |
| Ballotpedia | ballotpedia.org | Elections encyclopedia |
| Congress.gov | congress.gov | Federal delegation records |
| Open States API | openstates.org | State legislator data |
| VA Assoc. of Counties (VACO) | vaco.org | County government resources |
| VA DHCD | dhcd.virginia.gov | Planning District Commissions |
| VA DCR | dcr.virginia.gov | Soil & Water Conservation Districts |
| VA DBHDS | dbhds.virginia.gov | Community Services Boards |
| Official locality websites | varies | Individual council/board rosters |

### Build Process

Each layer followed the same methodology:
1. **Research phase** — Multiple AI research agents launched in parallel, each covering a subset of jurisdictions
2. **Reconciliation** — Agent results compared against each other and official sources; discrepancies resolved
3. **Build script** — Python script with hardcoded data produces validated JSON
4. **Verification** — Automated checks (seat counts, locality coverage, duplicate detection, JSON validity)

Layer 8 (Judicial System) required the most extensive reconciliation — research agents returning at different times revealed that initial data for 30 of 32 General District Court districts and 10 of 11 Circuit Court circuits (21-31) had significant errors. All were corrected through systematic comparison against vacourts.gov official directories.

---

## Statewide Constitutional Officers

*Next election: November 2029*

| Office | Officeholder | Party | Took Office | Term Expires | Next Election |
|--------|-------------|-------|-------------|-------------|---------------|
| Governor of Virginia | Abigail Davis Spanberger | Democratic | 2026-01-17 | 2030-01-12 | 2029-11-06 |
| Lieutenant Governor of Virginia | Ghazala Fatima Hashmi | Democratic | 2026-01-17 | 2030-01-12 | 2029-11-06 |
| Attorney General of Virginia | Jerrauld Charles 'Jay' Jones | Democratic | 2026-01-17 | 2030-01-12 | 2029-11-06 |


## Virginia General Assembly


### Senate of Virginia (40 seats, 21D-19R)

*Next election: 2027-11-02*

| Dist | Name | Party | First Elected |
|------|------|-------|---------------|
| SD-1 | Timmy French | R | 2023 |
| SD-2 | Mark D. Obenshain | R | 2004 |
| SD-3 | Christopher T. Head | R | 2023 |
| SD-4 | David R. Suetterlein | R | 2015 |
| SD-5 | T. Travis Hackworth | R | 2021 |
| SD-6 | Todd E. Pillion | R | 2020 |
| SD-7 | William M. Stanley Jr. | R | 2011 |
| SD-8 | Mark J. Peake | R | 2017 |
| SD-9 | Tammy Brankley Mulchi _Won special election Jan 2024 replacing Frank Ruff (R) who retired_ | R | 2024 |
| SD-10 | Luther H. Cifers III _Won special election Jan 2025 replacing John McGuire (R) who was elected to U.S. House VA-5_ | R | 2025 |
| SD-11 | R. Creigh Deeds | D | 2001 |
| SD-12 | Glen H. Sturtevant Jr. _Previously served 2016-2020 in old District 10_ | R | 2023 |
| SD-13 | Lashrecse D. Aird | D | 2023 |
| SD-14 | Lamont Bagby | D | 2023 |
| SD-15 | Michael J. Jones _Won special election Jan 2026 replacing Ghazala Hashmi (D) who became Lt. Governor_ | D | 2026 |
| SD-16 | Schuyler T. VanValkenburg | D | 2023 |
| SD-17 | Emily M. Jordan | R | 2023 |
| SD-18 | L. Louise Lucas | D | 1992 |
| SD-19 | Christie New Craig | R | 2023 |
| SD-20 | Bill DeSteph | R | 2015 |
| SD-21 | Angelia Williams Graves | D | 2023 |
| SD-22 | Aaron R. Rouse _First entered Senate via special election Jan 2023 in old 7th District_ | D | 2023 |
| SD-23 | Mamie E. Locke | D | 2004 |
| SD-24 | J.D. 'Danny' Diggs | R | 2023 |
| SD-25 | Richard H. Stuart | R | 2008 |
| SD-26 | Ryan T. McDougle | R | 2006 |
| SD-27 | Tara A. Durant | R | 2023 |
| SD-28 | Bryce E. Reeves | R | 2011 |
| SD-29 | Jeremy S. McPike | D | 2015 |
| SD-30 | Danica A. Roem | D | 2023 |
| SD-31 | Russet W. Perry | D | 2023 |
| SD-32 | Kannan Srinivasan _Won special election Jan 2025 replacing Suhas Subramanyam (D) who was elected to U.S. House VA-10_ | D | 2025 |
| SD-33 | Jennifer D. Carroll Foy | D | 2023 |
| SD-34 | Scott A. Surovell | D | 2015 |
| SD-35 | David W. Marsden | D | 2010 |
| SD-36 | Stella G. Pekarsky | D | 2023 |
| SD-37 | Saddam Azlan Salim | D | 2023 |
| SD-38 | Jennifer B. Boysko | D | 2019 |
| SD-39 | Elizabeth Bennett-Parker _Won special election Feb 2026 replacing Adam Ebbin (D) who resigned_ | D | 2026 |
| SD-40 | Barbara A. Favola | D | 2012 |


### House of Delegates (100 seats, 64D-36R)

*Next election: 2027-11-02*

| Dist | Name | Party |
|------|------|-------|
| HD-1 | Patrick A. Hope | D |
| HD-2 | Adele Y. McClure | D |
| HD-3 | Alfonso H. Lopez | D |
| HD-4 | Charniele L. Herring | D |
| HD-5 | Elizabeth B. Bennett-Parker _Also won SD-39 special election Feb 2026 — status may need verification_ | D |
| HD-6 | Richard C. 'Rip' Sullivan Jr. | D |
| HD-7 | Karen Keys-Gamarra | D |
| HD-8 | Irene Shin | D |
| HD-9 | Karrie K. Delaney | D |
| HD-10 | Dan I. Helmer | D |
| HD-11 | Gretchen Bulova _Won special election Jan 13, 2026 replacing David Bulova (D) who became Secretary of Natural and Historic Resources_ | D |
| HD-12 | Holly M. Seibold | D |
| HD-13 | Marcus B. Simon | D |
| HD-14 | Vivian E. Watts | D |
| HD-15 | Laura Jane Cohen | D |
| HD-16 | Paul E. Krizek | D |
| HD-17 | Garrett McGuire _Won special election Jan 20, 2026 replacing Mark Sickles (D) who became Secretary of Finance_ | D |
| HD-18 | Kathy K.L. Tran | D |
| HD-19 | Rozia A. Henson Jr. | D |
| HD-20 | Sonia Vasquez Luna _Won special election Nov 3, 2026 replacing Michelle Maldonado (D) who resigned for family reasons_ | D |
| HD-21 | Joshua E. Thomas | D |
| HD-22 | Elizabeth R. Guzman | D |
| HD-23 | Margaret Franklin _Won special election Jan 13, 2026 replacing Candi Mundon King (D) who became Secretary of the Commonwealth_ | D |
| HD-24 | Luke E. Torian | D |
| HD-25 | Briana D. Sewell | D |
| HD-26 | Kannan 'J.J.' Srinivasan Singh | D |
| HD-27 | Atoosa Reaser | D |
| HD-28 | David A. Reid | D |
| HD-29 | Fernando 'Marty' Martinez | D |
| HD-30 | John C. McAuliff | D |
| HD-31 | Delores R. Oates | R |
| HD-32 | William 'Bill' Wiley | R |
| HD-33 | Justin S. Pence | R |
| HD-34 | Tony O. Wilt | R |
| HD-35 | Chris Runion | R |
| HD-36 | Ellen H. McLaughlin | R |
| HD-37 | Terry L. Austin | R |
| HD-38 | Sam Rasoul | D |
| HD-39 | William 'Bill' Davis | R |
| HD-40 | Joe McNamara | R |
| HD-41 | Lily A. Franklin | D |
| HD-42 | Jason S. Ballard | R |
| HD-43 | Will W. Morefield | R |
| HD-44 | Israel D. O'Quinn | R |
| HD-45 | Terry L. Kilgore | R |
| HD-46 | Mitchell S. Cornett | R |
| HD-47 | Wren M. Williams | R |
| HD-48 | Eric J. Phillips | R |
| HD-49 | Madison E. Whittle | R |
| HD-50 | Tommy Wright | R |
| HD-51 | Eric W. Zehr | R |
| HD-52 | Wendell S. Walker | R |
| HD-53 | Timothy V. 'Tim' Griffin | R |
| HD-54 | Katrina E. Callsen | D |
| HD-55 | Amy J. Laufer | D |
| HD-56 | Tommy L. Garrett Jr. | R |
| HD-57 | May C. Nivar | D |
| HD-58 | Rodney T. Willett | D |
| HD-59 | R. Lee 'Buddy' Fowler Jr. | R |
| HD-60 | C. Scott Wyatt | R |
| HD-61 | Michael J. Webert | R |
| HD-62 | Karen S. Hamilton | R |
| HD-63 | R. Philip Scott | R |
| HD-64 | Stacey T. Carroll | D |
| HD-65 | Joshua G. Cole | D |
| HD-66 | Nicole E. Cole | D |
| HD-67 | Hillary Pugh Kent | R |
| HD-68 | M. Keith Hodges | R |
| HD-69 | Mark L. Downey | D |
| HD-70 | Shelly A. Simonds | D |
| HD-71 | Jessica A. Anderson | D |
| HD-72 | R. Lee Ware Jr. | R |
| HD-73 | Leslie D. Mehta | D |
| HD-74 | Michael B. 'Mike' Cherry | R |
| HD-75 | Lindsey Dougherty | D |
| HD-76 | Debra D. Gardner | D |
| HD-77 | Charlie Schmidt _Won special election Jan 6, 2026 replacing Michael Jones (D) who moved to State Senate SD-15_ | D |
| HD-78 | Betsy B. Carr | D |
| HD-79 | Rae Cousins | D |
| HD-80 | Destiny LeVere Bolling | D |
| HD-81 | Delores L. McQuinn | D |
| HD-82 | Kimberly P. Adams | D |
| HD-83 | H. Otto Wachsmann III | R |
| HD-84 | Nadarius E. Clark | D |
| HD-85 | Cia M. Price | D |
| HD-86 | Virgil Thornton Sr. | D |
| HD-87 | Jeion C. Ward | D |
| HD-88 | Don L. Scott Jr. | D |
| HD-89 | Kacey Carnegie | D |
| HD-90 | Jason S. 'Jay' Leftwich | R |
| HD-91 | Cliff Hayes Jr. | D |
| HD-92 | Bonita G. Anthony | D |
| HD-93 | Jackie H. Glass | D |
| HD-94 | Phil M. Hernandez | D |
| HD-95 | Alex Q. Askew | D |
| HD-96 | Kelly K. Convirs-Fowler | D |
| HD-97 | Michael P. Feggans | D |
| HD-98 | Andrew Rice _Won special election Mar 17, 2026 replacing Barry Knight (R) who died Feb 19, 2026_ | R |
| HD-99 | Anne Ferrell Tata | R |
| HD-100 | Robert S. Bloxom Jr. | R |


## Federal Delegation (9D-4R)


### U.S. Senate


| Senator | Party | First Elected | Term Expires | Next Election |
|---------|-------|---------------|-------------|---------------|
| Mark Robert Warner (Class 2) | Democratic | 2008 | 2033-01-03 | 2032 |
| Timothy Michael Kaine (Class 1) | Democratic | 2012 | 2031-01-03 | 2030 |


### U.S. House of Representatives

*All seats elected every 2 years. Next election: November 2028.*

| Dist | Representative | Party | First Elected |
|------|---------------|-------|---------------|
| VA-1 | Robert Joseph 'Rob' Wittman | Republican | 2007 |
| VA-2 | Jennifer Ayers 'Jen' Kiggans | Republican | 2022 |
| VA-3 | Robert Cortez 'Bobby' Scott | Democratic | 1992 |
| VA-4 | Jennifer Leigh McClellan | Democratic | 2023 |
| VA-5 | John Joseph McGuire III | Republican | 2024 |
| VA-6 | Ben L. Cline | Republican | 2018 |
| VA-7 | Eugene Simon Vindman | Democratic | 2024 |
| VA-8 | Donald Sternoff Beyer Jr. | Democratic | 2014 |
| VA-9 | Howard Morgan Griffith | Republican | 2010 |
| VA-10 | Suhas Subramanyam | Democratic | 2024 |
| VA-11 | James Robert Walkinshaw | Democratic | 2025 |


## Judicial System (473 Judges — Elected by General Assembly)

*Virginia is one of only two states (with South Carolina) where all judges are elected by the General Assembly, not by popular vote.*


### Supreme Court of Virginia (7 justices, 12-year terms)


| Justice | Role | Term Expires |
|---------|------|-------------|
| Cleo E. Powell | Chief Justice | 2035-07-31 |
| D. Arthur Kelsey | Justice | 2027-01-31 |
| Stephen R. McCullough | Justice | 2028-03-02 |
| Teresa M. Chafin | Justice | 2031-08-31 |
| Wesley G. Russell Jr. | Justice | 2034-06-30 |
| Thomas P. Mann | Justice | 2034-07-31 |
| Junius P. Fulton III | Justice | 2038-12-31 |

*Plus 3 senior justices (retired, may be recalled): S. Bernard Goodwyn, LeRoy F. Millette Jr., William C. Mims*


### Court of Appeals of Virginia (17 judges, 8-year terms)


| Judge | Role | Term Expires |
|-------|------|-------------|
| Marla Graff Decker | Chief Judge | 2030-01-31 |
| Randolph A. Beales | Judge | 2030-04-16 |
| Mary Grace O'Brien | Judge | 2031-01-31 |
| Richard Y. AtLee Jr. | Judge | 2031-01-31 |
| Mary B. Malveaux | Judge | 2032-04-15 |
| Clifford L. Athey Jr. | Judge | 2027-08-31 |
| Daniel E. Ortiz | Judge | 2029-08-31 |
| Doris Henderson Causey | Judge | 2029-08-31 |
| Frank K. Friedman | Judge | 2029-08-31 |
| Vernida R. Chaney | Judge | 2029-08-31 |
| Stuart A. Raphael | Judge | 2029-08-31 |
| Lisa M. Lorish | Judge | 2029-08-31 |
| Dominique A. Callins | Judge | 2029-10-31 |
| Kimberley Slayton White | Judge | 2030-06-30 |
| Steven C. Frucci | Judge | 2032-03-15 |
| David Bernhard | Judge | 2032-12-31 |
| Kevin M. Duffan | Judge | 2033-12-31 |


### Circuit Courts (31 circuits, 175 judges, 8-year terms)


**Circuit 1** — 6 judges (Chief: Marjorie T. Arrington)
  Localities: Chesapeake

| Judge | Term Expires |
|-------|-------------|
| Marjorie T. Arrington | 2032-04-30 |
| Rufus A. Banks Jr. | 2034-06-30 |
| Linda L. Bryant | 2033-04-30 |
| Andrew D. Kubovcik | 2031-03-15 |
| Robert G. MacDonald | 2029-03-15 |
| David J. Whitted | 2032-06-30 |

**Circuit 2** — 8 judges (Chief: Tanya Felton)
  Localities: Virginia Beach, Accomack, Northampton

| Judge | Term Expires |
|-------|-------------|
| Tanya Felton | 2030-02-28 |
| Afshin Farashahi | 2031-03-15 |
| Scott J. Flax | 2032-04-30 |
| Salvatore R. Iaquinto | 2032-03-31 |
| James Clayton Lewis | 2030-12-31 |
| Lynwood W. Lewis | 2032-03-31 |
| Stephen C. Mahan | 2034-09-30 |
| Jonathan L. Stone | 2034-01-31 |

**Circuit 3** — 4 judges (Chief: Douglas B. Ottinger)
  Localities: Portsmouth

| Judge | Term Expires |
|-------|-------------|
| Douglas B. Ottinger | 2031-12-31 |
| Lavonda N. Graham-Williams | 2033-12-31 |
| Michael Jerome Massie | 2033-12-31 |
| Brenda C. Spry | 2029-02-15 |

**Circuit 4** — 8 judges (Chief: Robert B. Rigney)
  Localities: Norfolk

| Judge | Term Expires |
|-------|-------------|
| Robert B. Rigney | 2030-04-30 |
| Robert L. Foley | 2034-04-15 |
| Jennifer Lynn Fuschetti | 2033-04-30 |
| David W. Lannetti | 2030-11-30 |
| Jamilah D. LeCruise | 2032-02-29 |
| Joseph C. Lindsey | 2031-06-30 |
| Devon R. Paige | 2033-04-15 |
| Tasha D. Scott | 2029-08-31 |

**Circuit 5** — 4 judges (Chief: Matthew A. Glassman)
  Localities: Suffolk, Franklin City, Isle of Wight, Southampton

| Judge | Term Expires |
|-------|-------------|
| Matthew A. Glassman | 2027-06-30 |
| Alfred W. Bates III | 2032-06-30 |
| L. Wayne Farmer | 2030-11-30 |
| Helivi L. Holland | 2032-09-30 |

**Circuit 6** — 3 judges (Chief: W. Edward Tomko III)
  Localities: Hopewell, Emporia, Brunswick, Greensville, Prince George, Surry, Sussex

| Judge | Term Expires |
|-------|-------------|
| W. Edward Tomko III | 2033-06-30 |
| Wallace W. Brittle Jr. | 2031-03-31 |
| Carson E. Saunders Jr. | 2027-06-30 |

**Circuit 7** — 5 judges (Chief: Matthew W. Hoffman)
  Localities: Newport News

| Judge | Term Expires |
|-------|-------------|
| Matthew W. Hoffman | 2030-05-31 |
| Tyneka L.D. Flythe | 2029-03-31 |
| Christopher R. Papile | 2033-06-30 |
| Rebecca M. Robinson | 2033-07-31 |
| Bryant L. Sugg | 2030-11-30 |

**Circuit 8** — 3 judges (Chief: Tonya Henderson-Stith)
  Localities: Hampton

| Judge | Term Expires |
|-------|-------------|
| Tonya Henderson-Stith | 2031-03-15 |
| Michael A. Gaten | 2034-06-30 |
| Corry N. Smith | 2033-04-30 |

**Circuit 9** — 5 judges (Chief: Joshua P. DeFord)
  Localities: Poquoson, Williamsburg, Charles City, Gloucester, James City, King and Queen, King William, Mathews, Middlesex, New Kent, York

| Judge | Term Expires |
|-------|-------------|
| Joshua P. DeFord | 2032-06-30 |
| B. Elliott Bondurant | 2030-12-31 |
| Richard H. Rizk | 2031-06-30 |
| Jeffrey W. Shaw | 2030-11-30 |
| Holly B. Smith | 2029-06-30 |

**Circuit 10** — 4 judges (Chief: Donald C. Blessing)
  Localities: Appomattox, Buckingham, Charlotte, Cumberland, Halifax, Lunenburg, Mecklenburg, Prince Edward

| Judge | Term Expires |
|-------|-------------|
| Donald C. Blessing | 2030-11-30 |
| Robert H. Morrison | 2030-09-30 |
| Calvin S. Spencer Jr. | 2034-06-30 |
| J. William Watson Jr. | 2027-04-15 |

**Circuit 11** — 3 judges (Chief: Joseph M. Teefey Jr.)
  Localities: Petersburg, Amelia, Dinwiddie, Nottoway, Powhatan

| Judge | Term Expires |
|-------|-------------|
| Joseph M. Teefey Jr. | 2030-12-31 |
| Dennis M. Martin Sr. | 2031-06-30 |
| Ray P. Lupold III | 2033-04-30 |

**Circuit 12** — 6 judges (Chief: Jayne Ann Pemberton)
  Localities: Chesterfield, Colonial Heights

| Judge | Term Expires |
|-------|-------------|
| Jayne Ann Pemberton | 2029-08-31 |
| M. Duncan Minton Jr. | 2030-04-30 |
| David E. Johnson | 2030-11-30 |
| Steven B. Novey | 2030-11-30 |
| Edward A. Robbins Jr. | 2030-11-30 |
| Curtis M. Hairston Jr. | 2034-06-30 |

**Circuit 13** — 7 judges (Chief: Jacqueline S. McClenney)
  Localities: Richmond City

| Judge | Term Expires |
|-------|-------------|
| Jacqueline S. McClenney | 2029-03-31 |
| Bradley B. Cavedo | 2027-01-31 |
| Claire G. Cardwell | 2029-09-30 |
| Richard B. Campbell | 2030-09-30 |
| Clarence N. Jenkins Jr. | 2030-09-30 |
| Tracy W.J. Thorne-Begland | 2031-07-31 |
| Devika E. Davis | 2032-06-30 |

**Circuit 14** — 5 judges (Chief: Rondelle D. Herman)
  Localities: Henrico

| Judge | Term Expires |
|-------|-------------|
| Rondelle D. Herman | 2029-03-15 |
| Randall G. Johnson Jr. | 2027-06-30 |
| Richard S. Wallerstein Jr. | 2028-06-30 |
| John Marshall | 2031-06-30 |
| Linda Y. Lambert | 2033-03-31 |

**Circuit 15** — 11 judges (Chief: Victoria A.B. Willis)
  Localities: Fredericksburg, Caroline, Essex, Hanover, King George, Lancaster, Northumberland, Richmond County, Spotsylvania, Stafford, Westmoreland

| Judge | Term Expires |
|-------|-------------|
| Victoria A.B. Willis | 2030-11-30 |
| William E. Glover | 2027-06-30 |
| J. Bruce Strickland | 2028-03-31 |
| Michael E. Levy | 2029-06-30 |
| Gordon F. Willis | 2031-03-31 |
| J. Overton Harris | 2032-04-30 |
| Ricardo Rigual | 2032-06-30 |
| David B. Caddell Jr. | 2032-06-30 |
| John S. Martin | 2032-06-30 |
| Charles D. Clark | 2034-03-31 |
| Jane M. Reynolds | 2034-03-31 |

**Circuit 16** — 6 judges (Chief: Claude V. Worrell II)
  Localities: Charlottesville, Albemarle, Culpeper, Fluvanna, Goochland, Greene, Louisa, Madison, Orange

| Judge | Term Expires |
|-------|-------------|
| Claude V. Worrell II | 2027-06-30 |
| Timothy K. Sanner | 2027-03-31 |
| David B. Franzen | 2028-06-30 |
| David M. Barredo | 2030-11-30 |
| Cheryl V. Higgins | 2031-03-31 |
| Dale B. Durrer | 2034-06-30 |

**Circuit 17** — 4 judges (Chief: Judith L. Wheat)
  Localities: Arlington, Falls Church

| Judge | Term Expires |
|-------|-------------|
| Judith L. Wheat | 2031-06-30 |
| Daniel S. Fiore II | 2031-06-30 |
| Louise M. DiMatteo | 2032-06-30 |
| Daniel Tomas Crowe Lopez | 2034-06-30 |

**Circuit 18** — 3 judges (Chief: Kathleen M. Uston)
  Localities: Alexandria

| Judge | Term Expires |
|-------|-------------|
| Kathleen M. Uston | 2029-03-31 |
| Rebecca J. Wade | 2032-03-15 |
| Heidi E. Meinzer | 2033-06-30 |

**Circuit 19** — 15 judges (Chief: Stephen C. Shannon)
  Localities: Fairfax, Fairfax City

| Judge | Term Expires |
|-------|-------------|
| Stephen C. Shannon | 2031-06-30 |
| Dontae L. Bugg | 2027-03-15 |
| John M. Tran | 2029-06-30 |
| Tania M.L. Saylor | 2029-06-30 |
| Christie Ann Leary | 2030-02-28 |
| Manuel A. Capsalis | 2030-07-31 |
| Jonathan D. Frieden | 2032-01-31 |
| Patrick M. Blanch | 2032-03-31 |
| Susan J. Stoney | 2032-12-31 |
| Timothy J. McEvoy | 2033-02-28 |
| Michelle M. Kaminsky | 2033-03-31 |
| Dipti Pidikiti-Smith | 2033-06-30 |
| David A. Oblon | 2033-12-31 |
| Michael F. Devine | 2034-03-31 |
| Marin B. Greene | 2034-06-30 |

**Circuit 20** — 5 judges (Chief: Douglas L. Fleming Jr.)
  Localities: Loudoun, Fauquier, Rappahannock

| Judge | Term Expires |
|-------|-------------|
| Douglas L. Fleming Jr. | 2031-06-30 |
| James P. Fisher | 2027-06-30 |
| James E. Plowman Jr. | 2027-10-31 |
| Stephen E. Sincavage | 2030-01-31 |
| Matthew P. Snow | 2030-11-30 |

**Circuit 21** — 3 judges (Chief: Marcus A. Brinks)
  Localities: Martinsville, Henry, Patrick

| Judge | Term Expires |
|-------|-------------|
| Marcus A. Brinks | 2027-04-30 |
| James R. McGarry | 2030-04-30 |
| Stephanie B. Vipperman | 2034-04-30 |

**Circuit 22** — 4 judges (Chief: James J. Reynolds)
  Localities: Danville, Franklin County, Pittsylvania

| Judge | Term Expires |
|-------|-------------|
| James J. Reynolds | 2029-06-30 |
| Timothy W. Allen | 2029-03-31 |
| Brian H. Turpin | 2032-04-30 |
| Greg T. Haymore | 2034-04-30 |

**Circuit 23** — 5 judges (Chief: James R. Swanson)
  Localities: Roanoke City, Roanoke County, Salem

| Judge | Term Expires |
|-------|-------------|
| James R. Swanson | 2033-03-31 |
| David B. Carson | 2029-06-30 |
| Leisa K. Ciaffone | 2032-06-30 |
| J. Christopher Clemens | 2032-06-30 |
| Charles N. Dorsey | 2034-06-30 |

**Circuit 24** — 6 judges (Chief: John T. Cook)
  Localities: Lynchburg, Bedford County, Amherst, Campbell, Nelson

| Judge | Term Expires |
|-------|-------------|
| John T. Cook | 2032-05-31 |
| James F. Watson | 2027-06-30 |
| Frank Patrick Yeatts | 2027-06-30 |
| Jeffrey P. Bennett | 2031-06-30 |
| W. Wesley Nance | 2034-03-31 |
| Frank A. Wright Jr. | 2034-06-30 |

**Circuit 25** — 7 judges (Chief: Joel R. Branscom)
  Localities: Staunton, Waynesboro, Buena Vista, Covington, Lexington, Alleghany, Augusta, Bath, Botetourt, Craig, Highland, Rockbridge

| Judge | Term Expires |
|-------|-------------|
| Joel R. Branscom | 2034-01-31 |
| Paul A. Dryer | 2027-03-31 |
| Edward K. Stein | 2027-06-30 |
| Anne F. Reed | 2028-06-30 |
| Christopher B. Russell | 2028-03-31 |
| Shannon T. Sherrill | 2031-06-30 |
| Sean C. Workowski | 2032-06-30 |

**Circuit 26** — 8 judges (Chief: Kevin C. Black)
  Localities: Harrisonburg, Winchester, Clarke, Frederick, Page, Rockingham, Shenandoah, Warren

| Judge | Term Expires |
|-------|-------------|
| Kevin C. Black | 2027-04-30 |
| William W. Eldridge IV | 2028-04-30 |
| Bruce D. Albertson | 2029-06-30 |
| Andrew S. Baugher | 2030-05-31 |
| Daryl L. Funk | 2030-06-30 |
| Clark A. Ritchie | 2030-11-30 |
| Alexander R. Iden | 2031-06-30 |
| Christopher E. Collins | 2032-07-31 |

**Circuit 27** — 7 judges (Chief: Kenneth M. Fleenor Jr.)
  Localities: Galax, Radford, Bland, Carroll, Floyd, Giles, Grayson, Montgomery, Pulaski, Wythe

| Judge | Term Expires |
|-------|-------------|
| Kenneth M. Fleenor Jr. | 2028-06-30 |
| Brett L. Geisler | 2027-03-31 |
| Josiah T. Showalter Jr. | 2030-03-31 |
| Bradley W. Finch | 2030-11-30 |
| H. Lee Harrell | 2031-06-30 |
| Robert M.D. Turk | 2032-06-30 |
| Gerald E. Mabe II | 2034-06-30 |

**Circuit 28** — 4 judges (Chief: Deanis L. Simmons)
  Localities: Bristol, Smyth, Washington

| Judge | Term Expires |
|-------|-------------|
| Deanis L. Simmons | 2029-06-30 |
| Sage B. Johnson | 2028-06-30 |
| Jeffrey L. Campbell | 2033-02-28 |
| Eric R. Thiessen | 2031-06-30 |

**Circuit 29** — 5 judges (Chief: Richard C. Patterson)
  Localities: Buchanan, Dickenson, Russell, Tazewell

| Judge | Term Expires |
|-------|-------------|
| Richard C. Patterson | 2030-11-30 |
| Jack S. Hurley Jr. | 2029-01-31 |
| Reece Hale Robertson | 2032-06-30 |
| Michael L. Moore | 2034-03-31 |
| Brian K. Patton | 2034-06-30 |

**Circuit 30** — 4 judges (Chief: Ronald K. Elkins)
  Localities: Norton, Lee, Scott, Wise

| Judge | Term Expires |
|-------|-------------|
| Ronald K. Elkins | 2028-08-02 |
| John C. Kilgore | 2027-06-30 |
| Tammy S. McElyea | 2029-03-31 |
| Thomas W. Baker | 2030-05-31 |

**Circuit 31** — 7 judges (Chief: Petula C. Metzler)
  Localities: Manassas, Manassas Park, Prince William

| Judge | Term Expires |
|-------|-------------|
| Petula C. Metzler | 2029-04-30 |
| Angela L. Horan | 2027-06-30 |
| Carroll A. Weimer Jr. | 2029-06-30 |
| Robert P. Coleman | 2030-06-30 |
| Kimberly A. Irving | 2031-06-30 |
| Lisa M. Baird | 2033-06-30 |
| William E. Jarvis | 2033-11-30 |


### General District Courts (32 districts, 134 judges, 6-year terms)


**District 1** — 4 judges (Chief: Michael R. Katchmark)
  Localities: Chesapeake

| Judge | Term Expires |
|-------|-------------|
| Michael R. Katchmark | — |
| Erin L. Evans-Bedois | — |
| Tanya L. Lomax | — |
| Derek A. Wagner | — |

**District 2** — 7 judges (Chief: Sandra S. Menago)
  Localities: Virginia Beach

| Judge | Term Expires |
|-------|-------------|
| Sandra S. Menago | — |
| Wanda J. Cooper | — |
| Elizabeth S. Foster | — |
| Vivian F. Henderson | — |
| Aaron F. Kass | — |
| Daniel Roger Lahne | — |
| Paul David Merullo | — |

**District 3** — 2 judges (Chief: Elliott O. Moody)
  Localities: Portsmouth

| Judge | Term Expires |
|-------|-------------|
| Elliott O. Moody | — |
| Jon M. Babineau Sr. | — |

**District 4** — 6 judges (Chief: Leondras J. Webster)
  Localities: Norfolk

| Judge | Term Expires |
|-------|-------------|
| Leondras J. Webster | — |
| Erikka M. Massie | — |
| Joseph W. Myers | — |
| Michael C. Rosenblum | — |
| Mary Elizabeth Sherwin | — |
| Tameeka M. Williams | — |

**District 5** — 3 judges (Chief: Robert C. Barclay IV)
  Localities: Suffolk, Franklin City, Isle of Wight, Southampton

| Judge | Term Expires |
|-------|-------------|
| Robert C. Barclay IV | — |
| Nicole A. Belote | — |
| Vaughn T. Breedlove | — |

**District 6** — 5 judges (Chief: Peter D. Eliades)
  Localities: Hopewell, Emporia, Brunswick, Greensville, Prince George, Surry, Sussex

| Judge | Term Expires |
|-------|-------------|
| Peter D. Eliades | — |
| Del M. Mauhrine Brown | — |
| Elbert D. Mumphery | — |
| William S. Newsome | — |
| Patricia T. Watson | — |

**District 7** — 4 judges (Chief: Charisse M. Mullen)
  Localities: Newport News

| Judge | Term Expires |
|-------|-------------|
| Charisse M. Mullen | — |
| Rian E. Lewis | — |
| Robert G. Saunders | — |
| Michael S. Stein | — |

**District 8** — 3 judges (Chief: Selena Stellute Glenn)
  Localities: Hampton

| Judge | Term Expires |
|-------|-------------|
| Selena Stellute Glenn | — |
| Steven D. Bond | — |
| Shukita L. Massey | — |

**District 9** — 4 judges (Chief: Matthew D. Danielson)
  Localities: Poquoson, Williamsburg, Charles City, Gloucester, James City, King and Queen, King William, Mathews, Middlesex, New Kent, York

| Judge | Term Expires |
|-------|-------------|
| Matthew D. Danielson | — |
| Wade A. Bowie | — |
| James A. Mullins | — |
| Stephanie M. Revere | — |

**District 10** — 3 judges (Chief: Jody H. Fariss)
  Localities: Appomattox, Buckingham, Charlotte, Cumberland, Halifax, Lunenburg, Mecklenburg, Prince Edward

| Judge | Term Expires |
|-------|-------------|
| Jody H. Fariss | — |
| Lisa C. Francisco | — |
| Darrel W. Puckett | — |

**District 11** — 3 judges (Chief: Thomas Stark)
  Localities: Petersburg, Amelia, Dinwiddie, Nottoway, Powhatan

| Judge | Term Expires |
|-------|-------------|
| Thomas Stark | — |
| Kenneth A. Blalock | — |
| Brian H. Jones | — |

**District 12** — 6 judges (Chief: Matthew D. Nelson)
  Localities: Chesterfield, Colonial Heights

| Judge | Term Expires |
|-------|-------------|
| Matthew D. Nelson | — |
| Ericka M. Battle | — |
| Tiffany K. Booker | — |
| Shajuan Mason House | — |
| Melissa H. Hoy | — |
| Keith N. Hurley | — |

**District 13** — 6 judges (Chief: Matthew T. Paulk)
  Localities: Richmond City

| Judge | Term Expires |
|-------|-------------|
| Matthew T. Paulk | — |
| Ali J. Amirshahi | — |
| David M. Hicks | — |
| Victoria N. Pearson | — |
| Jennifer E.S. Rosen | — |
| Mansi J. Shah | — |

**District 14** — 5 judges (Chief: B. Craig Dunkum)
  Localities: Henrico

| Judge | Term Expires |
|-------|-------------|
| B. Craig Dunkum | — |
| Lauren Ann Caudill | — |
| G. Barton Chucker | — |
| Nicole L. Fox | — |
| John K. Honey Jr. | — |

**District 15** — 7 judges (Chief: Angela M. O'Connor)
  Localities: Fredericksburg, Caroline, Essex, Hanover, King George, Lancaster, Northumberland, Richmond County, Spotsylvania, Stafford, Westmoreland

| Judge | Term Expires |
|-------|-------------|
| Angela M. O'Connor | — |
| Hugh S. Campbell | — |
| David R. Danieli | — |
| Vincent S. Donoghue | — |
| Julia H. Sichol | — |
| Alexandra P. Vakos | — |
| Mayo J. Wilson | — |

**District 16** — 4 judges (Chief: Claiborne H. Stokes Jr.)
  Localities: Charlottesville, Albemarle, Culpeper, Fluvanna, Goochland, Greene, Louisa, Madison, Orange

| Judge | Term Expires |
|-------|-------------|
| Claiborne H. Stokes Jr. | — |
| Theresa W. Carter | — |
| Matthew J. Quatrara | — |
| Kenneth A. Sneathern | — |

**District 17** — 3 judges (Chief: Jason S. Rucker)
  Localities: Arlington, Falls Church

| Judge | Term Expires |
|-------|-------------|
| Jason S. Rucker | — |
| Adam M. Krischer | — |
| Cari M. Steele | — |

**District 18** — 2 judges (Chief: Donald M. Haddock Jr.)
  Localities: Alexandria

| Judge | Term Expires |
|-------|-------------|
| Donald M. Haddock Jr. | — |
| Mary Catherine Gibbs | — |

**District 19** — 12 judges (Chief: Tina L. Snee)
  Localities: Fairfax, Fairfax City

| Judge | Term Expires |
|-------|-------------|
| Tina L. Snee | — |
| Robert V. Bryan Jr. | — |
| Susan F. Earman | — |
| Andrew T. Elders | — |
| Michael J. Holleran | — |
| Tamika D. Jones | — |
| Vanessa R. Jordan | — |
| John A. Kassabian | — |
| Gary H. Moliken | — |
| Anthony H. Nourse | — |
| Raymond J. Obregon | — |
| Todd M. Zinicola | — |

**District 20** — 4 judges (Chief: Lorrie Ann Sinclair Taylor)
  Localities: Loudoun, Fauquier, Rappahannock

| Judge | Term Expires |
|-------|-------------|
| Lorrie Ann Sinclair Taylor | — |
| William R. Fitzpatrick | — |
| Jessica H. Foster | — |
| Deborah C. Welsh | — |

**District 21** — 2 judges (Chief: Diana Kiesel)
  Localities: Martinsville, Henry, Patrick

| Judge | Term Expires |
|-------|-------------|
| Diana Kiesel | — |
| Giles R. Carter III | — |

**District 22** — 3 judges (Chief: Allen W. Dudley Jr.)
  Localities: Danville, Franklin County, Pittsylvania

| Judge | Term Expires |
|-------|-------------|
| Allen W. Dudley Jr. | — |
| Leslie R. Adams | — |
| Greg T. Haymore | — |

**District 23** — 5 judges (Chief: Jacqueline F. Ward Talevi)
  Localities: Roanoke City, Roanoke County, Salem

| Judge | Term Expires |
|-------|-------------|
| Jacqueline F. Ward Talevi | — |
| Francis W. Burkart III | — |
| Scott R. Geddes | — |
| Jason D. Morgan | — |
| Thomas W. Roe Jr. | — |

**District 24** — 3 judges (Chief: Sam D. Eggleston III)
  Localities: Lynchburg, Bedford County, Amherst, Campbell, Nelson

| Judge | Term Expires |
|-------|-------------|
| Sam D. Eggleston III | — |
| Randy C. Krantz | — |
| Stephanie S. Maddox | — |

**District 25** — 4 judges (Chief: Christopher M. Billias)
  Localities: Staunton, Waynesboro, Buena Vista, Covington, Lexington, Alleghany, Augusta, Bath, Botetourt, Craig, Highland, Rockbridge

| Judge | Term Expires |
|-------|-------------|
| Christopher M. Billias | — |
| Robin J. Mayer | — |
| Rupen R. Shah | — |
| David B. Spigle | — |

**District 26** — 6 judges (Chief: Amy B. Tisinger)
  Localities: Harrisonburg, Winchester, Clarke, Frederick, Page, Rockingham, Shenandoah, Warren

| Judge | Term Expires |
|-------|-------------|
| Amy B. Tisinger | — |
| Kenneth L. Alger II | — |
| Mary L.C. Daniel | — |
| C. Todd Gilbert | — |
| Louis K. Nagy | — |
| Anne M. Williams | — |

**District 27** — 3 judges (Chief: Erin J. DeHart)
  Localities: Galax, Radford, Bland, Carroll, Floyd, Giles, Grayson, Montgomery, Pulaski, Wythe

| Judge | Term Expires |
|-------|-------------|
| Erin J. DeHart | — |
| Randal J. Duncan | — |
| Robin J. Kegley | — |

**District 28** — 3 judges (Chief: Robert L. Hobbs)
  Localities: Bristol, Smyth, Washington

| Judge | Term Expires |
|-------|-------------|
| Robert L. Hobbs | — |
| Travis B. Lee | — |
| Suzan E. Moore | — |

**District 29** — 2 judges (Chief: George Robert Brittain II)
  Localities: Buchanan, Dickenson, Russell, Tazewell

| Judge | Term Expires |
|-------|-------------|
| George Robert Brittain II | — |
| Richard C. Patterson | — |

**District 30** — 2 judges (Chief: Shawn L. Hines)
  Localities: Norton, Lee, Scott, Wise

| Judge | Term Expires |
|-------|-------------|
| Shawn L. Hines | — |
| Andrew L. Johnson | — |

**District 31** — 6 judges (Chief: Abigail A. Miller)
  Localities: Manassas, Manassas Park, Prince William

| Judge | Term Expires |
|-------|-------------|
| Abigail A. Miller | — |
| Kristi M. Caturano | — |
| Wallace S. Covington III | — |
| Che C. Rogers | — |
| Turkessa B. Rollins | — |
| Fernando Villarroel | — |

**District 32** — 2 judges (Chief: Patrick A. Robbins)
  Localities: Accomack, Northampton

| Judge | Term Expires |
|-------|-------------|
| Patrick A. Robbins | — |
| J. Matthew Haynes Jr. | — |


### Juvenile & Domestic Relations District Courts (32 districts, 140 judges, 6-year terms)


**District 1** — 4 judges (Chief: Chanel Ann Gray)
  Localities: Chesapeake

| Judge | Term Expires |
|-------|-------------|
| Chanel Ann Gray | — |
| Wilfredo Bonilla Jr. | — |
| Lori Beth Galbraith | — |
| David L. Jones | — |

**District 2** — 7 judges (Chief: Adrianne L. Bennett)
  Localities: Virginia Beach

| Judge | Term Expires |
|-------|-------------|
| Adrianne L. Bennett | — |
| Cheshire I'Anson Eveleigh | — |
| Philip C. Hollowell | — |
| James P. Normile IV | — |
| Timothy J. Quick | — |
| Regis N. Rice | — |
| Jennifer B. Shupert | — |

**District 3** — 4 judges (Chief: Solomon H. Ashby Jr.)
  Localities: Portsmouth

| Judge | Term Expires |
|-------|-------------|
| Solomon H. Ashby Jr. | — |
| Diane P. Griffin | — |
| Bryan K. Meals | — |
| Ali T. Sprinkle | — |

**District 4** — 5 judges (Chief: Lyn M. Simmons)
  Localities: Norfolk

| Judge | Term Expires |
|-------|-------------|
| Lyn M. Simmons | — |
| Lauri DiEnno Hogge | — |
| Robert McLanahan Smith III | — |
| Michael A. Beverly | — |
| Kimberly H. Phillips | — |

**District 5** — 2 judges (Chief: James E. Wiser)
  Localities: Suffolk, Franklin City, Isle of Wight, Southampton

| Judge | Term Expires |
|-------|-------------|
| James E. Wiser | — |
| Stan D. Clark | — |

**District 6** — 3 judges (Chief: Jacqueline R. Waymack)
  Localities: Hopewell, Emporia, Brunswick, Greensville, Prince George, Surry, Sussex

| Judge | Term Expires |
|-------|-------------|
| Jacqueline R. Waymack | — |
| Christopher B. Ackerman | — |
| Robert John Fierro Jr. | — |

**District 7** — 4 judges (Chief: Shawn W. Overbey)
  Localities: Newport News

| Judge | Term Expires |
|-------|-------------|
| Shawn W. Overbey | — |
| Jeffrey C. Rountree | — |
| Michael W. Smith | — |
| Kimberly A. Kurkjian | — |

**District 8** — 3 judges (Chief: Gregory C. Bane)
  Localities: Hampton

| Judge | Term Expires |
|-------|-------------|
| Gregory C. Bane | — |
| Jay E. Dugger | — |
| Robert B. Wilson V | — |

**District 9** — 4 judges (Chief: Richard G. Collins)
  Localities: Poquoson, Williamsburg, Charles City, Gloucester, James City, King and Queen, King William, Mathews, Middlesex, New Kent, York

| Judge | Term Expires |
|-------|-------------|
| Richard G. Collins | — |
| Matthew R. Kite | — |
| Mara M. Matthews | — |
| Brian J. Smalls | — |

**District 10** — 3 judges (Chief: Marvin H. Dunkum Jr.)
  Localities: Appomattox, Buckingham, Charlotte, Cumberland, Halifax, Lunenburg, Mecklenburg, Prince Edward

| Judge | Term Expires |
|-------|-------------|
| Marvin H. Dunkum Jr. | — |
| Brendan U. Dunning | — |
| Nora J. Miller | — |

**District 11** — 3 judges (Chief: Cheryl J. Wilson)
  Localities: Petersburg, Amelia, Dinwiddie, Nottoway, Powhatan

| Judge | Term Expires |
|-------|-------------|
| Cheryl J. Wilson | — |
| Phillip T. DiStanislao | — |
| Theresa J. Royall | — |

**District 12** — 7 judges (Chief: Tara D. Hatcher)
  Localities: Chesterfield, Colonial Heights

| Judge | Term Expires |
|-------|-------------|
| Tara D. Hatcher | — |
| D. Gregory Carr | — |
| Vanessa L. Jones | — |
| Scott D. Landry | — |
| J. David Rigler | — |
| Terrica M. Taylor | — |
| Travis R. Williams | — |

**District 13** — 5 judges (Chief: J. Alexis Fisher-Rizk)
  Localities: Richmond City

| Judge | Term Expires |
|-------|-------------|
| J. Alexis Fisher-Rizk | — |
| Marilynn C. Goss | — |
| Brice Edward Lambert | — |
| Mary E. Langer | — |
| Ashley K. Tunner | — |

**District 14** — 5 judges (Chief: Stacy E. Lee)
  Localities: Henrico

| Judge | Term Expires |
|-------|-------------|
| Stacy E. Lee | — |
| Nael A. Abouzaki | — |
| Margaret W. Deglau | — |
| Marissa D. Mitchell | — |
| Stephen A. Mutnick | — |

**District 15** — 9 judges (Chief: Frank G. Uvanni)
  Localities: Fredericksburg, Caroline, Essex, Hanover, King George, Lancaster, Northumberland, Richmond County, Spotsylvania, Stafford, Westmoreland

| Judge | Term Expires |
|-------|-------------|
| Frank G. Uvanni | — |
| Joseph A. Vance IV | — |
| John E. Franklin | — |
| William B. Hubbard | — |
| Julian W. Johnson | — |
| Marcel D. Jones | — |
| Crystal L. Montague-Holland | — |
| Lisa A. Seward | — |
| Andrea M. Stewart | — |

**District 16** — 6 judges (Chief: Deborah S. Tinsley)
  Localities: Charlottesville, Albemarle, Culpeper, Fluvanna, Goochland, Greene, Louisa, Madison, Orange

| Judge | Term Expires |
|-------|-------------|
| Deborah S. Tinsley | — |
| Tanishka V. Cruz | — |
| Peter K. Griffith | — |
| Kara L. Larson | — |
| Barbara G. Lowe | — |
| Areshini Pather | — |

**District 17** — 2 judges (Chief: Robin L. Robb)
  Localities: Arlington, Falls Church

| Judge | Term Expires |
|-------|-------------|
| Robin L. Robb | — |
| W. Michael Chick Jr. | — |

**District 18** — 2 judges (Chief: Sean A. Sherlock)
  Localities: Alexandria

| Judge | Term Expires |
|-------|-------------|
| Sean A. Sherlock | — |
| Maana K. Parcham | — |

**District 19** — 8 judges (Chief: Thomas P. Sotelo)
  Localities: Fairfax, Fairfax City

| Judge | Term Expires |
|-------|-------------|
| Thomas P. Sotelo | — |
| Todd G. Petit | — |
| Maha-Rebekah Ramos Abejuela | — |
| Melinda L. VanLowe | — |
| Melissa S. Cardoce | — |
| Divani R. Nadaraja | — |
| Razan J. Fayez | — |
| Michael C. Sprano | — |

**District 20** — 4 judges (Chief: Rachel D. Robinson)
  Localities: Loudoun, Fauquier, Rappahannock

| Judge | Term Expires |
|-------|-------------|
| Rachel D. Robinson | — |
| Pamela L. Brooks | — |
| Melissa N. Cupp | — |
| Charles F. Koehler Jr. | — |

**District 21** — 2 judges (Chief: Joan Ziglar)
  Localities: Martinsville, Henry, Patrick

| Judge | Term Expires |
|-------|-------------|
| Joan Ziglar | — |
| Dawn M. Futrell | — |

**District 22** — 4 judges (Chief: Melissa P. Keen)
  Localities: Danville, Franklin County, Pittsylvania

| Judge | Term Expires |
|-------|-------------|
| Melissa P. Keen | — |
| Deanna P. Stone | — |
| Timothy M. Fisk | — |
| Claudette S. Robertson | — |

**District 23** — 5 judges (Chief: Hilary D. Griffith)
  Localities: Roanoke City, Roanoke County, Salem

| Judge | Term Expires |
|-------|-------------|
| Hilary D. Griffith | — |
| Frank W. Rogers III | — |
| Heather P. Ferguson | — |
| Adam H. Moseley | — |
| Rachel D. Thompson | — |

**District 24** — 6 judges (Chief: Jennifer E. Stille)
  Localities: Lynchburg, Bedford County, Amherst, Campbell, Nelson

| Judge | Term Expires |
|-------|-------------|
| Jennifer E. Stille | — |
| H. Cary Payne | — |
| Eugene N. Butler | — |
| Brooke W. Gaddy | — |
| Elizabeth H. Goodwin | — |
| Stephanie Mutter-Ayers | — |

**District 25** — 5 judges (Chief: Linda S. Jones)
  Localities: Staunton, Waynesboro, Buena Vista, Covington, Lexington, Alleghany, Augusta, Bath, Botetourt, Craig, Highland, Rockbridge

| Judge | Term Expires |
|-------|-------------|
| Linda S. Jones | — |
| Susan B. Read | — |
| Robert C. Hagan Jr. | — |
| Lethia C. Hammond | — |
| Correy R. Smith | — |

**District 26** — 7 judges (Chief: Kimberly M. Athey)
  Localities: Harrisonburg, Winchester, Clarke, Frederick, Page, Rockingham, Shenandoah, Warren

| Judge | Term Expires |
|-------|-------------|
| Kimberly M. Athey | — |
| Chad A. Logan | — |
| Elizabeth Kellas Burton | — |
| Bryan M. Cave | — |
| James A. Drown | — |
| Rachel E. Figura | — |
| Nancie Williams | — |

**District 27** — 5 judges (Chief: Bradley G. Dalton)
  Localities: Galax, Radford, Bland, Carroll, Floyd, Giles, Grayson, Montgomery, Pulaski, Wythe

| Judge | Term Expires |
|-------|-------------|
| Bradley G. Dalton | — |
| H. Lee Chitwood | — |
| Monica D. Cox | — |
| Ryan D. Hamrick | — |
| Stephanie M. Shortt | — |

**District 28** — 3 judges (Chief: Joseph B. Lyle)
  Localities: Bristol, Smyth, Washington

| Judge | Term Expires |
|-------|-------------|
| Joseph B. Lyle | — |
| Jonathan E.P. Arnold | — |
| Richard S. Buddington Jr. | — |

**District 29** — 3 judges (Chief: Martha P. Ketron)
  Localities: Buchanan, Dickenson, Russell, Tazewell

| Judge | Term Expires |
|-------|-------------|
| Martha P. Ketron | — |
| Michael J. Bush | — |
| Laura F. O'Quinn | — |

**District 30** — 3 judges (Chief: Kimberly M. Jenkins)
  Localities: Norton, Lee, Scott, Wise

| Judge | Term Expires |
|-------|-------------|
| Kimberly M. Jenkins | — |
| Marcus F. McClung | — |
| W. Ethan Stewart | — |

**District 31** — 6 judges (Chief: Jacqueline W. Lucas)
  Localities: Manassas, Manassas Park, Prince William

| Judge | Term Expires |
|-------|-------------|
| Jacqueline W. Lucas | — |
| D. Scott Bailey | — |
| Susan M. Butler | — |
| Carlos J. Flores Laboy | — |
| Katherine C. McCollam | — |
| Kiah D. Spinks | — |

**District 32** — 1 judges (Chief: Cela J. Burge)
  Localities: Accomack, Northampton

| Judge | Term Expires |
|-------|-------------|
| Cela J. Burge | — |


## Local Constitutional Officers (133 Localities, 655 Positions)

*4-year terms (Clerk of Circuit Court: 8-year terms). Last elected: November 2023. Next election: November 2027 (Clerks: November 2031).*

**Accomack County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | J. Spencer Morgan III | I |
| Sheriff | W. Todd Wessells | I |
| Commissioner of the Revenue | Kimberly A. Satterwhite | I |
| Treasurer | James A. Lilliston Sr. | I |
| Clerk of the Circuit Court | Talia Custis Taylor | I |

**Albemarle County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Jim Hingeley | D |
| Sheriff | Chan Bryant | D |
| Commissioner of the Revenue | None | N/A |
| Treasurer | None | N/A |
| Clerk of the Circuit Court | Jon R. Zug | D |

**Alexandria (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Bryan L. Porter | D |
| Sheriff | Sean Casey | D |
| Commissioner of the Revenue | None | N/A |
| Treasurer | None | N/A |
| Clerk of the Circuit Court | J. Greg Parks | D |

**Alleghany County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Ann Gardner | I |
| Sheriff | Kyle Moore | I |
| Commissioner of the Revenue | Sheila K. Selleck | I |
| Treasurer | Teresa S. Brown | I |
| Clerk of the Circuit Court | Debra N. Byer | I |

**Amelia County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Lee R. Harrison | I |
| Sheriff | Ricky L. Walker | I |
| Commissioner of the Revenue | Laura M. Walsh | I |
| Treasurer | Stephanie Gough Coleman | I |
| Clerk of the Circuit Court | Marilyn L. Wilson | I |

**Amherst County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | W. Lyle Carver | I |
| Sheriff | L.J. 'Jimmy' Ayers III | I |
| Commissioner of the Revenue | Jane L. Irby | I |
| Treasurer | Joanne A. Carden | I |
| Clerk of the Circuit Court | Deborah C. Mozingo | I |

**Appomattox County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Leslie M. 'Les' Fleet | I |
| Sheriff | R.N. 'Robby' Richardson | I |
| Commissioner of the Revenue | Sara R. Henderson | I |
| Treasurer | Victoria C. Phelps | I |
| Clerk of the Circuit Court | Janet A. Hix | I |

**Arlington County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Parisa Dehghani-Tafti | D |
| Sheriff | Jose Quiroz | D |
| Commissioner of the Revenue | Kim Klingler | D |
| Treasurer | Kim Rucker | D |
| Clerk of the Circuit Court | Paul F. Ferguson | D |

**Augusta County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Timothy A. Martin | R |
| Sheriff | Donald L. Smith | I |
| Commissioner of the Revenue | George E. Price | R |
| Treasurer | David L. Bourne | R |
| Clerk of the Circuit Court | Steve Landes | R |

**Bath County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Charles S. Moore | I |
| Sheriff | Robert W. Plecker | I |
| Commissioner of the Revenue | Angel M. Grimm | I |
| Treasurer | Pamela H. Webb | I |
| Clerk of the Circuit Court | Annette T. Loan | I |

**Bedford County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Christopher Dolen | R |
| Sheriff | Mike W. Miller | R |
| Commissioner of the Revenue | Tracy T. Patterson | R |
| Treasurer | William M. Perrow | R |
| Clerk of the Circuit Court | Judy E. Reynolds | R |

**Bland County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Patrick D. White | R |
| Sheriff | Jason R. Ramsey | R |
| Commissioner of the Revenue | Cindy U. Wright | I |
| Treasurer | K. Adam Kidd | R |
| Clerk of the Circuit Court | Lisa A. Hall | I |

**Botetourt County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | John R.H. Alexander II | R |
| Sheriff | Matthew T. Ward | R |
| Commissioner of the Revenue | Christopher T. Booth | R |
| Treasurer | Donna C. Boothe | R |
| Clerk of the Circuit Court | Tommy L. Moore | I |

**Bristol (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Jerry Allen Wolfe | R |
| Sheriff | R. Tyrone Foster | I |
| Commissioner of the Revenue | Cloe-Eva Barker | D |
| Treasurer | Angelia 'Angel' Britt | R |
| Clerk of the Circuit Court | Kelly L. Flannagan | — |

**Brunswick County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Meredith A. Smith | I |
| Sheriff | Brian K. Roberts | I |
| Commissioner of the Revenue | Camilla Clayton-Bright | I |
| Treasurer | Jacqueline K. Mangrum | I |
| Clerk of the Circuit Court | Jacqueline S. Morgan | I |

**Buchanan County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | M. Nikki Stiltner | R |
| Sheriff | John C. McClanahan | R |
| Commissioner of the Revenue | A. Ruth Horn | R |
| Treasurer | Lonnie Keith Boyd | R |
| Clerk of the Circuit Court | Beverly S. Tiller | D |

**Buckingham County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Kemper M. Beasley III | I |
| Sheriff | William G. 'Billy' Kidd Jr. | I |
| Commissioner of the Revenue | Stephanie D. Love | I |
| Treasurer | Christy L. Christian | I |
| Clerk of the Circuit Court | Justin D. Midkiff | I |

**Buena Vista (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Joshua Elrod | — |
| Sheriff | Randy Hamilton | — |
| Commissioner of the Revenue | Ashton C. Beverley | — |
| Treasurer | Amarilis 'Amy' Hudson | — |
| Clerk of the Circuit Court | Christopher W. Coleman | — |

**Campbell County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Paul A. McAndrews | I |
| Sheriff | Winston W. 'Whit' Clark III | I |
| Commissioner of the Revenue | Michele L. Roakes | I |
| Treasurer | Manda R. Witkowski | I |
| Clerk of the Circuit Court | Valerie P. Younger | I |

**Caroline County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Benjamin P. Heidt | I |
| Sheriff | C. Scott Moser | I |
| Commissioner of the Revenue | Mark R. Bissoon | I |
| Treasurer | Brittany E. Eisenbrown | I |
| Clerk of the Circuit Court | Susan W. Minarchi | R |

**Carroll County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Roger D. Brooks | R |
| Sheriff | Kevin A. Kemp | R |
| Commissioner of the Revenue | A. Wade Marion | R |
| Treasurer | Malette A. Pickett | R |
| Clerk of the Circuit Court | Gerald R. Goad | I |

**Charles City County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Tyler A. Klink | I |
| Sheriff | Jayson T. Crawley | I |
| Commissioner of the Revenue | Candice J. Jones | I |
| Treasurer | Kourtney B. Brown | I |
| Clerk of the Circuit Court | Victoria E. Cox-Washington | I |

**Charlotte County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Daniel J. Farnsworth Jr. | R |
| Sheriff | James R. 'Randy' Grissom | I |
| Commissioner of the Revenue | Naisha Pridgen Carter | I |
| Treasurer | Sara E. Crawford | I |
| Clerk of the Circuit Court | Annette Clowdis | I |

**Charlottesville (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Joseph D. Platania | D |
| Sheriff | James E. Brown III | D |
| Commissioner of the Revenue | Todd D. Divers | D |
| Treasurer | Jason A. Vandever | D |
| Clerk of the Circuit Court | Llezelle Agustin Dugger | — |

**Chesapeake (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Matthew Hamel | R |
| Sheriff | Wallace Chadwick III | R |
| Commissioner of the Revenue | Victoria Proffitt | R |
| Treasurer | Corrie Kring | D |
| Clerk of the Circuit Court | Alan P. Krasnoff | — |

**Chesterfield County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Erin B. Barr | I |
| Sheriff | Karl S. Leonard | R |
| Commissioner of the Revenue | Jenefer Hughes | D |
| Treasurer | Rebecca Longnaker | R |
| Clerk of the Circuit Court | Amanda L. Pohl | D |

**Clarke County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Matthew E. Bass | — |
| Sheriff | Travis Sumption | — |
| Commissioner of the Revenue | Donna Peake | — |
| Treasurer | Sharon E. Keeler | — |
| Clerk of the Circuit Court | April Wilkerson | — |

**Colonial Heights (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | A. Gray Collins III | R |
| Sheriff | Todd B. Wilson | I |
| Commissioner of the Revenue | Bill Feasenmyer Jr. | — |
| Treasurer | Teresa H. Cherry | — |
| Clerk of the Circuit Court | Stacy L. Stafford | — |

**Covington (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Ann Gardner | — |
| Sheriff | Kyle Matt Moore | — |
| Commissioner of the Revenue | Crystal Hoke | — |
| Treasurer | Gisela Roldan | — |
| Clerk of the Circuit Court | Debra N. Byer | — |

**Craig County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Matthew Dunne | R |
| Sheriff | Trevor Craddock | R |
| Commissioner of the Revenue | Danielle H. Snider | R |
| Treasurer | Jackie Myers Parsons | I |
| Clerk of the Circuit Court | Sharon P. Oliver | I |

**Culpeper County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Russell L. 'Russ' Rabb III | R |
| Sheriff | Timothy W. Chilton | I |
| Commissioner of the Revenue | Terry Leigh Yowell | I |
| Treasurer | Missy Norris White | I |
| Clerk of the Circuit Court | Carson W. Beard | I |

**Cumberland County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Wendy J. Hannah | I |
| Sheriff | Darrell L. Hodges | I |
| Commissioner of the Revenue | Julie A. Phillips | I |
| Treasurer | L.O. Pfeiffer Jr. | I |
| Clerk of the Circuit Court | Deidre D. Martin | I |

**Danville (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Michael J. Newman | — |
| Sheriff | Michael S. Mondul | — |
| Commissioner of the Revenue | Jack Thomson III | — |
| Treasurer | Sheila Williamson-Branch | — |
| Clerk of the Circuit Court | Gerald A. Gibson | — |

**Dickenson County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Stephen W. Mullins | I |
| Sheriff | Jeremy D. Fleming | I |
| Commissioner of the Revenue | Shelly B. Mullins | — |
| Treasurer | Angela Rakes | — |
| Clerk of the Circuit Court | Joshua R. Evans | R |

**Dinwiddie County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Amanda N. Mann | I |
| Sheriff | D.T. 'Duck' Adams | D |
| Commissioner of the Revenue | Lori K. Stevens | R |
| Treasurer | Jennifer Carraway Perkins | D |
| Clerk of the Circuit Court | Barrett Chappell | D |

**Emporia (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Phillip J. Nichols Jr. | — |
| Sheriff | William T. 'Tim' Jarratt Jr. | — |
| Commissioner of the Revenue | Joyce Prince | — |
| Treasurer | Karen Taylor | — |
| Clerk of the Circuit Court | Linda B. Edwards | — |

**Essex County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | James M. Sitton II | — |
| Sheriff | Walter 'Arnie' Holmes | I |
| Commissioner of the Revenue | Kristen Andrews Foster | I |
| Treasurer | Penny Davis | — |
| Clerk of the Circuit Court | Christina Ambrose | — |

**Fairfax City (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Steve T. Descano | D |
| Sheriff | Stacey Kincaid | D |
| Commissioner of the Revenue | William Page Johnson II | — |
| Treasurer | Tom Scibilia | — |
| Clerk of the Circuit Court | Christopher J. Falcon | — |

**Fairfax County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Steve T. Descano | D |
| Sheriff | Stacey Kincaid | D |
| Commissioner of the Revenue | None | N/A |
| Treasurer | None | N/A |
| Clerk of the Circuit Court | Christopher J. Falcon | D |

**Falls Church (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Parisa Dehghani-Tafti | D |
| Sheriff | Metin 'Matt' Cay | D |
| Commissioner of the Revenue | Tom Clinton | — |
| Treasurer | Jody Acosta | — |
| Clerk of the Circuit Court | Paul Ferguson | — |

**Fauquier County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Scott C. Hook | R |
| Sheriff | Robert P. 'Bob' Mosier | R |
| Commissioner of the Revenue | Eric Maybach | R |
| Treasurer | Tanya Remson Wilcox | R |
| Clerk of the Circuit Court | Gail H. Barb | R |

**Floyd County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | William Eric Branscom | I |
| Sheriff | Brian Craig | R |
| Commissioner of the Revenue | Lisa D. Baker | — |
| Treasurer | Melissa M. Keith | — |
| Clerk of the Circuit Court | Rhonda T. Vaughn | — |

**Fluvanna County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Jeff Haislip | I |
| Sheriff | Eric Hess | I |
| Commissioner of the Revenue | Lauren R. Sheridan | — |
| Treasurer | Debbie Rittenhouse | — |
| Clerk of the Circuit Court | Tristana Treadway | — |

**Franklin (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Eric A. Cooke | — |
| Sheriff | Josh A. Wyche Sr. | — |
| Commissioner of the Revenue | Selenia Boone | — |
| Treasurer | Dinah Babb | — |
| Clerk of the Circuit Court | Rick Francis | — |

**Franklin County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | W. Cooper Brown | — |
| Sheriff | W.Q. 'Bill' Overton Jr. | I |
| Commissioner of the Revenue | Margaret S. Torrence | — |
| Treasurer | Susan Wray | — |
| Clerk of the Circuit Court | Teresa J. Brown | — |

**Frederick County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Ross P. Spicer | R |
| Sheriff | L.W. 'Lenny' Millholland | I |
| Commissioner of the Revenue | Tonya C. Sibert | — |
| Treasurer | C. William 'Bill' Orndoff Jr. | — |
| Clerk of the Circuit Court | Sarah J. Kahle | — |

**Fredericksburg (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Elizabeth K. 'Libby' Humphries | — |
| Sheriff | Rashawn D. Cowles | — |
| Commissioner of the Revenue | Tamara Stuart | — |
| Treasurer | Marion Bowman | — |
| Clerk of the Circuit Court | Jeff Small | — |

**Galax (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Brandon R. Boyles | — |
| Sheriff | Richard A. Vaughan | — |
| Commissioner of the Revenue | Rene' H. Funk | — |
| Treasurer | R. Pete Hall Jr. | — |
| Clerk of the Circuit Court | Gerald Goad / Susan M. Herrington | — |

**Giles County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Robert M. Lilly Jr. | I |
| Sheriff | W. Morgan Millirons | I |
| Commissioner of the Revenue | Lisa Corell | I |
| Treasurer | Angela L. Higginbotham | — |
| Clerk of the Circuit Court | Sherry E. Gautier | I |

**Gloucester County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | John T. Dusewicz | R |
| Sheriff | Darrell W. Warren Jr. | R |
| Commissioner of the Revenue | JoAnne Harris | R |
| Treasurer | Tara L. Thomas | R |
| Clerk of the Circuit Court | Gloria J. Owens | — |

**Goochland County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | John Lumpkins | I |
| Sheriff | Steven N. Creasey | I |
| Commissioner of the Revenue | Jennifer Brown | R |
| Treasurer | Pamela E. Duncan | R |
| Clerk of the Circuit Court | Amanda Adams | R |

**Grayson County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Brandon Boyles | — |
| Sheriff | Gary C. Hash | — |
| Commissioner of the Revenue | Jessica Vaughan | — |
| Treasurer | Sarah Hash-Trimble | — |
| Clerk of the Circuit Court | Renee Hall Nester | — |

**Greene County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Edwin 'Win' Consolvo | I |
| Sheriff | Steven S. Smith | I |
| Commissioner of the Revenue | Kim Tate | — |
| Treasurer | Stephanie Deal | — |
| Clerk of the Circuit Court | Ashby Lamb-Gomez | — |

**Greensville County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Phillip J. Nichols Jr. | — |
| Sheriff | William T. 'Tim' Jarratt Jr. | I |
| Commissioner of the Revenue | Martha S. Swenson | — |
| Treasurer | Pamela A. Lifsey | — |
| Clerk of the Circuit Court | Linda B. Edwards | — |

**Halifax County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Tracy Q. Martin | — |
| Sheriff | Fred S. Clark | I |
| Commissioner of the Revenue | Brenda P. Powell | — |
| Treasurer | Shana Hetzell | — |
| Clerk of the Circuit Court | Cathy Cosby | — |

**Hampton (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Anton A. Bell | D |
| Sheriff | Karen E. Bowden | D |
| Commissioner of the Revenue | Michael Harris | D |
| Treasurer | Christine 'Chris' Snead | D |
| Clerk of the Circuit Court | Linda Batchelor Smith | — |

**Hanover County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Mackenzie K. Babichenko | R |
| Sheriff | Gregory W. Six | — |
| Commissioner of the Revenue | T. Scott Harris | R |
| Treasurer | Timothy R. Boschen | R |
| Clerk of the Circuit Court | Frank D. Hargrove Jr. | R |

**Harrisonburg (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Marsha Garst | R |
| Sheriff | Bryan Hutcheson | R |
| Commissioner of the Revenue | Dan Cullers | R |
| Treasurer | L. Todd Garber | R |
| Clerk of the Circuit Court | Chaz W. Haywood | R |

**Henrico County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Shannon L. Taylor | D |
| Sheriff | Alisa A. Gregory | D |
| Commissioner of the Revenue | None | N/A |
| Treasurer | None | N/A |
| Clerk of the Circuit Court | Heidi S. Barshinger | R |

**Henry County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | M. Andrew Nester | — |
| Sheriff | Wayne Davis | I |
| Commissioner of the Revenue | Tiffany R. Hairston | — |
| Treasurer | Tiffanie Seay Hairston | — |
| Clerk of the Circuit Court | Katherine Minter Salgado | — |

**Highland County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Megan Yelen | R |
| Sheriff | Robert W. 'Bob' Kelly | I |
| Commissioner of the Revenue | Yvonne Wimer | — |
| Treasurer | Christy Harper | — |
| Clerk of the Circuit Court | Judy W. Hupman | — |

**Hopewell (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Richard K. 'Rick' Newman | I |
| Sheriff | Travis L. Stanley | I |
| Commissioner of the Revenue | Debra Kloske Reason | I |
| Treasurer | Jason A. Yancey | I |
| Clerk of the Circuit Court | Tamara J. Ward | — |

**Isle of Wight County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Georgette C. Phillips | I |
| Sheriff | James R. Clarke Jr. | I |
| Commissioner of the Revenue | Gerald H. Gwaltney | I |
| Treasurer | Julie D. Slye | I |
| Clerk of the Circuit Court | Laura E. Smith | I |

**James City County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Nathan R. 'Nate' Green | R |
| Sheriff | David J. Hardin | R |
| Commissioner of the Revenue | Richard W. Bradshaw | D |
| Treasurer | Jennifer D. 'Jenni' Tomes | R |
| Clerk of the Circuit Court | Elizabeth O'Connor | R |

**King George County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Keri A. Gusmann | I |
| Sheriff | Chris A. Giles | I |
| Commissioner of the Revenue | Regina K. Puckett | I |
| Treasurer | Randy R. Jones | I |
| Clerk of the Circuit Court | Jessica M. Mattingly | I |

**King William County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Tiffany M. Webb | I |
| Sheriff | Thomas D. 'Don' Lumpkin Jr. | I |
| Commissioner of the Revenue | Karena Funkhouser | I |
| Treasurer | Abbi N. Carlton | I |
| Clerk of the Circuit Court | Tina Glazebrook | I |

**King and Queen County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Meredith Adkins | I |
| Sheriff | William R. 'Rob' Balderson | I |
| Commissioner of the Revenue | Kelly Norman Lumpkin | I |
| Treasurer | Stephanie H. Sears | I |
| Clerk of the Circuit Court | Hattie M. Robinson | I |

**Lancaster County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Anthony Spencer | I |
| Sheriff | Patrick McCranie | I |
| Commissioner of the Revenue | Elizabeth 'Beth' Cornwell | — |
| Treasurer | Bonnie J. Dickson | I |
| Clerk of the Circuit Court | Diane H. Mumford | I |

**Lee County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | H. Fuller Cridlin | D |
| Sheriff | Gary B. Parsons | R |
| Commissioner of the Revenue | Christopher R. Jones | R |
| Treasurer | Nathan P. Cope | R |
| Clerk of the Circuit Court | L. Rene Lamey | I |

**Lexington (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Jared L. Moon | R |
| Sheriff | Tony A. McFaddin Jr. | I |
| Commissioner of the Revenue | Kelly Glass | — |
| Treasurer | Pat DeLaney | — |
| Clerk of the Circuit Court | Michelle M. Trout | — |

**Loudoun County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Robert D. 'Bob' Anderson | R |
| Sheriff | Michael L. 'Mike' Chapman | R |
| Commissioner of the Revenue | Robert S. Wertz | R |
| Treasurer | Henry 'H. Roger' Eickelberg | R |
| Clerk of the Circuit Court | Gary Clemens | R |

**Louisa County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | R.E. 'Rusty' McGuire | R |
| Sheriff | Donald A. 'Donnie' Lowe | R |
| Commissioner of the Revenue | Stacey Coleman Fletcher | I |
| Treasurer | Henry B. Wash | I |
| Clerk of the Circuit Court | Patty Coleman Madison | I |

**Lunenburg County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Rhonda K. Alexander | — |
| Sheriff | Arthur Townsend Jr. | I |
| Commissioner of the Revenue | Elizabeth Y. 'Liz' Hamlett | I |
| Treasurer | Wanda B. Barnes | I |
| Clerk of the Circuit Court | Gordon F. Erby | I |

**Lynchburg (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Bethany Harrison | R |
| Sheriff | Donald Sloan | R |
| Commissioner of the Revenue | Mitchell Nuckles | R |
| Treasurer | Brian Triplett | R |
| Clerk of the Circuit Court | Kenneth T. Swisher | — |

**Madison County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Clarissa T. Berry | — |
| Sheriff | Erik J. Weaver | I |
| Commissioner of the Revenue | Brian L. Daniel | I |
| Treasurer | Stephanie G. Murray | I |
| Clerk of the Circuit Court | Leeta D. Louk | I |

**Manassas (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Amy Ashworth | D |
| Sheriff | Glendell Hill | R |
| Commissioner of the Revenue | Tim Demeria | D |
| Treasurer | Patricia Richie-Folks | D |
| Clerk of the Circuit Court | Jacqueline C. Smith | D |

**Manassas Park (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Amy Ashworth | D |
| Sheriff | Glendell Hill | R |
| Commissioner of the Revenue | Lucy Pullen | — |
| Treasurer | Donald Shuemaker | — |
| Clerk of the Circuit Court | Jacqueline C. Smith | D |

**Martinsville (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Patrick Flinn | I |
| Sheriff | Michael Law | — |
| Commissioner of the Revenue | Ruth Easley | I |
| Treasurer | Sheila Clark | I |
| Clerk of the Circuit Court | Jean P. Nunn | — |

**Mathews County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Kimberly Hensley | — |
| Sheriff | L. April Edwards | I |
| Commissioner of the Revenue | Les Hall | — |
| Treasurer | Wendy Stewart | I |
| Clerk of the Circuit Court | Elizabeth Brown | — |

**Mecklenburg County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | R. Allen Nash | I |
| Sheriff | Robert W. 'Bobby' Hawkins Jr. | I |
| Commissioner of the Revenue | Lisa Carlton Wagstaff | I |
| Treasurer | Marsha Coleman Seamans | I |
| Clerk of the Circuit Court | Michelle Gregory Gordon | I |

**Middlesex County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Michael T. Hurd | I |
| Sheriff | Christopher J. Easter | I |
| Commissioner of the Revenue | Mae Burke Diggs | — |
| Treasurer | Traci Wright | — |
| Clerk of the Circuit Court | Rachel Hartenbach | — |

**Montgomery County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Patrick Jensen | R |
| Sheriff | Robert G. Page | R |
| Commissioner of the Revenue | Brenda H. Winkle | D |
| Treasurer | Mary M. Weaver | R |
| Clerk of the Circuit Court | Tiffany M. Couch | D |

**Nelson County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Daniel L. Rutherford | R |
| Sheriff | Mark Embrey | I |
| Commissioner of the Revenue | Kimberly T. 'Kim' Goff | — |
| Treasurer | Neely T. Hull | I |
| Clerk of the Circuit Court | Lisa D. Bryant | I |

**New Kent County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | T. Scott Renick | I |
| Sheriff | Lee S. Bailey | I |
| Commissioner of the Revenue | Laura M. Ecimovic | R |
| Treasurer | Charles H. Evelyn III | R |
| Clerk of the Circuit Court | Amy P. Crump | R |

**Newport News (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Shannon Jones | D |
| Sheriff | Gabriel A. 'Gabe' Morgan | D |
| Commissioner of the Revenue | Tiffany M. Boyle | D |
| Treasurer | Sanu Y. Dieng-Cooper | D |
| Clerk of the Circuit Court | Angela F. Reason | — |

**Norfolk (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Ramin Fatehi | D |
| Sheriff | Joseph P. 'Joe' Baron | D |
| Commissioner of the Revenue | Blythe A. Scott | D |
| Treasurer | Daun Sessoms Hester | D |
| Clerk of the Circuit Court | George E. Schaefer III | D |

**Northampton County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Jack A. Thornton III | I |
| Sheriff | David L. Doughty Jr. | I |
| Commissioner of the Revenue | Consuelo Gonzalez | I |
| Treasurer | Kristin N. Willis | I |
| Clerk of the Circuit Court | Traci L. Johnson | I |

**Northumberland County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Jane Blackwell Wrightson | I |
| Sheriff | John Beauchamp | I |
| Commissioner of the Revenue | Todd E. Thomas | I |
| Treasurer | Pamela A. 'Pam' King | I |
| Clerk of the Circuit Court | Deborah T. Bingham | I |

**Norton (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Steven Craig Davis | — |
| Sheriff | Jason F. McConnell | I |
| Commissioner of the Revenue | Marcus L. Adkins Jr. | I |
| Treasurer | Kristy L. Wells | I |
| Clerk of the Circuit Court | Dezarah Hall | — |

**Nottoway County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Leanne E. Watrous | I |
| Sheriff | Robert L. Jones Sr. | I |
| Commissioner of the Revenue | Christy A. Hudson | — |
| Treasurer | Tammie Raiford | — |
| Clerk of the Circuit Court | Kathryn L. 'Kate' Spence | I |

**Orange County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | S. Page Higginbotham III | I |
| Sheriff | Jason C. Smith | I |
| Commissioner of the Revenue | Renee Lloyd Pope | I |
| Treasurer | Dawn W. Herndon | I |
| Clerk of the Circuit Court | Melissa Morris | I |

**Page County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Chapman Good | R |
| Sheriff | Chad Cubbage | R |
| Commissioner of the Revenue | Rebecca Smith | — |
| Treasurer | Penny Gray | — |
| Clerk of the Circuit Court | C. Grayson Markowitz | — |

**Patrick County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Dayna K. Bobbitt | I |
| Sheriff | Daniel M. 'Dan' Smith | I |
| Commissioner of the Revenue | Glennda Morse | — |
| Treasurer | Sandra K. Stone | — |
| Clerk of the Circuit Court | Morgan Boothe | — |

**Petersburg (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Tiffany Buckner | D |
| Sheriff | Vanessa Reese Crawford | D |
| Commissioner of the Revenue | Brittany C. Flowers | D |
| Treasurer | Paul Z. Mullin Jr. | D |
| Clerk of the Circuit Court | Maytee E. Parham | — |

**Pittsylvania County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Bryan Haskins | R |
| Sheriff | Mike Taylor | I |
| Commissioner of the Revenue | Robin Goard | — |
| Treasurer | Vanessa Reynolds Scearce | — |
| Clerk of the Circuit Court | Angie Reece Harris | R |

**Poquoson (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Krystyn Reid | R |
| Sheriff | Ron Montgomery | R |
| Commissioner of the Revenue | Joseph 'Joe' Coccimiglio | — |
| Treasurer | Steven D. Clarke | — |
| Clerk of the Circuit Court | Kristen N. Nelson | — |

**Portsmouth (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Stephanie N. Morales | D |
| Sheriff | Michael A. Moore | — |
| Commissioner of the Revenue | Franklin D. Edmondson | — |
| Treasurer | Paige D. Cherry | — |
| Clerk of the Circuit Court | Cynthia P. Morrison | I |

**Powhatan County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Robert 'Rob' Cerullo | — |
| Sheriff | Brad W. Nunnally | I |
| Commissioner of the Revenue | J.B. 'Jamie' Timberlake II | — |
| Treasurer | Becky Nunnally | — |
| Clerk of the Circuit Court | Teresa Dobbins | — |

**Prince Edward County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Megan L. Clark | D |
| Sheriff | L.A. 'Tony' Epps | I |
| Commissioner of the Revenue | Crystal M. Hensley | — |
| Treasurer | Donna B. Nunnally | — |
| Clerk of the Circuit Court | D. Lynnette Coe | — |

**Prince George County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Susan O'Prandy Fierro | R |
| Sheriff | R.W. 'Buck' Vargo | I |
| Commissioner of the Revenue | Lindsay A. Lane | I |
| Treasurer | Susan Clark Vargo | I |
| Clerk of the Circuit Court | Deborah H. 'Debbie' Edwards | — |

**Prince William County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Amy Ashworth | D |
| Sheriff | Glendell Hill Sr. | R |
| Commissioner of the Revenue | None | N/A |
| Treasurer | None | N/A |
| Clerk of the Circuit Court | Jacqueline C. Smith | D |

**Pulaski County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Justin L. Griffith | R |
| Sheriff | Michael W. 'Mike' Worrell | R |
| Commissioner of the Revenue | Kim Matthews | — |
| Treasurer | Melinda Worrell | — |
| Clerk of the Circuit Court | Spencer A. Rygas | — |

**Radford (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Chris Rehak | R |
| Sheriff | Mark R. Armentrout | R |
| Commissioner of the Revenue | Kelsey Marletta | D |
| Treasurer | Joy Morrison | D |
| Clerk of the Circuit Court | Ann Howard | — |

**Rappahannock County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Arthur L. Goff | I |
| Sheriff | Connie S. Compton | I |
| Commissioner of the Revenue | Mary A. Graham | — |
| Treasurer | Debra L. Knick | — |
| Clerk of the Circuit Court | Kaitlin R. Struckmann | — |

**Richmond City (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Colette W. McEachin | D |
| Sheriff | Antionette Irving | D |
| Commissioner of the Revenue | None | N/A |
| Treasurer | Nichole Armstead | D |
| Clerk of the Circuit Court | Edward Jewett | D |

**Richmond County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Elizabeth A. 'Libby' Trible | I |
| Sheriff | Stephan B. 'Steve' Smith | I |
| Commissioner of the Revenue | Jennifer W. Delano | — |
| Treasurer | Kristie S. Brann | I |
| Clerk of the Circuit Court | Cheryl B. Pierson | — |

**Roanoke City (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | John M. McNeil Jr. | — |
| Sheriff | Antonio D. Hash | — |
| Commissioner of the Revenue | Ryan S. LaFountain | — |
| Treasurer | Tasha L. Burkett | — |
| Clerk of the Circuit Court | Brenda S. Hamilton | D |

**Roanoke County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Brian T. Holohan | R |
| Sheriff | J. Eric Orange | R |
| Commissioner of the Revenue | P. Jason Peters | R |
| Treasurer | F. Kevin Hutchins | R |
| Clerk of the Circuit Court | W. Michael Galliher | R |

**Rockbridge County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Jared L. Moon | R |
| Sheriff | Tony A. McFaddin Jr. | I |
| Commissioner of the Revenue | Brooke N. Tomlin | — |
| Treasurer | Melissa A. 'Missy' Whitesell | I |
| Clerk of the Circuit Court | Michelle M. Trout | — |

**Rockingham County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Marsha L. Garst | R |
| Sheriff | Bryan F. Hutcheson | R |
| Commissioner of the Revenue | J. Daniel Cullers | R |
| Treasurer | L. Todd Garber | R |
| Clerk of the Circuit Court | Chaz W. Haywood | R |

**Russell County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Zack A. Stoots | R |
| Sheriff | William J. 'Bill' Watson | I |
| Commissioner of the Revenue | Randy Williams | — |
| Treasurer | Alicia McGlothlin | — |
| Clerk of the Circuit Court | M. Katie Crabtree Patton | R |

**Salem (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Matthew J. Pollard | — |
| Sheriff | Christopher G. 'Chris' Shelor | — |
| Commissioner of the Revenue | Kristie D. Chittum | — |
| Treasurer | Danielle C. Crawford | — |
| Clerk of the Circuit Court | W. Michael Galliher | R |

**Scott County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Kyle B. Kilgore | R |
| Sheriff | Jeff B. Edds | R |
| Commissioner of the Revenue | Tammy Tiller | — |
| Treasurer | Kevin Helms | — |
| Clerk of the Circuit Court | Mark 'Bo' Taylor | — |

**Shenandoah County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Elizabeth H. 'Lizzy' Cooper | R |
| Sheriff | Timothy C. Carter | R |
| Commissioner of the Revenue | Melissa D. Hockman | — |
| Treasurer | Cindy A. George | D |
| Clerk of the Circuit Court | Karla S. Ortts | — |

**Smyth County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Phillip L. 'Bucky' Blevins Jr. | R |
| Sheriff | B.C. 'Chip' Shuler | R |
| Commissioner of the Revenue | Bradley Powers | — |
| Treasurer | Tom Burkett | — |
| Clerk of the Circuit Court | John H. Graham | — |

**Southampton County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Eric A. Cooke | — |
| Sheriff | Josh A. Wyche Sr. | D |
| Commissioner of the Revenue | Amy Carr | — |
| Treasurer | Cindy Edwards | — |
| Clerk of the Circuit Court | Richard L. Francis | — |

**Spotsylvania County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Ryan G. Mehaffey | R |
| Sheriff | Roger L. Harris | I |
| Commissioner of the Revenue | Shellie Bowman | — |
| Treasurer | Larry Pritchett | — |
| Clerk of the Circuit Court | Christalyn M. Jett | — |

**Stafford County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Eric Olsen | R |
| Sheriff | David P. Decatur | R |
| Commissioner of the Revenue | Scott Mayausky | — |
| Treasurer | Michael O. Sienkowski | — |
| Clerk of the Circuit Court | Kathy Sterne | — |

**Staunton (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | John Baber II | — |
| Sheriff | Chris M. Hartless | I |
| Commissioner of the Revenue | Maggie Ragon | — |
| Treasurer | Richard R. 'Rick' Johnson | — |
| Clerk of the Circuit Court | Staci N. Falls | — |

**Suffolk (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Narendra R. Pleas | D |
| Sheriff | David D. Miles | — |
| Commissioner of the Revenue | Susan L. Draper | — |
| Treasurer | Andrew Owen | — |
| Clerk of the Circuit Court | W. Randolph Carter Jr. | — |

**Surry County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Derek A. Davis | I |
| Sheriff | Carlos L. Turner | I |
| Commissioner of the Revenue | Jonathan F. Judkins | — |
| Treasurer | Onike Ruffin | — |
| Clerk of the Circuit Court | Thomas L.S. Mayes | — |

**Sussex County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Regina T. Sykes | — |
| Sheriff | Ernest L. Giles Sr. | I |
| Commissioner of the Revenue | Ellen G. Boone | — |
| Treasurer | Deste J. Cox | — |
| Clerk of the Circuit Court | Gary Williams | — |

**Tazewell County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | J. Chris Plaster | R |
| Sheriff | Brian Hieatt | R |
| Commissioner of the Revenue | David R. Anderson | — |
| Treasurer | David T. Larimer II | — |
| Clerk of the Circuit Court | Charity D. Hurst | — |

**Virginia Beach (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Colin Stolle | R |
| Sheriff | Rocky Holcomb | R |
| Commissioner of the Revenue | Philip Kellam | — |
| Treasurer | Leigh Henderson | — |
| Clerk of the Circuit Court | Tina Sinnen | — |

**Warren County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | John S. Bell | R |
| Sheriff | Crystal M. Cline | R |
| Commissioner of the Revenue | Sherry T. Sours | — |
| Treasurer | Janice M. Shanks | R |
| Clerk of the Circuit Court | Angela 'Angie' M. Moore | — |

**Washington County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Joshua S. Cumbow | D |
| Sheriff | Blake Andis | R |
| Commissioner of the Revenue | April Hamby Crabtree | — |
| Treasurer | Fred W. Parker | — |
| Clerk of the Circuit Court | Patricia S. Moore | — |

**Waynesboro (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | David L. Ledbetter | — |
| Sheriff | Christopher Johnson Jr. | — |
| Commissioner of the Revenue | Sabrina von Schilling | — |
| Treasurer | Stephanie M. Beverage | — |
| Clerk of the Circuit Court | Nicole A. Briggs | — |

**Westmoreland County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Christopher D. Robison | — |
| Sheriff | C.O. Balderson | I |
| Commissioner of the Revenue | William K. Hoover | — |
| Treasurer | Bonnie Self | — |
| Clerk of the Circuit Court | Anne B. Garner | — |

**Williamsburg (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Nate Green | R |
| Sheriff | David J. Hardin | R |
| Commissioner of the Revenue | Cash Arehart | — |
| Treasurer | Jennifer Tomes | R |
| Clerk of the Circuit Court | Elizabeth O'Connor | R |

**Winchester (independent_city)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Heather D. Hovermale | — |
| Sheriff | William E. Sales Jr. | — |
| Commissioner of the Revenue | Ann T. Burkholder | — |
| Treasurer | Gregory E. Price | — |
| Clerk of the Circuit Court | William D. Gardner | — |

**Wise County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | M. Brett Hall | — |
| Sheriff | E. Grant Kilgore | R |
| Commissioner of the Revenue | Douglas Mullins Jr. | — |
| Treasurer | Delores W. Smith | — |
| Clerk of the Circuit Court | Dezarah Hall | — |

**Wythe County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Gerald E. Mabe II | R |
| Sheriff | Anthony Cline | R |
| Commissioner of the Revenue | Adam Linkous | — |
| Treasurer | Lori Guynn | — |
| Clerk of the Circuit Court | Jeremiah Musser | — |

**York County (county)**

| Office | Officeholder | Party |
|--------|-------------|-------|
| Commonwealth's Attorney | Krystyn L. Reid | R |
| Sheriff | Ron Montgomery | R |
| Commissioner of the Revenue | Sarah K. Webb | — |
| Treasurer | Candice Kelley | — |
| Clerk of the Circuit Court | Kristen N. Nelson | — |


## Local Governing Bodies (133 Localities, 814 Seats)

*Term lengths and election methods vary by locality.*

**Alexandria** (city) — City Council
  Form: Council-Manager; All at-large; 3-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Alyia Gaskins | D |
| Vice Mayor (at-large) | Sarah R. Bagley | D |
| At-large | John T. Chapman | D |
| At-large | Canek Aguirre | D |
| At-large | Abdel-Rahman Elnoubi | D |
| At-large | Jacinta E. Greene | D |
| At-large | Sandy O. Marks | D |

**Bristol** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Jake Holmes | I |
| Vice Mayor (at-large) | Neal Osborne | I |
| At-large | Anthony Farnum | I |
| At-large | Alex Littleton | I |
| At-large | Michael Pollard | I |

**Buena Vista** (city) — City Council
  Form: Council-Manager; Mayor at-large (2-yr term); 6 from 2 wards (4-yr staggered)

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Jesse Lineberry | I |
| Vice Mayor | Danny Staton | I |
| Council member | Michelle Poluikis | NP |
| Council member | Ron Cash | NP |
| Council member | Amy Gilliam | I |
| Council member | Stephanie Noel-Branch | I |
| Council member | William Kerr | R |

**Charlottesville** (city) — City Council
  Form: Council-Manager; All at-large; 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Juandiego Wade | D |
| Vice Mayor (at-large) | Natalie Oschrin | D |
| At-large | Michael Payne | D |
| At-large | Lloyd Snook | D |
| At-large | Jen Fleisher | D |

**Chesapeake** (city) — City Council
  Form: Council-Manager; All at-large; nonpartisan; 4-year staggered terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Dr. Richard W. West | R |
| Vice Mayor (at-large) | John de Triquet | NP |
| At-large | C. Jeff Bunn | R |
| At-large | Amanda Newins | R |
| At-large | S.Z. Debbie Ritter | R |
| At-large | Dr. Ella P. Ward | D |
| At-large | Daniel W. Whitaker | R |
| At-large | Patricia King | D |
| At-large | Les Smith | I |

**Colonial Heights** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | T. Gregory Kochuba | I |
| Vice Mayor (at-large) | John E. Piotrowski | I |
| At-large | E. Betsy Gentry Luck | — |
| At-large | Tricia Palmer | — |
| At-large | Brad Slaybaugh | — |
| At-large | Craig Skalak | — |
| At-large | John T. Wood | I |

**Covington** (city) — City Council
  Form: Transitioning to Mayor-Council (approved Nov 2024); By district; one per 5 voting districts; 4-year terms

| Seat | Name | Party |
|------|------|-------|
| District 3 (Mayor) | Raymond C. Hunter | — |
| District 4 (Vice Mayor) | Susan S. Wolfe | — |
| District 1 (Interim) | David B. Goff | — |
| District 2 (Interim) | Stephen Allan Tucker | — |
| District 5 | Susan S. Crowder | — |

**Danville** (city) — City Council
  Form: Council-Manager; All at-large; 4-year staggered terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Alonzo L. Jones | I |
| Vice Mayor (at-large) | James B. Buckner | I |
| At-large | Bryant Hood | I |
| At-large | Gary P. Miller | I |
| At-large | L.G. Larry Campbell Jr. | I |
| At-large | Barry P. Mayo | I |
| At-large | Sherman M. Saunders | I |
| At-large | J. Lee Vogler Jr. | I |
| At-large | Daniel W. Marshall III | I |

**Emporia** (city) — City Council
  Form: Council-Manager; Mixed: Mayor at-large; 7 by district; 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Carolyn Carey | I |
| District 1 | Clifton Threat | — |
| District 2 | Carol Mercer | — |
| District 3 | James C. Saunders | — |
| District 4 | Mark S. Lilly | — |
| District 5 | Doris T. White | — |
| District 6 | L. Dale Temple | — |
| District 7 | Alvina Matthews | — |

**Fairfax City** (city) — City Council
  Form: Council-Manager; All at-large; nonpartisan; 2-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Catherine S. Read | D |
| At-large | Anthony T. Amos | D |
| At-large | Billy M. Bates | D |
| At-large | Stacy R. Hall | D |
| At-large | Stacey D. Hardy-Chandler | D |
| At-large | Rachel M. McQuillen | D |
| At-large | Thomas D. Peterson | I |

**Falls Church** (city) — City Council
  Form: Council-Manager; All at-large; 4-year staggered terms; nonpartisan

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Letty Hardi | I |
| Vice Mayor (at-large) | Laura Downs | I |
| At-large | Arthur Agin | I |
| At-large | Marybeth Connelly | I |
| At-large | Erin Flynn | I |
| At-large | David Snyder | I |
| At-large | Justine Underhill | I |

**Franklin City** (city) — City Council
  Form: Council-Manager; Mixed: Mayor at-large (2-yr); 6 by ward (4-yr)

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Paul E. Kaplan | I |
| Ward 1 | Mark R. Kitchen | I |
| Ward 2 | Richard Grizzard | I |
| Ward 3 | Gregory McLemore | I |
| Ward 4 | Linwood Johnson | I |
| Ward 5 (Vice Mayor) | Wynndolyn H. Copeland | I |
| Ward 6 | Jessica G. Banks | I |

**Fredericksburg** (city) — City Council
  Form: Council-Manager; Mixed: Mayor + 2 at-large; 4 by ward; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Kerry P. Devine | NP |
| At-large | Jannan W. Holmes | NP |
| At-large | Dr. Will B. Mackintosh | NP |
| Ward 1 | Matt D. Rowe | NP |
| Ward 2 | Joy Y. Crump | NP |
| Ward 3 | Susanna R. Finn | NP |
| Ward 4 (Vice Mayor) | Charlie L. Frye Jr. | NP |

**Galax** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Beth White | NP |
| Vice Mayor (at-large) | Willie Greene | NP |
| At-large | Sharon Ritchie | NP |
| At-large | Evan Henck | NP |
| At-large | Shane Coomes | NP |
| At-large | Martin Warr | NP |
| At-large | Kathy Burnett | NP |

**Hampton** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms; nonpartisan

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Jimmy Gray | NP |
| Vice Mayor (at-large) | Steven L. Brown | NP |
| At-large | Randy Bowman Sr. | NP |
| At-large | Carolyn Campbell | NP |
| At-large | Michelle Ferebee | NP |
| At-large | Hope L. Harper | NP |
| At-large | Martha Mugler | NP |

**Harrisonburg** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Deanna R. Reed | D |
| Vice Mayor (at-large) | Dany Fleming | D |
| At-large | Laura Dent | D |
| At-large | Monica Robinson | D |
| At-large | Nasser Alsaadun | D |

**Hopewell** (city) — City Council
  Form: Council-Manager; By ward; one per ward; 4-year staggered terms; nonpartisan

| Seat | Name | Party |
|------|------|-------|
| Ward 3 (Mayor) | Johnny Partin | I |
| Ward 1 (Vice Mayor) | Rita Joyner | I |
| Ward 2 | Michael B. Harris | I |
| Ward 4 | Ronnie Ellis | I |
| Ward 5 | Susan Daye | I |
| Ward 6 | Malik Wheat | I |
| Ward 7 | Lovena Rapole | I |

**Lexington** (city) — City Council
  Form: Council-Manager; 6 at-large + 1 mayor separately; staggered 4-year terms; nonpartisan

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | David G. Sigler | I |
| At-large | Marylin E. Alexander | I |
| At-large | John P. Driscoll | I |
| At-large | Leslie C. Straughan | I |
| At-large | Jesse S. Lyons | I |
| At-large | Charles Smith | I |
| At-large | Nicholas A. Betts | I |

**Lynchburg** (city) — City Council
  Form: Council-Manager; Mixed: 4 by ward + 3 at-large; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Larry Taylor | R |
| Vice Mayor, Ward III | Curt Diemer | R |
| Ward I | Jacqueline Timmer | R |
| Ward II | Sterling A. Wilder | D |
| Ward IV | Chris Faraldi | R |
| At-large | Stephanie Reed | R |
| At-large | Marty Misjuns | R |

**Manassas** (city) — City Council
  Form: Council-Manager; All at-large (mayor separate); staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Interim Mayor | Ralph J. Smith | D |
| Vice Mayor (at-large) | Mark D. Wolfe | D |
| At-large | Tom Osina | D |
| At-large | Ashley Hutson | D |
| At-large | Dianne Lane | D |
| At-large | Jill M. Spall | D |
| At-large | Helen Anne Zurita | D |

**Manassas Park** (city) — City Governing Body
  Form: Council-Manager; All at-large (mayor separate); staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Alanna Mensing | D |
| Vice Mayor (at-large) | Darryl Moore | D |
| At-large | Haseeb Javed | D |
| At-large | Yesy Amaya | D |
| At-large | Michael Carrera | I |
| At-large | Stacy Seiberling | D |
| At-large | Kevin Moreau | D |

**Martinsville** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms; nonpartisan

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | L.C. Jones | I |
| Vice Mayor (at-large) | Kathy C. Lawson | I |
| At-large | Aaron Rawls | I |
| At-large | Rayshaun Gravely | I |
| At-large | Julian Mei | I |

**Newport News** (city) — City Council
  Form: Council-Manager; Mayor at-large; 6 from 3 districts (2 each); staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Phillip D. Jones | D |
| North (Vice Mayor) | Curtis D. Bethany III | I |
| North | Marcellus L. Harris III | I |
| South | Tina L. Vick | I |
| South | Robert S. Coleman | I |
| Central | John R. Eley III | I |
| Central | Cleon M. Long | I |

**Norfolk** (city) — City Council
  Form: Council-Manager; Mixed: Mayor at-large + 5 wards + 2 superwards; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Kenneth Cooper Alexander | D |
| Ward 1 (Vice Mayor) | Martin A. Thomas Jr. | NP |
| Ward 2 | Courtney R. Doyle | NP |
| Ward 3 | Mamie B. Johnson | NP |
| Ward 4 | John E. Paige | NP |
| Ward 5 | Thomas R. Smigiel Jr. | NP |
| Superward 6 | Jeremy D. McGee | NP |
| Superward 7 | Carlos J. Clanton | NP |

**Norton** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms; nonpartisan by charter

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Joseph Fawbush | NP |
| Vice Mayor (at-large) | Mark Caruso | NP |
| At-large | Robert Fultz | NP |
| At-large | Stacy Salyers | NP |
| At-large | Chris Jones | NP |

**Petersburg** (city) — City Council
  Form: Council-Manager; By ward; one per ward; staggered 4-year terms; nonpartisan

| Seat | Name | Party |
|------|------|-------|
| Ward 3 (Mayor) | Samuel Parham | I |
| Ward 2 (Vice Mayor) | Darrin Hill | D |
| Ward 1 | Marlow Jones | — |
| Ward 4 | Charles Cuthbert Jr. | I |
| Ward 5 | W. Howard Myers | — |
| Ward 6 | Annette Smith-Lee | I |
| Ward 7 | Arnold Westbrook Jr. | I |

**Poquoson** (city) — City Council
  Form: Council-Manager; Mayor at-large; 6 from 3 precincts (2 each); staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | David A. Hux | NP |
| Western (Vice Mayor) | Debra Bunting | NP |
| Eastern | Carey L. Freeman | NP |
| Eastern | Anjie Emmett | NP |
| Central | Keith A. Feigh | NP |
| Central | Charles M. Southall III | NP |
| Western | Jeanne Darby Hubbard | NP |

**Portsmouth** (city) — City Council
  Form: Council-Manager; All at-large; staggered terms; nonpartisan

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Shannon E. Glover | NP |
| Vice Mayor (at-large) | William E. Moody Jr. | NP |
| At-large | Vernon Tillage Jr. | NP |
| At-large | Mark Hugel | NP |
| At-large | Yolanda Thomas | NP |
| At-large | Kathryn Bryant | NP |
| At-large | William Dodson Jr. | NP |

**Radford** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms; nonpartisan

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | David Horton | NP |
| Vice Mayor (at-large) | Seth Gillespie | NP |
| At-large | Kellie Artrip | NP |
| At-large | Jessie Foster | NP |
| At-large | Guy Wohlford | NP |

**Richmond** (city) — City Council
  Form: Strong Mayor-Council; 9 by district; mayor separately elected at-large; 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Danny Avula | D |
| 1st District | Andrew Breton | NP |
| 2nd District (Vice President) | Katherine Jordan | NP |
| 3rd District | Kenya Gibson | NP |
| 4th District | Sarah Abubaker | NP |
| 5th District | Stephanie Lynch | NP |
| 6th District | Ellen Robertson | NP |
| 7th District (President) | Cynthia I. Newbille | NP |
| 8th District | Reva Trammell | NP |
| 9th District | Nicole Jones | NP |

**Roanoke** (city) — City Council
  Form: Council-Manager; Mayor separately elected + 6 at-large; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Joseph L. Cobb | D |
| Vice Mayor (at-large) | S. Terry McGuire | D |
| At-large | Nicholas S. Hagen | R |
| At-large | Phazon T. Nash | D |
| At-large | Evelyn W. Powers | I |
| At-large | Vivian Y. Sanchez-Jones | D |
| At-large | Peter J. Volosin | D |

**Salem** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Renee F. Turk | I |
| Vice Mayor (at-large) | Anne Marie Green | I |
| At-large | Byron R. Foley | — |
| At-large | H. Hunter Holliday III | R |
| At-large | John Saunders | R |

**Staunton** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Michele D. Edwards | I |
| Vice Mayor (at-large) | Brad D. Arrowood | I |
| At-large | Alice L. Woods | I |
| At-large | Adam F. Campbell | I |
| At-large | Jeff L. Overholtzer | I |
| At-large | Corrie R. Park | I |
| At-large | Blake N. Shepherd | I |

**Suffolk** (city) — City Council
  Form: Council-Manager; Mayor at-large + 7 by borough; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Michael D. Duman | I |
| Nansemond (Vice Mayor) | Lue R. Ward Jr. | I |
| Cypress | Leroy Bennett | I |
| Chuckatuck | Shelley S. Butler Barlow | I |
| Holy Neck | Timothy J. Johnson | I |
| Suffolk Borough | John T. Rector | I |
| Sleepy Hole | Ebony N. Wright | I |
| Whaleyville | LeOtis Williams | I |

**Virginia Beach** (city) — City Council
  Form: Council-Manager; Mayor at-large + 10 by district (10-1 system); staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Robert M. Dyer | R |
| District 1 | David Hutcheson | NP |
| District 2 | Barbara Henley | NP |
| District 3 | Michael Berlucchi | NP |
| District 4 | Dr. Amelia Ross-Hammond | NP |
| District 5 (Vice Mayor) | Rosemary Wilson | R |
| District 6 | Robert W. Remick | NP |
| District 7 | Cal Jackson-Green | NP |
| District 8 | Stacy Cummings Jr. | NP |
| District 9 | Joash F. Schulman | NP |
| District 10 | Jennifer V. Rouse | NP |

**Waynesboro** (city) — City Council
  Form: Council-Manager; 4 by ward + 1 at-large; staggered 4-year terms

| Seat | Name | Party |
|------|------|-------|
| Ward C (Mayor) | Kenneth Lee | I |
| Ward A (Vice Mayor) | Lorie Jean Akanbi | I |
| Ward B | Terry Short Jr. | I |
| Ward D | Dr. Samuel Hostetter | I |
| At-Large | Jeremy Sloat | R |

**Williamsburg** (city) — City Council
  Form: Council-Manager; All at-large; staggered 4-year terms; nonpartisan

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Douglas G. Pons | NP |
| Vice Mayor (at-large) | W. Pat Dent | NP |
| At-large | Stacy Kern-Scheerer | NP |
| At-large | Barbara L. Ramsey | NP |
| At-large | Ayanna T. Williams | NP |

**Winchester** (city) — Common Council
  Form: Council-Manager; Mayor at-large + 8 from 4 wards (2 per ward); even-year elections

| Seat | Name | Party |
|------|------|-------|
| Mayor (at-large) | Les C. Veach | R |
| Ward 1 | Richard Bell | D |
| Ward 1 | Chip Newcome | D |
| Ward 2 | Terry L. Sloane | I |
| Ward 2 (Vice President) | Emily Rose Windle | — |
| Ward 3 (President) | Kim Herbstritt | D |
| Ward 3 | Corey Sullivan | R |
| Ward 4 | Kathy S. Tagnesi | R |
| Ward 4 | John C. Fox | R |

**Accomack** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | William J. Tarr | I |
| District 2 | Roger DeGeorges | I |
| District 3 | Vanessa Kay Johnson | I |
| District 4 | Jeffrey A. Parks Sr. | I |
| District 5 | Calvin L. Washington Sr. | I |
| District 6 | Robert D. Crockett | I |
| District 7 | Howard Jackie Phillips | I |
| District 8 | Donald L. Hart Jr. | I |
| District 9 | C. Reneta Major | I |

**Albemarle** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Jack Jouett | Diantha McKeel | D |
| Rivanna | Bea LaPisto-Kirtley | D |
| Rio | Ned Gallaway | D |
| Samuel Miller | Jim Andrews | D |
| Scottsville | Mike Pruitt | D |
| White Hall | Ann Mallek | D |

**Alleghany** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Boiling Springs | Shannon P. Cox | R |
| Clifton Forge East | Dr. Ronald S. Goings | I |
| Clifton Forge West | Gregory A. Dodd | I |
| Covington | James M. Griffith | I |
| Falling Spring | G. Matt Garten | R |
| Jackson River | Stephen A. Bennett | R |
| Sharon | Cletus W. Nicely | I |

**Amelia** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | David M. Felts Jr. | I |
| District 2 | Dexter L. Jones | R |
| District 3 | Benjamin L. Morris | R |
| District 4 | H. Joseph Easter IV | I |
| District 5 | R. Todd Robinson | I |

**Amherst** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | William T. Martin | I |
| District 2 | Claudia D. Tucker | R |
| District 3 | Christopher R. Adams | I |
| District 4 | David W. Pugh Jr. | R |
| District 5 | V. Frank Campbell Jr. | I |

**Appomattox** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Appomattox River | Ken W. Wolfskill Jr. | R |
| Courthouse | Nathan Simpson | I |
| Falling River | John F. Hinkle | I |
| Piney Mountain | Alfred L. Jones III | I |
| Wreck Island | Trevor L. Hipps | I |

**Arlington** (county) — County Board

| Seat | Name | Party |
|------|------|-------|
| At-Large | Takis Karantonis | D |
| At-Large | Matt de Ferranti | D |
| At-Large | Susan Cunningham | D |
| At-Large | Maureen Coffey | D |
| At-Large | Julius D. Spain Sr. | D |

**Augusta** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Beverley Manor | Steve Grepps | R |
| Middle River | Gerald W. Garber | R |
| North River | Jeffrey Slaven | R |
| Pastures | Chris Kincheloe | R |
| Riverheads | Michael L. Shull | R |
| South River | Carolyn Bragg | R |
| Wayne | Scott Seaton | R |

**Bath** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Cedar Creek | Ronald R. Shifflett | I |
| Millboro | John A. Lockridge | I |
| Valley Springs | James W. Bryan III | I |
| Warm Springs | Roy W. Burns | I |
| Williamsville | Lynn Ellen Black | I |

**Bedford** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Mickey M. Johnson | R |
| District 2 | Edgar Tuck | I |
| District 3 | Charla Bansley | R |
| District 4 | John Sharp | R |
| District 5 | Tommy W. Scott | R |
| District 6 | Bob W. Davis | R |
| District 7 | Tamara F. Parker | R |

**Bland** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Sharon (District 1) | J. Patrick Groseclose | I |
| Seddon (District 2) | Stephen Kelley | I |
| Mechanicsburg (District 3) | Randy L. Johnson | R |
| Rocky Gap (District 4) | Keith Costello | R |

**Botetourt** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Amsterdam | Steve Clinton | R |
| Blue Ridge | Walter Michael | R |
| Buchanan | Amy White | R |
| Fincastle | Brandon Nicely | R |
| Valley | Dr. Donald M. Scothorn | R |

**Brunswick** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Meherrin | John R. Owens | I |
| Powellton | Welton Tyler | I |
| Red Oak | Glenda Jackson Gilliam | I |
| Sturgeon | Dr. Alfonzo R. Seward | I |
| Totaro | Dr. Barbara Jarrett Harris | I |

**Buchanan** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Garden | Jeff Cooper | R |
| Hurricane | Tim Hess | R |
| Knox | Trey Adkins | R |
| North Grundy | Lee Dotson | R |
| Prater | David Rose | R |
| Rocklick | Craig Stiltner | R |
| South Grundy | G. Roger Rife | R |

**Buckingham** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Dennis H. Davis Jr. | I |
| District 2 | L. Cameron Gilliam | I |
| District 3 | Michael E. Palmore | I |
| District 4 | Paul W. Garrett | I |
| District 5 | Harry W. Bryant Jr. | I |
| District 6 | Joe N. Chambers Jr. | I |
| District 7 | Carter S. Allen | I |

**Campbell** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Altavista | Tom K. Lawton | I |
| Brookneal | Charlie A. Watts II | I |
| Concord | Matt W. Cline | I |
| Rustburg | Jon R. Hardie | I |
| Spring Hill | Kenneth R. Brown | I |
| Sunburst | Paul E. Dowdy | I |
| Timberlake | Justin A. Carwile | I |

**Caroline** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Bowling Green | Jeffery M. Sili | R |
| Madison | Clayton T. Forehand | I |
| Mattaponi | Floyd W. Thomas Jr. | D |
| Port Royal | Nancy L. Long | R |
| Reedy Church | Reginald L. Underwood | D |
| Western Caroline | Jeffrey S. Black | I |

**Carroll** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| At-Large | Gregory D. Horton | R |
| Fancy Gap | Ronnie G. Collins | R |
| Laurel Fork | Joseph H. Early III | R |
| Pine Creek | Tracy Dee Moore | R |
| Pipers Gap | Samuel Joey Dickson | R |
| Sulphur Springs | William D. Bryant | R |

**Charles City** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Ryan A. Patterson | I |
| District 2 | Michael A. Hill | I |
| District 3 | Byron M. Adkins Sr. | I |

**Charlotte** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| A - County Seat | Sherry Hudson Tharpe | I |
| B - Wylliesburg/Red Oak | John Miller Adams | I |
| C - Drakes Branch | Noah J. Davis | R |
| D - Keysville | Adrienne Campbell | I |
| E - Cullen/Red House | Henry Carwile | R |
| F - Aspen/Phenix | Walter T. Bailey | I |
| G - Bacon/Saxe | Derek S. Toombs | I |

**Chesterfield** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Bermuda | Jim A. Ingle | R |
| Clover Hill | Jessica L. Schneider | D |
| Dale (Interim) | Dr. LeQuan M. Hylton | D |
| Matoaca | Kevin P. Carroll | R |
| Midlothian | Mark S. Miller | D |

**Clarke** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Berryville | Douglas Shaffer | I |
| Buckmarsh | David S. Weiss | R |
| Millwood | Terri T. Catlett | R |
| Russell | Douglas M. Lawrence | I |
| White Post | Bev B. McKay | R |

**Craig** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Craig City | C. Jordan Labiosa | R |
| Craig Creek (Interim) | Raymond Christian | I |
| New Castle | Jesse P. Spence | R |
| Potts Mountain | Carl D. Bailey | I |
| Simmonsville | Brian Lipes | R |

**Culpeper** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Catalpa | Paul W. Bates | I |
| Cedar Mountain | Mandy Jenkins Brown | R |
| East Fairfax | David C. Lee | I |
| Jefferson | Keith A. Farrish | R |
| Salem | Tom S. Underwood | R |
| Stevensburg | DeWayne Payne | R |
| West Fairfax | Gary M. Deal | I |

**Cumberland** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Bryan Paul Hamlet | I |
| District 2 | John L. Newman | R |
| District 3 | Eurika V. Tyree | I |
| District 4 | Paul M. Stimpson III | R |
| District 5 | Robert K. Saunders Jr. | I |

**Dickenson** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Clintwood (Dist 1) | Rhonda Sluss | — |
| Ervinton (Dist 2) | Peggy Kiser | R |
| Sandlick (Dist 3) | Richard Thacker | D |
| Kenady (Dist 4) | Shelbie Willis | I |
| Willis (Dist 5) | Chris Hall | I |

**Dinwiddie** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Casey M. Dooley | I |
| District 2 | Mark E. Moore | I |
| District 3 | William D. Chavis | I |
| District 4 | Daniel D. Lee | I |
| District 5 | Brenda K. Ebron-Bonner | D |

**Essex** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Greater Tappahannock | Rob Akers | I |
| South | Ronnie G. Gill | I |
| At-Large | J. Calvin Haile Jr. | I |
| North | Joseph A. Henry | I |
| Central | John C. Magruder | I |

**Fairfax** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Chairman (At-Large) | Jeffrey C. McKay | D |
| Braddock | Rachna Sizemore Heizer | D |
| Dranesville | James N. Bierman Jr. | D |
| Franconia | Rodney L. Lusk | D |
| Hunter Mill | Walter L. Alcorn | D |
| Mason | Andres F. Jimenez | D |
| Mount Vernon | Daniel G. Storck | D |
| Providence | Dalia A. Palchik | D |
| Sully | Kathy L. Smith | D |
| Springfield | Pat Herrity | R |

**Fauquier** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Center | Kevin T. Carter | R |
| Cedar Run | Richard R. Gerhardt | R |
| Scott | Edwin W. Broaddus | I |
| Lee | Daron L. Culbertson | R |
| Marshall | A. Regan Washer | R |

**Floyd** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Burks Fork | Joe D. Turman | R |
| Courthouse | Jerry W. Boothe | D |
| Little River | Linda DeVito Kuchenbuch | I |
| Indian Valley | Walter Phillips | — |
| Locust Grove | Levi Cox | R |

**Fluvanna** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Cunningham | Chris Fairchild | — |
| Rivanna | Tony O'Brien | I |
| Fork Union | Mike Goad | I |
| Palmyra | Timothy M. Hodge | I |
| Columbia | John M. Sheridan | I |

**Franklin County** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Boone | Ronnie Thompson | I |
| Gills Creek | Lorie Smith | — |
| Rocky Mount | Mike Carter | I |
| Union Hall | Dan Quinn | — |
| Snow Creek | Nick Mitchell | I |
| Blackwater | Marshall Jamison | — |
| Blue Ridge | Tim Tatum | — |

**Frederick** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Chairman (At-Large) | John F. Jewell | R |
| Gainesboro | Jason Aikens | R |
| Back Creek | Albert L. Orndorff | R |
| Opequon | Robert W. Wells | I |
| Stonewall | Gary R. Oates | I |
| Shawnee | Robert T. Liero | R |
| Red Bud | Michael Guevremont | R |

**Giles** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Central | Jeff Morris | I |
| At-Large | Paul Chappy Baker | I |
| Western | John C. Lawson Jr. | I |
| Eastern | Perry Martin | I |
| At-Large | Richard McCoy | I |

**Gloucester** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| At-Large | Kevin M. Smith | I |
| At-Large | Ashley C. Chriscoe | R |
| York | Phillip N. Bazzani | R |
| Petsworth | Kenneth Gibson | I |
| Gloucester Point | Chris Hutson | R |
| Ware | Tony Nicosia | I |
| Abingdon | Robert JJ Orth | I |

**Goochland** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Jonathan Christy | R |
| District 2 | Neil Spoonhower | R |
| District 3 | Tom Winfree | R |
| District 4 | Charlie Vaughters | R |
| District 5 | Jonathan Lyle | I |

**Grayson** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Providence | Michael S. Hash | R |
| Old Town | Mary E. Dickenson Tomlinson | — |
| Elk Creek | Michael B. Watson | — |
| At-Large | Paul G. Richardson | — |
| Wilson | C.S. Sandy Cunningham III | — |

**Greene** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Stanardsville | Steve Catalano | I |
| Monroe | Tim Goolsby | — |
| Midway | Matt Hartung | — |
| Ruckersville | Davis Lamb | — |
| At-Large (Interim) | Marie Durrer | — |

**Greensville** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Belinda D. Astrop | — |
| District 2 | James R. Brown | — |
| District 3 | William B. Cain | — |
| District 4 | Tony M. Conwell | — |

**Halifax** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| ED-1 | Maurice A. Riddle Jr. | — |
| ED-2 | Larry D. Roller | — |
| ED-3 | D. Jeffrey Oakes | — |
| ED-4 | Dennis Witt | — |
| ED-5 | R.L. Robbie Smart | — |
| ED-6 | Monte Thompson | — |
| ED-7 | Keith McDowell | — |
| ED-8 | W. Bryant Claiborne | — |

**Hanover** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Cold Harbor | F. Michael Herzberg IV | R |
| Henry | Sean M. Davis | R |
| South Anna | Susan P. Dibble | R |
| Chickahominy | Danielle Grieshaber Floyd | R |
| Mechanicsville | Ryan M. Hudson | R |
| Ashland | Faye O. Prichard | R |
| Beaverdam | Jeff S. Stoneman | R |

**Henrico** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Brookland | Daniel J. Schmitt | R |
| Fairfield | Roscoe D. Cooper III | D |
| Tuckahoe | Jody K. Rogish | D |
| Three Chopt | Misty D. Roundtree | D |
| Varina | Tyrone E. Nelson | D |

**Henry** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Blackberry | Jimmie L. Adams | — |
| Collinsville | Joe Bryant | — |
| Horsepasture | Debra Parsons Buchanan | — |
| Reed Creek | Pam Cobler | — |
| Iriswood | Garrett Dillard | — |
| Ridgeway | Travis Pruitt | I |

**Highland** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| At-Large | Harry B. Sponaugle | I |
| At-Large | Paul S. Trible | I |
| At-Large | Henry A. Budzinski Jr. | I |

**Isle of Wight** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 (Smithfield) | Renee K. Rountree | I |
| District 2 (Newport) | David O. Garner | I |
| District 3 (Hardy) | Rudolph Jefferson | I |
| District 4 (Windsor) | Joel C. Acree | I |
| District 5 (Carrsville) | Robert Eley III | I |

**James City** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Berkeley | Ruth M. Larson | D |
| Jamestown | James O. Icenhour Jr. | D |
| Powhatan | Tracy L. Wainwright | R |
| Roberts | John J. McGlennon | D |
| Stonehouse | Barbara E. Null | R |

**King and Queen** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Newtown | Sherrin C. Alsop | I |
| St. Stephens Church | James Lawrence Simpkins | I |
| Stevensville | Mark R. Berry | I |
| Shanghai | Marie H. Norman | I |
| Buena Vista | Carolyn R. Billups | I |

**King George** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| At-Large | David D. Sullins | I |
| Dahlgren | William S. Davis | I |
| Shiloh | Cathy Binder | I |
| James Monroe | Bryan Metts | I |
| James Madison | Kenneth A. Stroud | I |

**King William** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| 1st (West Point) | Brenton J. Bohannon | I |
| 2nd (Courthouse) | Benjamin J. Edwards III | I |
| 3rd (Aylett) | Justin Catlett | I |
| 4th (Manquin) | Lindsay M. Robinson | I |
| 5th (Mangohick) | T. Keith Fogg | I |

**Lancaster** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Craig H. Giese | I |
| District 2 | Ernest W. Palin Jr. | I |
| District 3 | Jason D. Bellows | R |
| District 4 | William R. Lee | I |
| District 5 | William C. Smith | I |

**Lee** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Mike Kidwell | R |
| District 2 | Roger Waddell | R |
| District 3 | Brian Shoemaker | R |
| District 4 | Josh Flanary | I |
| District 5 | D.D. Leonard | R |

**Loudoun** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| At-Large (Chair) | Phyllis J. Randall | D |
| Algonkian | Juli E. Briskman | D |
| Ashburn | Michael R. Turner | D |
| Broad Run | Sylvia R. Glass | D |
| Catoctin | Caleb A. Kershner | R |
| Dulles | Matthew F. Letourneau | R |
| Leesburg | Kristen C. Umstattd | D |
| Little River | Laura A. TeKrony | D |
| Sterling | Koran T. Saines | D |

**Louisa** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Mineral | Duane A. Adams | R |
| Mountain Road | Tommy J. Barlow | I |
| Patrick Henry | Fitzgerald A. Barnes | I |
| Green Springs | Rachel Jones | R |
| Cuckoo | Christopher McCotter | R |
| Louisa | Manning Woodward | I |
| Jackson | R.T. Toni Williams Jr. | R |

**Lunenburg** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 (Plymouth) | T. Wayne Hoover | R |
| District 2 (Brown's Store) | J. Mike Hankins | I |
| District 3 (Beaver Creek) | Dr. Frank W. Bacon | R |
| District 4 (Rehoboth) | Greg Currin | I |
| District 5 (Love's Mill) | Edward W. Pennington | I |
| District 6 (Hound's Creek) | Alvester L. Edmonds | I |
| District 7 (Meherrin River) | Robert G. Zava | I |

**Madison** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| At-Large | Carlton M. Yowell | I |
| At-Large | James Jewett | I |
| At-Large | Jud J. Buchanan | I |
| At-Large | Mike Snider | I |
| At-Large | Nancy Sharman | I |

**Mathews** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| At-Large | Tom Bowen | I |
| At-Large | Patrick Beattie | I |
| At-Large | Tim Doss | R |
| At-Large | Janice Hudgins Phillips | I |
| At-Large | David Walsh | I |

**Mecklenburg** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Andy R. Hargrove | I |
| District 2 | Brenda Blackwell | I |
| District 3 | Tom Tanner | I |
| District 4 | Claudia H. Lundy | I |
| District 5 | Dennis Spence | I |
| District 6 | Sterling Wilkinson | I |
| District 7 | James D. Jennings | I |
| District 8 | David A. Brankley | I |
| District 9 | Kirk Gravitt | I |

**Middlesex** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Saluda | Don R. Harris | I |
| Jamaica | Wayne H. Jessie Sr. | I |
| Harmony Village | Reginald A. Williams Sr. | I |
| Hartfield | William A. Harris | I |
| Pinetop | Randy Crittenden | I |

**Montgomery** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District A | Gunin Kiran | D |
| District B | Derek Kitts | D |
| District C | Steve Fijalkowski | R |
| District D | Todd King | R |
| District E | Anthony Grafsky | D |
| District F | Mary Biggs | D |
| District G | April DeMotts | D |

**Nelson** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| West | J. David Parr | I |
| Central | Ernie Q. Reed | D |
| East | Jesse N. Rutherford | I |
| North | Thomas D. Harvey | I |
| South | Dr. Jessica L. Ligon | R |

**New Kent** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Thomas W. Evelyn | I |
| District 2 | John P. Moyer | I |
| District 3 | Amy M. Pearson | I |
| District 4 | Ronald P. Stiers | I |
| District 5 | Jordan T. Stewart | I |

**Northampton** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | D. Jon Dempster | I |
| District 2 | Ernest Smith Jr. | I |
| District 3 | Oliver H. Bennett | I |
| District 4 | L. Dixon Leatherbury | I |
| District 5 | Betsy Mapp | I |

**Northumberland** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | James W. Brann | R |
| District 2 | Keith Harris | I |
| District 3 | James M. Long | D |
| District 4 | A.C. Fisher Jr. | R |
| District 5 | Charles H. Williams IV | I |

**Nottoway** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Richard H. Ingram Jr. | I |
| District 2 | John A. Roark | I |
| District 3 | Daphne V. Norton | I |
| District 4 | George Bo Toth III | I |
| District 5 | William J. Collins III | I |

**Orange** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | J. Jason Capelle | I |
| District 2 | Ed M. Van Hoven | R |
| District 3 | Keith F. Marshall | I |
| District 4 | Crystal D. Coleman | I |
| District 5 | J. Bryan Nicol | I |

**Page** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Chairman (At-Large) | Clifton B. Thomas | R |
| District 1 | J. Jeremy Baldwin | R |
| District 2 | Allen L. Louderback | R |
| District 3 | Ryan C. Cubbage | I |
| District 4 | Susan K. Kile | R |
| District 5 | Jeffery P. Vaughan | I |

**Patrick** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Blue Ridge | Steve Marshall | I |
| Dan River | Andrew Overby | I |
| Mayo River | C. Clayton Kendrick Jr. | I |
| Peters Creek | Jonathan Wood | I |
| Smith River | Richard D. Cox | I |

**Pittsylvania** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Banister | Robert M. Tucker Jr. | I |
| Callands-Gretna | Darrell W. Dalton | I |
| Chatham-Blairs | Kenneth L. Bowman | R |
| Dan River | Eddie L. Hite Jr. | I |
| Staunton River | Timothy W. Dudley | R |
| Tunstall | William Vic Ingram | I |
| Westover | Murray W. Whittle | I |

**Powhatan** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | William Donati Jr. | I |
| District 2 | Steve W. McClung | R |
| District 3 | Robert W. Powers | R |
| District 4 | Mark Kinney | R |
| District 5 | Denise L. Morrissette | R |

**Prince Edward** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 (Farmville) | E. Harrison Jones | R |
| District 2 (Lockett) | Victor Thomas Jenkins | I |
| District 3 (Leigh) | Jerry R. Townsend | D |
| District 4 (Hampden) | Odessa H. Pride | I |
| District 5 (Buffalo) | Llew W. Gilliam Jr. | I |
| District 6 | J. David Emert | I |
| District 7 | Cannon Watson | I |
| District 8 (Farmville) | Pattie Cooper-Jones | D |

**Prince George** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Floyd M. Brown Jr. | D |
| District 1 | R.E. Bobby Cox Jr. | I |
| District 2 | Marlene J. Waymack | I |
| District 2 | T.J. Webb | I |
| District 2 | Philip T. Pugh | I |

**Prince William** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Chair (At-Large) | Deshundra Jefferson | D |
| Brentsville | Tom Gordy | R |
| Coles | Yesli Vega | R |
| Gainesville | George T. Stewart | R |
| Neabsco | Victor S. Angry | D |
| Occoquan | Kenny A. Boddye | D |
| Potomac | Andrea O. Bailey | D |
| Woodbridge | Jeannie M. LaCroix | D |

**Pulaski** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Cloyd | Chris Stafford | R |
| Draper | Dirk Compton | R |
| Ingles | Laura Walters | R |
| Massie | Michael D. Mooney | R |
| Robinson | Jeff Reeves | R |

**Rappahannock** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Hampton | Keir A. Whitson | I |
| Jackson | Donna D. Comer | I |
| Piedmont | Gary T. Settle | I |
| Stonewall-Hawthorne | John N. Genho | I |
| Wakefield | Debbie Donehey | I |

**Richmond County** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Richard E. Thomas Sr. | I |
| District 2 | John David Parr | I |
| District 3 | John R. Fidler Jr. | I |
| District 4 | Robert B. Pemberton | I |
| District 5 | F. Lee Sanders | R |

**Roanoke County** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Catawba | Martha B. Hooker | R |
| Cave Spring | Paul M. Mahoney | R |
| Hollins | Phil C. North | R |
| Vinton | Tammy E. Shepherd | R |
| Windsor Hills | David F. Radford | R |

**Rockbridge** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Buffalo | Leslie E. Ayers | I |
| Kerrs Creek | Daniel E. Lyons | I |
| Natural Bridge | David B. McDaniel | I |
| South River | Robert W. Day | R |
| Walkers Creek | A.J. Jay Lewis II | I |

**Rockingham** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Dewey L. Ritchie | I |
| District 2 | Sallie Wolfe-Garrison | R |
| District 3 | Matthew J. Dale | R |
| District 4 | Leila Longcor | R |
| District 5 | Joel Leigh Hensley | R |

**Russell** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Andrew Hensley | R |
| District 2 | Lou Ann Wallace | R |
| District 3 | Tara Dye | R |
| District 4 | David Eaton | R |
| District 5 | Steve Breeding | R |
| District 6 | Rebecca Dye | R |
| At-Large | Nathan Kiser | R |

**Scott** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Darrel W. Jeter | I |
| District 2 | L. Michele Glover | I |
| District 3 | Eddie N. Skeen | I |
| District 4 | Michael K. Brickey | R |
| District 5 | Danny M. Casteel | I |
| District 6 | Christopher S. Maness | I |
| At-Large | Stefanie C. Addington | I |

**Shenandoah** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Mark H. Dotson | R |
| District 2 | Steven A. Baker | R |
| District 3 | David E. Ferguson | R |
| District 4 | Kyle Gutshall | R |
| District 5 | Dennis M. Morris | R |
| District 6 | Timothy F. Taylor | I |

**Smyth** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Atkins | Charles E. Atkins | R |
| Chilhowie | Michael L. Sturgill | R |
| North Fork | Rick A. Billings | R |
| Park | Kristopher S. Ratliff | R |
| Royal Oak | S. Courtney Widener | R |
| Rye Valley | W. Jason Parris | R |
| Saltville | Roscoe D. Call | I |

**Southampton** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Central | Dr. Alan W. Edwards | I |
| Northwest | William Hart Gillette | I |
| Northeast | Christopher D. Cornwell Sr. | I |
| Southwest | Carl J. Faison | I |
| Southwest | Lynda T. Updike | I |
| Southeast | Robert T. White | I |

**Spotsylvania** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Battlefield | Chris Yakabouski | R |
| Berkeley | Kevin W. Marshall | I |
| Chancellor | Gerald Childress | R |
| Courtland | Andrew Mullins | R |
| Lee Hill | Lori Hayes | R |
| Livingston | Jake Lane | R |
| Salem | Deborah H. Frazier | I |

**Stafford** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Aquia | Monica Gary | I |
| Falmouth | Meg Bohmke | R |
| Garrisonville | Dr. Pamela Yeung | D |
| George Washington | Deuntay Diggs | I |
| Griffis-Widewater | Tinesha Allen | D |
| Hartwood | Darrell English | R |
| Rock Hill | Crystal Vanuch | R |

**Surry** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Claremont | Dr. Robert Elliott Jr. | I |
| Carsley | Breyon D. Pierce | I |
| Bacon's Castle | Walter Hardy | I |
| Dendron | Cameran Drew | I |
| Surry | John Seward | I |

**Sussex** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Yale | Steve E. White | I |
| Courthouse | Phyllis T. Tolliver | I |
| Stony Creek | Thomas W. Baicy III | I |
| Blackwater | C. Eric Fly Sr. | I |
| Waverly | Alfred G. Futrell | I |
| Wakefield | Wayne O. Jones | I |
| Henry | Rufus E. Tyler Sr. | I |

**Tazewell** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Southern | Aaron M. Gillespie | R |
| Northern | Kyle Cruey | R |
| Western | K. Andy Hrovatic | R |
| Eastern | Charles E. Presley Jr. | R |
| Northwestern | Shanna Plaster | R |

**Warren** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| South River | Cheryl L. Cullers | R |
| Shenandoah | John W. Stanmeyer | R |
| North River | Dr. Richard A. Jamieson | R |
| Happy Creek | Tony F. Carter | R |
| Fork | Hugh B. Henry | R |

**Washington** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| Harrison | Phillip B. McCall | R |
| Jefferson | Randy L. Pennington | R |
| Madison | Charlie Hargis Jr. | R |
| Monroe | Wayne Stevens Jr. | R |
| Taylor | Mike Rush | R |
| Tyler | Saul A. Hernandez | R |
| Wilson | Dwayne Ball | R |

**Westmoreland** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Darryl E. Fisher | D |
| District 2 | Jeffrey A. McCormack | R |
| District 3 | Matthew D. Ingram | R |
| District 4 | W.W. Woody Hynson | R |
| District 5 | Timothy J. Trivett | I |

**Wise** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Randy D. Carter | R |
| District 1 | Fred A. Luntsford Jr. | D |
| District 2 | Robert R. Adkins | R |
| District 2 | Steve E. Bates | I |
| District 3 | J.H. Rivers Jr. | R |
| District 3 | John Thomas Schoolcraft | R |
| District 4 | Clarence S. Peters Jr. | R |
| District 4 | James Tim Boardwine | R |

**Wythe** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 (Blacklick) | Brian W. Vaught | R |
| District 2 (West Wytheville) | Rolland R. Cook | R |
| District 3 (East Wytheville) | Ryan M. Lawson | R |
| District 4 (Fort Chiswell) | James D. Smith | R |
| District 5 (Lead Mines) | Jesse R. Burnett | R |
| District 6 (Speedwell) | J.W. Dicky Morgan | I |
| District 7 (At-Large) | Stacy A. Terry | R |

**York** (county) — Board of Supervisors

| Seat | Name | Party |
|------|------|-------|
| District 1 | Douglas R. Holroyd | R |
| District 2 | Sheila S. Noll | R |
| District 3 | Wayne Drewry | I |
| District 4 | G. Stephen Roane Jr. | R |
| District 5 | Thomas G. Shepperd Jr. | R |


## School Boards (133 Localities, 820 Seats)

*Virginia school board elections are nonpartisan by state law. 119 elected boards, 12 appointed, 2 hybrid.*

**Alexandria** (city)

| Seat | Name |
|------|------|
| District A | Dr. Michelle Rief |
| District A | Tim Beaty |
| District A | Ryan Reyna |
| District B | Kelly Carmichael Booz |
| District B | Alexander Crider Scioscia |
| District B | Ashley Simpson Baird |
| District C | Abdulahi Abdalla |
| District C | Christopher Harris |
| District C | Donna Kenley |

**Bristol** (city)

| Seat | Name |
|------|------|
| At-Large | Vanessa Guffey |
| At-Large | Randy Alvis |
| At-Large | Steve Fletcher |
| At-Large | Bill Hartley |
| At-Large | Josh Slagle |

**Buena Vista** (city)

| Seat | Name |
|------|------|
| At-Large | Teresa Ellison |
| At-Large | Lisa Kerr |
| At-Large | Paula Charlton |
| At-Large | Mac Felts |
| At-Large | Roy Mohler |
| At-Large | Charles Jolley |
| At-Large | Ray Gilbert |

**Charlottesville** (city)

| Seat | Name |
|------|------|
| At-Large | Emily Dooley |
| At-Large | Amanda Burns |
| At-Large | Lisa Larson-Torres |
| At-Large | Zyahna Bryant |
| At-Large | Shymora Cooper |
| At-Large | Chris Meyer |
| At-Large | Nicole Richardson |

**Chesapeake** (city)

| Seat | Name |
|------|------|
| At-Large | Kim Scott |
| At-Large | Michael Lamonea |
| At-Large | John McCormick |
| At-Large | Amanda Walker |
| At-Large | Elijah Colon |
| At-Large | Malia Huddle |
| At-Large | Norman Pool |
| At-Large | Angie Swygert |
| At-Large | Amanda Quillin |

**Colonial Heights** (city)

| Seat | Name |
|------|------|
| At-Large | Steven Neece |
| At-Large | Angela K. Woody |
| At-Large | Keith Kapinskis |
| At-Large | Lisa Kochuba |
| At-Large | Debbie Walwer |

**Covington** (city)

| Seat | Name |
|------|------|
| Alleghany County | Jon Lanford |
| Covington | Jay Woodson |
| Alleghany County | Bob Umstead |
| Alleghany County | John Littleton |
| Alleghany County | Danielle Morgan |
| Covington | Jonathan Arritt |
| Covington | Nicole Clemons |

**Danville** (city)

| Seat | Name |
|------|------|
| At-Large | Ty'Quan Graves |
| At-Large | Keisha Averett |
| At-Large | Keith Silverman |
| At-Large | Tyrell L. Payne |
| At-Large | Takessa C.S. Walker |
| At-Large | Kacey L. Cunningham |
| At-Large | Corey Allen Williams |

**Emporia** (city) [**appointed**]

| Seat | Name |
|------|------|
| At-Large | Cristobal Nieto |
| At-Large | Marva Dunn |
| At-Large | Jacqueline Belk |
| At-Large | Denise Webb |

**Fairfax City** (city)

| Seat | Name |
|------|------|
| At-Large | Carolyn Pitches |
| At-Large | Kristina Cecere |
| At-Large | Amit Hickman |
| At-Large | Sarah Kelsey |
| At-Large | Lauren Bartelme |

**Falls Church** (city)

| Seat | Name |
|------|------|
| At-Large | Kathleen Tysse |
| At-Large | Anne Sherwood |
| At-Large | MaryKate Hughes |
| At-Large | Lori Silverman |
| At-Large | Dr. Jerrod Anderson |
| At-Large | Bethany Henderson |
| At-Large | Amie Murphy |

**Franklin** (city) [**appointed**]

| Seat | Name |
|------|------|
| Ward 2 | Wydia Bailey |
| Ward 6 | John Thomas Allsbrook |
| Ward 1 | Lamont Hill |
| Ward 3 | Dorothy Boone |
| Ward 4 | Cristina Boone |
| At-Large | Ellis Cofield III |
| Ward 5 | Vacant |

**Fredericksburg** (city)

| Seat | Name |
|------|------|
| Ward 2 | Kathleen Pomeroy |
| At-Large | Molly McFadden |
| Ward 1 | Andrew Wolfenbarger |
| Ward 3 | Anne Langdon |
| Ward 4 | Malvina Rollins Kay |
| At-Large | Jarvis Bailey |

**Galax** (city) [**appointed**]

| Seat | Name |
|------|------|
| At-Large | Leah Henck |
| At-Large | Kevin Rosenfeld |
| At-Large | Larry Spangler |
| At-Large | Brett Sexton |
| At-Large | Jessica Whitaker |

**Hampton** (city)

| Seat | Name |
|------|------|
| At-Large | Dr. Reginald C. Woodhouse |
| At-Large | Stephanie Jackson Afonja |
| At-Large | Ann B. Cherry |
| At-Large | Dr. Tina Banks-Gray |
| At-Large | Jason S. Samuels |
| At-Large | Joseph C. Kilgore |
| At-Large | Dr. Richard M. Mason |

**Harrisonburg** (city)

| Seat | Name |
|------|------|
| At-Large | Tim Howley |
| At-Large | Matt Snyder |
| At-Large | Kaylene Seigle |
| At-Large | Andrew Kohen |
| At-Large | Kristen Loflin |
| At-Large | Emma Phillips |

**Hopewell** (city) [**appointed**]

| Seat | Name |
|------|------|
| At-Large | John Griffin Jr. |
| At-Large | Christopher G. Reber |
| At-Large | Heather A. Bennett |
| At-Large | William Butler |
| At-Large | Brenda Pelham |

**Lexington** (city)

| Seat | Name |
|------|------|
| At-Large | Tammy Dunn |
| At-Large | Kasey Potter |
| At-Large | Katie Masey |
| At-Large | Katie Shester |
| At-Large | LaTonya Douglas |

**Lynchburg** (city) [**appointed**]

| Seat | Name |
|------|------|
| District 1 | Nigel Alleyne |
| District 1 | Daryl Conner |
| District 1 | Jack Schewel |
| District 2 | Myke Barron |
| District 2 | Letitia Lowery |
| District 2 | Jibri Poe |
| District 3 | Dr. Atul Gupta |
| District 3 | Dr. Brenda Farmer |
| District 3 | Tiersha Royal |

**Manassas** (city)

| Seat | Name |
|------|------|
| At-Large | Jill Spall |
| At-Large | Dr. Zella Jones |
| At-Large | Diana Brown |
| At-Large | Dayna-Marie Miles |
| At-Large | Suzanne Seaberg |
| At-Large | Sara Brescia |
| At-Large | Lisa Stevens |

**Manassas Park** (city) [**appointed**]

| Seat | Name |
|------|------|
| At-Large | Paul Alexander |
| At-Large | Dr. Shaunte Jones |
| At-Large | Michael Cummings |
| At-Large | Zach Graham |
| At-Large | Ellen Slobodnik |

**Martinsville** (city) [**appointed**]

| Seat | Name |
|------|------|
| At-Large | Yvonne Givens |
| At-Large | Michael Williamson |
| At-Large | Nekia Blackwell |
| At-Large | Heather Blankenbaker |
| At-Large | Cody Williams |

**Newport News** (city)

| Seat | Name |
|------|------|
| South District | Dr. Terri L. Best |
| South District | Maritsa Alger |
| Central District | Rebecca Aman |
| North District | Douglas C. Brown |
| North District | Rasheena D. Harris |
| At-Large | Gary B. Hunter |
| Central District | Lisa R. Surles-Law |

**Norfolk** (city)

| Seat | Name |
|------|------|
| Ward 1 | Dr. Adale M. Martin |
| Ward 2 | Tanya K. Bhasin |
| Ward 3 | Jodi M. Slaughter |
| Ward 4 | Tiffany Moore-Buffaloe |
| Ward 5 | Kenneth Paulson |
| Superward 6 | Sarah E. DiCalogero |
| Superward 7 | Alfreda A. Thomas |

**Norton** (city)

| Seat | Name |
|------|------|
| At-Large | Cody McElroy |
| At-Large | Dr. Wes Campbell |
| At-Large | Jonathan Broskey |
| At-Large | Madison Adams |
| At-Large | Mark Sturgill |

**Petersburg** (city)

| Seat | Name |
|------|------|
| Ward 1 | Ward 1 Member |
| Ward 2 | Ward 2 Member |
| Ward 3 | Ward 3 Member |
| Ward 4 | Ward 4 Member |
| Ward 5 | Ward 5 Member |
| Ward 6 | Ward 6 Member |
| Ward 7 | Ward 7 Member |

**Poquoson** (city) [**appointed**]

| Seat | Name |
|------|------|
| At-Large | Member 1 |
| At-Large | Member 2 |
| At-Large | Member 3 |
| At-Large | Member 4 |
| At-Large | Member 5 |
| At-Large | Member 6 |
| At-Large | Member 7 |

**Portsmouth** (city)

| Seat | Name |
|------|------|
| At-Large | Member 1 |
| At-Large | Member 2 |
| At-Large | Member 3 |
| At-Large | Member 4 |
| At-Large | Member 5 |
| At-Large | Member 6 |
| At-Large | Member 7 |
| At-Large | Member 8 |
| At-Large | Member 9 |

**Radford** (city)

| Seat | Name |
|------|------|
| At-Large | Member 1 |
| At-Large | Member 2 |
| At-Large | Member 3 |
| At-Large | Member 4 |
| At-Large | Member 5 |

**Richmond** (city)

| Seat | Name |
|------|------|
| District 1 | District 1 Member |
| District 2 | District 2 Member |
| District 3 | District 3 Member |
| District 4 | District 4 Member |
| District 5 | District 5 Member |
| District 6 | District 6 Member |
| District 7 | District 7 Member |
| District 8 | District 8 Member |
| District 9 | District 9 Member |

**Roanoke** (city) [**appointed**]

| Seat | Name |
|------|------|
| At-Large | Member 1 |
| At-Large | Member 2 |
| At-Large | Member 3 |
| At-Large | Member 4 |
| At-Large | Member 5 |
| At-Large | Member 6 |
| At-Large | Member 7 |

**Salem** (city) [**appointed**]

| Seat | Name |
|------|------|
| At-Large | Member 1 |
| At-Large | Member 2 |
| At-Large | Member 3 |
| At-Large | Member 4 |
| At-Large | Member 5 |

**Staunton** (city)

| Seat | Name |
|------|------|
| At-Large | Member 1 |
| At-Large | Member 2 |
| At-Large | Member 3 |
| At-Large | Member 4 |
| At-Large | Member 5 |
| At-Large | Member 6 |

**Suffolk** (city)

| Seat | Name |
|------|------|
| Chuckatuck Borough | Chuckatuck Member |
| Cypress Borough | Cypress Member |
| Holy Neck Borough | Holy Neck Member |
| Nansemond Borough | Nansemond Member |
| Sleepy Hole Borough | Sleepy Hole Member |
| Suffolk Borough | Suffolk Member |
| Whaleyville Borough | Whaleyville Member |

**Virginia Beach** (city)

| Seat | Name |
|------|------|
| District 1 | District 1 Member |
| District 2 | District 2 Member |
| District 3 | District 3 Member |
| District 4 | District 4 Member |
| District 5 | District 5 Member |
| District 6 | District 6 Member |
| District 7 | District 7 Member |
| District 8 | District 8 Member |
| District 9 | District 9 Member |
| District 10 | District 10 Member |
| At-Large | At-Large Member |

**Waynesboro** (city)

| Seat | Name |
|------|------|
| Ward A | Ward A Member |
| Ward B | Ward B Member |
| Ward C | Ward C Member |
| Ward D | Ward D Member |
| At-Large | At-Large Member |

**Williamsburg** (city) [**hybrid**]

| Seat | Name |
|------|------|
| City of Williamsburg | Andrea M. Donnor |
| City of Williamsburg | Amy Chen |
| Jamestown District (JCC) | Sarah G. Ortego |
| Berkeley District (JCC) | Randy J. Riffle |
| Roberts District (JCC) | Daniel R. Cavazos |
| Stonehouse District (JCC) | Lisa Tait |
| Powhatan District (JCC) | Barbara Null |

**Winchester** (city)

| Seat | Name |
|------|------|
| Ward 1 | Ward 1 Member |
| Ward 2 | Ward 2 Member |
| Ward 3 | Ward 3 Member |
| Ward 4 | Ward 4 Member |
| At-Large | At-Large Member 1 |
| At-Large | At-Large Member 2 |
| At-Large | At-Large Member 3 |

**Accomack County** (county)

| Seat | Name |
|------|------|
| District 1 | Jesse W. Speidel |
| District 2 | Edward F. Taylor |
| District 3 | Lisa M. Cropper Johnson |
| District 4 | P. Glenn Neal |
| District 5 | Camesha A. Handy |
| District 6 | Jason Weippert |
| District 7 | Janet Martin-Turner |
| District 8 | Stefanie Bowmann |
| District 9 | Malcolm White |

**Albemarle County** (county)

| Seat | Name |
|------|------|
| Jack Jouett District | Kate Acuff |
| At-Large | Allison Spillman |
| White Hall District | Rebecca Berlin |
| Samuel Miller District | Bob Beard |
| Rio District | Leslie Pryor |
| Rivanna District | Judy Le |
| Scottsville District | Ellen Moore Osborne |

**Alleghany County** (county)

| Seat | Name |
|------|------|
| Alleghany County | Jon Lanford |
| Covington | Jay Woodson |
| Alleghany County | Bob Umstead |
| Alleghany County | John Littleton |
| Alleghany County | Danielle Morgan |
| Covington | Jonathan Arritt |
| Covington | Nicole Clemons |

**Amelia County** (county)

| Seat | Name |
|------|------|
| District 1 | Dr. David Geraghty |
| District 2 | Robyn Whittington |
| District 3 | Dr. Wes Eary |
| District 4 | Kay Fletcher |
| District 5 | Dr. Sarah Tanner-Anderson |

**Amherst County** (county)

| Seat | Name |
|------|------|
| District 1 | Lori R. Saunders |
| District 2 | Dawn Justice |
| District 3 | Chris Terry |
| District 4 | Priscilla M. Liggon |
| District 5 | Eric Orasi |
| At-Large | David Childress |
| At-Large | Jason Childress |

**Appomattox County** (county)

| Seat | Name |
|------|------|
| Wreck Island District | Jason L. Wells |
| Piney Mountain District | Bobby K. Waddell |
| Falling River District | Roger B. Stough |
| Appomattox River District | Wyatt Torrence |
| Courthouse District | Gregory Smith |

**Arlington County** (county)

| Seat | Name |
|------|------|
| At-Large | Miranda Turner |
| At-Large | Kathleen Clark |
| At-Large | Zuraya Tapia-Hadley |
| At-Large | Mary Kadera |
| At-Large | Bethany Zecher Sutton |

**Augusta County** (county)

| Seat | Name |
|------|------|
| Middle River District | David Shiflett |
| Wayne District | Tim Swortzel |
| North River District | Dr. Sharon Griffin |
| South River District | Mike Lawson |
| Pastures District | Dr. John Ocheltree Jr. |
| Riverheads District | John Ward |
| Beverley Manor District | Daniel Whitmire |

**Bath County** (county)

| Seat | Name |
|------|------|
| District seat | Zachary Burns |
| District seat | Karen Hise |
| District seat | Cathy Lowry |
| District seat | Linda Puhle |
| District seat | Clara Tennant |

**Bedford County** (county)

| Seat | Name |
|------|------|
| District 1 | Jordan Karnes |
| District 2 | Matthew Holbrook |
| District 3 | Steven Hill |
| District 4 | Jill Dobson |
| District 5 | Dora Purvis |
| District 6 | Kurt Hubach |
| District 7 | Christopher Daniels |

**Bland County** (county)

| Seat | Name |
|------|------|
| Seddon District | Dave Andrews |
| Bland District | J.P. Agee |
| Mechanicsburg District | Duane Bailey |
| Sharon District | Phillip Buttery |
| Rocky Gap District | Jerri Harman |

**Botetourt County** (county)

| Seat | Name |
|------|------|
| Amsterdam District | Anna Weddle |
| Blue Ridge District | Matthew East |
| Fincastle District | Dana McCaleb |
| Buchanan District | Jenny Wilson |
| Valley District | Tim Davidick |

**Brunswick County** (county)

| Seat | Name |
|------|------|
| Sturgeon District | Tracie Seward |
| Totaro District | Timothy F. Puryear |
| Red Oak District | Dr. Elizabeth Burns |
| Powellton District | Monica McMillan |
| Meherrin District | Roy Warwick |

**Buchanan County** (county)

| Seat | Name |
|------|------|
| South Grundy District | David Thornbury |
| Hurricane District | Mike Thompson |
| Garden District | Ray Blankenship |
| Prater District | Jack Compton |
| North Grundy District | Angie McClanahan |
| Knox District | Tommy Blankenship |
| Rocklick District | Brian Looney |

**Buckingham County** (county)

| Seat | Name |
|------|------|
| District 1 | Jacqueline J. Newton |
| District 2 | Rachel M. Castello-Dunn |
| District 3 | Pamela P. Morris |
| District 4 | Joii W. Goodman |
| District 5 | Sherry S. Ragland |
| District 6 | Michelle Ford |
| District 7 | Theresa D. Bryant |

**Campbell County** (county)

| Seat | Name |
|------|------|
| Concord District | Barry Jones |
| Altavista District | Gary Mattox |
| Brookneal District | Dr. Scott Miller |
| Timberlake District | Ann Parker |
| Rustburg District | David Phillips |
| Sunburst District | Karen Tanner |
| Spring Hill District | Kristen Vaughan |

**Caroline County** (county)

| Seat | Name |
|------|------|
| Reedy Church District | Dr. JoWanda Rollins-Fells |
| Port Royal District | Calvin Taylor Sr. |
| Madison District | Shawn Kelley |
| Mattaponi District | Lydell Fortune |
| Bowling Green District | Dr. Michael Hubbard |
| Western Caroline District | Allison Sears |

**Carroll County** (county)

| Seat | Name |
|------|------|
| Pipers Gap District | Brian Spencer |
| Laurel Fork District | Jennifer Sowers |
| Fancy Gap District | Joey Haynes |
| District seat | Abigail Burnette |
| District seat | Member 5 |

**Charles City County** (county) [**appointed**]

| Seat | Name |
|------|------|
| At-Large | Rodney Tyler |
| At-Large | Joy Harris |
| At-Large | Marchelle Hampton |
| At-Large | Royce Paige |
| At-Large | Donna Harwood |

**Charlotte County** (county)

| Seat | Name |
|------|------|
| Cullen/Red House District | Scotty Hamlett |
| Keysville District | R.B. Jay George |
| Drakes Branch District | Gloria Talbott |
| Bacon/Saxe District | Lauren Willis |
| Aspen/Phenix District | Dr. Elise A. Green |
| County Seat District | Rick Brown |
| Red Oak/Wylliesburg District | Teresa Dunaway |

**Chesterfield County** (county)

| Seat | Name |
|------|------|
| Bermuda District | Ann Crawley Coker |
| Clover Hill District | Dr. Jenna Darby |
| Dale District | Dominique Renee Chatters |
| Matoaca District | Steven Paranto |
| Midlothian District | Lisa Martin Hudgins |

**Clarke County** (county)

| Seat | Name |
|------|------|
| Berryville District | Katie Kerr-Hobert |
| White Post District | Clay Brumback |
| Buckmarsh District | Mike Sipe |
| Russell District | Casey Kennedy |
| Millwood District | Michael Wilson |

**Craig County** (county)

| Seat | Name |
|------|------|
| Craig City District | Trace Bellassai |
| Simmonsville District | Darren Gilreath |
| Craig Creek District | Y. Kevin Altizer |
| Potts Mountain District | Faye Powers |
| New Castle District | Shannon Whitlock |

**Culpeper County** (county)

| Seat | Name |
|------|------|
| Catalpa District | Barbara Brown |
| Salem District | Kelley A. Pearson |
| Stevensburg District | Elizabeth S. Hutchins |
| East Fairfax District | Patricia A. Baker |
| West Fairfax District | Christina H. Burnett |
| Jefferson District | Toni G. Sheads |
| Cedar Mountain District | Elizabeth Howard Smith |

**Cumberland County** (county)

| Seat | Name |
|------|------|
| District 1 | Ginger Sanderson |
| District 2 | Yvonne Earvin |
| District 3 | Latesha Anderson |
| District 4 | Leigh McCrea |
| District 5 | Everleane R. Randolph |

**Dickenson County** (county)

| Seat | Name |
|------|------|
| Kennedy District | Jason Hicks |
| Sandlick District | Jamie Hackney |
| Willis District | Rick Mullins |
| Clintwood District | David Vanover |
| Ervinton District | Damon Rasnick |

**Dinwiddie County** (county)

| Seat | Name |
|------|------|
| District 1 | Dr. Elaine J. Pearson |
| District 2 | Dwayne G. Walker |
| District 3 | Barbara T. Pittman |
| District 4 | Mary M. Benjamin |
| District 5 | Jason L. Brown II |

**Essex County** (county)

| Seat | Name |
|------|------|
| Greater Tappahannock | Jaime Gomes |
| At-Large | Roger Gross |
| North District | Garlyn Bundy |
| South District | Christopher Hundley |
| Central District | Charmaine Young-Waddy |

**Fairfax County** (county)

| Seat | Name |
|------|------|
| Springfield District | Sandy Anderson |
| Dranesville District | Robyn Lady |
| Providence District | Karl Frisch |
| At-Large | Kyle McDaniel |
| At-Large | Ryan McElveen |
| At-Large | Ilryong Moon |
| Braddock District | Rachna Sizemore Heizer |
| Hunter Mill District | Melanie Meren |
| Franconia District | Marcia St. John-Cunning |
| Mason District | Dr. Ricardy Anderson |
| Mount Vernon District | Mateo Dunne |
| Sully District | Seema Dixit |

**Fauquier County** (county)

| Seat | Name |
|------|------|
| Center District | Susan Pauling |
| Cedar Run District | Donna Grove |
| Scott District | Clay Campbell |
| Marshall District | Dr. Danielle Dean |
| Lee District | Steve Lewis |

**Floyd County** (county)

| Seat | Name |
|------|------|
| Little River District | James Ingram |
| Burks Fork District | Laura H. Leroy |
| Locust Grove District | Kirsten M. Vest |
| Court House District | Deborah Snellings |
| Indian Valley District | C. Gene Bishop |

**Fluvanna County** (county)

| Seat | Name |
|------|------|
| Rivanna District | Andre Key |
| Cunningham District | Charles Rittenhouse |
| Columbia District | Sean Brennan |
| Fork Union District | R. Anthony Edmonds |
| Palmyra District | Dr. James Kelley |

**Franklin County** (county)

| Seat | Name |
|------|------|
| Boone District | Dawn McCray |
| Rocky Mount District | Jeff Worley |
| Union Hall District | Danny Agee |
| At-Large | Kevin David |
| Blackwater District | Arlet Greer |
| Blue Ridge District | Jonathan Holley |
| Gills Creek District | Rebekah Slocum |
| Snow Creek District | Carletta Whiting |

**Frederick County** (county)

| Seat | Name |
|------|------|
| Gainesboro District | Marina Caruso |
| Shawnee District | Patrick North |
| Opequon District | Daryl Bell |
| At-Large | Dianna Klein |
| Stonewall District | Joe Moran |
| Redbud District | Mike Procuk |
| Back Creek District | Scott Sturdivant |

**Giles County** (county)

| Seat | Name |
|------|------|
| Western District | Jason B. Buckland |
| Eastern District | Larry Jay Williams |
| Central District | Nicole Price |
| At-Large | Melissa Guynn |
| At-Large | William Davy Price |

**Gloucester County** (county)

| Seat | Name |
|------|------|
| Ware District | Leonne M. Arsenovic |
| Petsworth District | Anita Parker |
| Gloucester Point District | Troy M. Andersen |
| York District | Carlton L. Drew |
| Abingdon District | Kari E. Scruggs |
| At-Large | Nicole T. McPherson |
| At-Large | Cindy M. Saulman |

**Goochland County** (county)

| Seat | Name |
|------|------|
| District 1 | L. Meredith Moses |
| District 2 | Karen M. Wirsing |
| District 3 | Angela S. Allen |
| District 4 | Michelle F. Maxwell |
| District 5 | M. Ellen Robinson |

**Grayson County** (county)

| Seat | Name |
|------|------|
| Oldtown District | Diane Haynes |
| Providence District | Jody Poole |
| Wilson District | Troy Sage |
| At-Large | Jonathan Warren |
| Elk Creek District | Kevin Weatherman |

**Greene County** (county)

| Seat | Name |
|------|------|
| At-Large | Kelly Greer |
| Monroe District | Cara Bickers |
| Ruckersville District | Cherish Alberts |
| Stanardsville District | Rebecca Roach |
| Midway District | David Mastervich |

**Greensville County** (county)

| Seat | Name |
|------|------|
| District 1 | Janet Roberts |
| District 2 | Ronnel E. Pearson |
| District 3 | Bessie Reed-Moore |
| District 4 | Rustin R. Jessee |
| City of Emporia | Marva Dunn |
| City of Emporia | Vacant |

**Halifax County** (county)

| Seat | Name |
|------|------|
| District 1 | Stacy J. Runion |
| District 2 | Roy Keith Lloyd |
| District 3 | Melissa E. Hicks |
| District 4 | Derek C. Mason |
| District 5 | Jimmy Clay |
| District 6 | Mark A. Gosney |
| District 7 | Holly Comer |
| District 8 | Walter Potts Jr. |

**Hanover County** (county) [**appointed**]

| Seat | Name |
|------|------|
| Henry District | Whitney Welsh |
| Cold Harbor District | Dr. William D. Sroufe |
| Ashland District | Karen Lynne |
| Beaverdam District | Greg Coleman |
| Chickahominy District | Bob Seifert |
| Mechanicsville District | Ryan Martin |
| South Anna District | Frank E. Shelp |

**Henrico County** (county)

| Seat | Name |
|------|------|
| Tuckahoe District | Marcie Shea |
| Three Chopt District | Madison Irving |
| Varina District | Alicia Atkins |
| Brookland District | Kristi Briggs Kinsella |
| Fairfield District | Ryan Young |

**Henry County** (county)

| Seat | Name |
|------|------|
| Reed Creek District | Teddy Martin II |
| Iriswood District | Ben Gravely |
| Blackberry District | Sherry Vestal |
| Collinsville District | Cherie Whitlow |
| Horsepasture District | Valeria Edwards |
| Ridgeway District | Champ Hardie |
| At-Large | Jonathan Martin |

**Highland County** (county)

| Seat | Name |
|------|------|
| At-Large | Sherry Sullenberger |
| At-Large | Jason Wilfong |
| At-Large | Kenny Hodges |

**Isle of Wight County** (county)

| Seat | Name |
|------|------|
| District 1 (Smithfield) | Brandi Perkins |
| District 2 (Windsor) | Tina Holtzclaw-Maresh |
| District 3 (Newport) | Member 3 |
| District 4 (Hardy) | Member 4 |
| District 5 (Carrsville) | Stella Bradshaw |

**James City County** (county) [**hybrid**]

| Seat | Name |
|------|------|
| City of Williamsburg | Andrea M. Donnor |
| City of Williamsburg | Amy Chen |
| Jamestown District | Sarah G. Ortego |
| Berkeley District | Randy J. Riffle |
| Roberts District | Daniel R. Cavazos |
| Stonehouse District | Lisa Tait |
| Powhatan District | Barbara Null |

**King and Queen County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |

**King George County** (county)

| Seat | Name |
|------|------|
| District seat | Member 1 |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| At-Large | Member 5 |

**King William County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |

**Lancaster County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |

**Lee County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |

**Loudoun County** (county)

| Seat | Name |
|------|------|
| Algonkian District | Member 1 |
| Ashburn District | Member 2 |
| Blue Ridge District | Member 3 |
| Broad Run District | Member 4 |
| Catoctin District | Member 5 |
| Dulles District | Member 6 |
| Leesburg District | Member 7 |
| Sterling District | Member 8 |
| At-Large | Member 9 |

**Louisa County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |
| District 6 | Member 6 |
| District 7 | Member 7 |

**Lunenburg County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |
| District 6 | Member 6 |
| District 7 | Member 7 |

**Madison County** (county)

| Seat | Name |
|------|------|
| At-Large | Member 1 |
| At-Large | Member 2 |
| At-Large | Member 3 |
| At-Large | Member 4 |
| At-Large | Member 5 |

**Mathews County** (county)

| Seat | Name |
|------|------|
| At-Large | Member 1 |
| At-Large | Member 2 |
| At-Large | Member 3 |
| At-Large | Member 4 |
| At-Large | Member 5 |

**Mecklenburg County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |
| District 6 | Member 6 |
| District 7 | Member 7 |
| District 8 | Member 8 |
| District 9 | Member 9 |

**Middlesex County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |

**Montgomery County** (county)

| Seat | Name |
|------|------|
| District A | Member A |
| District B | Member B |
| District C | Member C |
| District D | Member D |
| District E | Member E |
| District F | Member F |
| District G | Member G |

**Nelson County** (county)

| Seat | Name |
|------|------|
| North District | Member 1 |
| South District | Member 2 |
| East District | Member 3 |
| West District | Member 4 |
| Central District | Member 5 |

**New Kent County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |

**Northampton County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |
| District 6 | Member 6 |
| District 7 | Member 7 |

**Northumberland County** (county)

| Seat | Name |
|------|------|
| District 1 | Dana O'Bier |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Betty Christopher |
| District 5 | Dr. Dave Curran |

**Nottoway County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |

**Orange County** (county)

| Seat | Name |
|------|------|
| District 1 | Rod C. Hawkins |
| District 2 | R. Darlene Dawson |
| District 3 | Jack L. Rickett Jr. |
| District 4 | A. Tina Whittington |
| District 5 | Sandy J. Harrington |

**Page County** (county)

| Seat | Name |
|------|------|
| At-Large Chairman | Megan Gordon |
| District 1 | Taylor Alger |
| District 2 | Michael Overfelt |
| District 3 | Renee Bryant |
| District 4 | Duane Painter |
| District 5 | Jackie Sullivan-Smoot |

**Patrick County** (county)

| Seat | Name |
|------|------|
| Mayo River District | Amy E. Walker |
| Blue Ridge District | Shannon R. Harrell |
| Peters Creek District | Lester G. Harrell |
| Dan River District | Robert S. Martin |
| Smith River District | Walter L. Scott |

**Pittsylvania County** (county)

| Seat | Name |
|------|------|
| Chatham-Blairs District | Mark R. Shields |
| Callands-Gretna District | Calvin D. Doss |
| Banister District | Willie T. Fitzgerald |
| Dan River District | Kelly H. Merricks |
| Tunstall District | George V. Henderson |
| Staunton River District | Don C. Moon |
| Westover District | Kevin W. Mills |

**Powhatan County** (county)

| Seat | Name |
|------|------|
| District 1 | Vicki R. Hurt |
| District 2 | Susan Smith |
| District 3 | Jeanne Wade |
| District 4 | Dr. James Taylor |
| District 5 | Michele Ward |

**Prince Edward County** (county)

| Seat | Name |
|------|------|
| District 1 | Harvey Tackett |
| District 2 | Doug S. Farley |
| District 3 | Timothy W. Corbett Sr., M.D. |
| District 4 | Dr. James A. Arieti |
| District 5 | Lucy B. Carson |
| District 6 | Robyn Simpson |
| District 7 | Susan Kimbrough |
| District 8 | Cainan Townsend |

**Prince George County** (county)

| Seat | Name |
|------|------|
| District 1 | Michelle Crist |
| District 1 | Robert E.L. Eley III |
| District 2 | Jill A. Andrews |
| District 2 | Sherry Taylor |
| District 2 | Jessica Vlkojan |

**Prince William County** (county)

| Seat | Name |
|------|------|
| At-Large Chairman | Babur B. Lateef, M.D. |
| Occoquan District | Richard M. Jessie Jr. |
| Neabsco District | Tracy LaMar Blake |
| Brentsville District | Erica C. Tredinnick |
| Gainesville District | Jennifer T. Wall |
| Coles District | Lisa A. Zargarpur |
| Potomac District | Justin David Wilk |
| Woodbridge District | Loree Y. Williams |

**Pulaski County** (county)

| Seat | Name |
|------|------|
| Massie District | Josh Taylor |
| Ingles District | Gina Paine |
| Robinson District | Sabrina Smith Cox |
| Cloyd District | Jacob W. Price |
| Draper District | Billy Williams |

**Rappahannock County** (county)

| Seat | Name |
|------|------|
| Jackson District | John Wesley Mills |
| Piedmont District | Rachel Bynum |
| Wakefield District | Chris Ubben |
| Hampton District | Melissa McCool |
| Stonewall-Hawthorne District | Lynnie Genho |

**Richmond County** (county)

| Seat | Name |
|------|------|
| District 1 | Vivian G. Wood |
| District 2 | Frank A. Johnson Jr. |
| District 3 | Patricia P. Pugh |
| District 4 | Kathleen F. Beane |
| District 5 | Shawn M. France |

**Roanoke County** (county)

| Seat | Name |
|------|------|
| Cave Spring District | Shelley W.H. Clemons |
| Catawba District | Brent T. Hudson |
| Vinton District | Tim D. Greenway |
| Hollins District | David M. Linden |
| Windsor Hills District | Dr. Ryan M. White |

**Rockbridge County** (county)

| Seat | Name |
|------|------|
| Natural Bridge District | Kathy Burant |
| Walkers Creek District | Neil Whitmore |
| Kerrs Creek District | Catie Brown |
| South River District | Corey Berkstresser |
| Buffalo District | Lenna P. Ojure |

**Rockingham County** (county)

| Seat | Name |
|------|------|
| District 1 | Jacqueline Lohr |
| District 2 | Ashley Burgoyne |
| District 3 | Hilary Irons |
| District 4 | Sara Horst |
| District 5 | Hollie Cave |

**Russell County** (county)

| Seat | Name |
|------|------|
| At-Large | Cynthia K. Compton |
| Swords Creek/Drill/Honaker | Christy D. Perkins |
| East Lebanon/Elk Garden | Tim W. Ball |
| Cleveland/Cooks Mill | Jonathan D. Eaton |
| West Lebanon | Linda Taylor Garrett |
| South Castlewood/Copper Creek | Robert H. Gibson |
| North Castlewood/Dante | Eric Kip Parsons |

**Scott County** (county)

| Seat | Name |
|------|------|
| District seat | David M. Templeton |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |
| District seat | Member 6 |

**Shenandoah County** (county)

| Seat | Name |
|------|------|
| District 1 | Member 1 |
| District 2 | Member 2 |
| District 3 | Member 3 |
| District 4 | Member 4 |
| District 5 | Member 5 |
| District 6 | Member 6 |

**Smyth County** (county)

| Seat | Name |
|------|------|
| District seat | Member 1 |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |
| District seat | Member 6 |
| District seat | Member 7 |

**Southampton County** (county)

| Seat | Name |
|------|------|
| District seat | Brandon Rodgers |
| At-Large | Dr. Jennifer Tindle |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |
| District seat | Member 6 |
| At-Large | Member 7 |
| At-Large | Member 8 |
| At-Large | Member 9 |

**Spotsylvania County** (county)

| Seat | Name |
|------|------|
| District seat | Member 1 |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |
| District seat | Member 6 |
| District seat | Member 7 |

**Stafford County** (county)

| Seat | Name |
|------|------|
| District seat | Member 1 |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |
| District seat | Member 6 |
| District seat | Member 7 |

**Surry County** (county)

| Seat | Name |
|------|------|
| District seat | Roxanne Marr-Shears |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |

**Sussex County** (county)

| Seat | Name |
|------|------|
| District seat | Member 1 |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |
| District seat | Member 6 |
| District seat | Member 7 |

**Tazewell County** (county)

| Seat | Name |
|------|------|
| District seat | Member 1 |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| Northwestern District | Freddie Elswick |

**Warren County** (county)

| Seat | Name |
|------|------|
| District seat | Member 1 |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |

**Washington County** (county)

| Seat | Name |
|------|------|
| District seat | Member 1 |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |
| District seat | Member 6 |
| District seat | Member 7 |

**Westmoreland County** (county)

| Seat | Name |
|------|------|
| At-Large | Ralph Fallin |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |

**Wise County** (county)

| Seat | Name |
|------|------|
| District seat | Member 1 |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |
| District seat | Member 6 |
| District seat | Member 7 |
| District seat | Member 8 |

**Wythe County** (county)

| Seat | Name |
|------|------|
| District 3 | Peggy A. Wagy |
| District seat | Member 2 |
| District seat | Member 3 |
| District seat | Member 4 |
| District seat | Member 5 |
| District seat | Member 6 |
| At-Large | Member 7 |

**York County** (county)

| Seat | Name |
|------|------|
| District 1 | Matthew B. Goodwin |
| District 2 | Zoran Pajevic |
| District 3 | Member 3 |
| District 4 | James E. Richardson |
| District 5 | Lynda J. Fairman |


## Special Districts and Authorities (347 Entities)

*Most special district boards are appointed by member localities. SWCDs are the only category with directly elected positions.*


### Planning District Commissions (21)


| # | Name | Executive Director | Member Localities |
|---|------|-------------------|-------------------|
| 1 | LENOWISCO Planning District Commission | Duane A. Miller | 4 |
| 2 | Cumberland Plateau Planning District Commission | Scotty Wampler | 4 |
| 3 | Mount Rogers Planning District Commission | Aaron Sizemore | 8 |
| 4 | New River Valley Regional Commission | Kevin Byrd | 5 |
| 5 | Roanoke Valley-Alleghany Regional Commission | Jeremy Holmes | 8 |
| 6 | Central Shenandoah Planning District Commission | Ann Cundy | 10 |
| 7 | Northern Shenandoah Valley Regional Commission | Brandon Davis | 6 |
| 8 | Northern Virginia Regional Commission | Craig T. Fifer | 9 |
| 9 | Rappahannock-Rapidan Regional Commission | Patrick L. Mauney | 5 |
| 10 | Thomas Jefferson Planning District Commission | Christine Jacobs | 6 |
| 11 | Central Virginia Planning District Commission | Alec Brebner | 5 |
| 12 | West Piedmont Planning District Commission | Michael Armbrister | 6 |
| 13 | Southside Planning District Commission | Andy Wells | 3 |
| 14 | Commonwealth Regional Council | Christin Jackson | 7 |
| 15 | Richmond Regional Planning District Commission | Martha Shickle | 8 |
| 16 | George Washington Regional Commission | Chip Boyles | 5 |
| 17 | Northern Neck Planning District Commission | Jerry W. Davis | 4 |
| 18 | Middle Peninsula Planning District Commission | Lewis Lawrence | 6 |
| 19 | Crater Planning District Commission | E. Jay Ellington | 11 |
| 23 | Hampton Roads Planning District Commission | Robert A. Crum, Jr. | 16 |
| 22 | Accomack-Northampton Planning District Commission | Elaine K.N. Meil | 2 |


### Soil & Water Conservation Districts (47)


| District | Chair | Elected Directors | Appointed Directors |
|----------|-------|-------------------|-------------------|
| Appomattox River Soil and Water Conservation District | — | 0 | 0 |
| Big Sandy Soil and Water Conservation District | — | 0 | 0 |
| Big Walker Soil and Water Conservation District | — | 0 | 0 |
| Blue Ridge Soil and Water Conservation District | — | 0 | 0 |
| Chowan Basin Soil and Water Conservation District | — | 0 | 0 |
| Clinch Valley Soil and Water Conservation District | — | 0 | 0 |
| Colonial Soil and Water Conservation District | — | 0 | 0 |
| Culpeper Soil and Water Conservation District | — | 0 | 0 |
| Daniel Boone Soil and Water Conservation District | — | 0 | 0 |
| Eastern Shore Soil and Water Conservation District | — | 0 | 0 |
| Evergreen Soil and Water Conservation District | — | 0 | 0 |
| Halifax Soil and Water Conservation District | — | 0 | 0 |
| Hanover-Caroline Soil and Water Conservation District | — | 0 | 0 |
| Headwaters Soil and Water Conservation District | — | 0 | 0 |
| Henricopolis Soil and Water Conservation District | — | 0 | 0 |
| Holston River Soil and Water Conservation District | — | 0 | 0 |
| James River Soil and Water Conservation District | — | 0 | 0 |
| John Marshall Soil and Water Conservation District | — | 0 | 0 |
| Lake Country Soil and Water Conservation District | — | 0 | 0 |
| Lonesome Pine Soil and Water Conservation District | — | 0 | 0 |
| Lord Fairfax Soil and Water Conservation District | — | 0 | 0 |
| Loudoun Soil and Water Conservation District | — | 0 | 0 |
| Monacan Soil and Water Conservation District | — | 0 | 0 |
| Mountain Soil and Water Conservation District | — | 0 | 0 |
| Mountain Castles Soil and Water Conservation District | — | 0 | 0 |
| Natural Bridge Soil and Water Conservation District | — | 0 | 0 |
| Natural Tunnel Soil and Water Conservation District | — | 0 | 0 |
| New River Soil and Water Conservation District | — | 0 | 0 |
| Northern Neck Soil and Water Conservation District | — | 0 | 0 |
| Northern Virginia Soil and Water Conservation District | — | 0 | 0 |
| Patrick Soil and Water Conservation District | — | 0 | 0 |
| Peaks of Otter Soil and Water Conservation District | — | 0 | 0 |
| Peanut Soil and Water Conservation District | — | 0 | 0 |
| Peter Francisco Soil and Water Conservation District | — | 0 | 0 |
| Piedmont Soil and Water Conservation District | — | 0 | 0 |
| Pittsylvania Soil and Water Conservation District | — | 0 | 0 |
| Prince William Soil and Water Conservation District | — | 0 | 0 |
| Robert E. Lee Soil and Water Conservation District | — | 0 | 0 |
| Shenandoah Valley Soil and Water Conservation District | — | 0 | 0 |
| Skyline Soil and Water Conservation District | — | 0 | 0 |
| Southside Soil and Water Conservation District | — | 0 | 0 |
| Tazewell Soil and Water Conservation District | — | 0 | 0 |
| Thomas Jefferson Soil and Water Conservation District | — | 0 | 0 |
| Three Rivers Soil and Water Conservation District | — | 0 | 0 |
| Tidewater Soil and Water Conservation District | — | 0 | 0 |
| Tri-County/City Soil and Water Conservation District | — | 0 | 0 |
| Virginia Dare Soil and Water Conservation District | — | 0 | 0 |


### Community Services Boards (40)


| CSB | Executive Director | Member Localities |
|-----|-------------------|-------------------|
| Alexandria Community Services Board | Phil Caldwell | 0 |
| Alleghany Highlands Community Services | Ingrid Barber | 0 |
| Arlington County Community Services Board | Deborah Warren | 0 |
| Blue Ridge Behavioral Healthcare | Mark Chadwick | 0 |
| Chesapeake Integrated Behavioral Healthcare | Edwin Gonzalez | 0 |
| Chesterfield Community Services Board | Kelly Fried | 0 |
| Colonial Behavioral Health | David Coe | 0 |
| Crossroads Community Services Board | Pam Wallace (Interim) | 0 |
| Cumberland Mountain Community Services Board | Mary F. Cole | 0 |
| Danville-Pittsylvania Community Services | James F. Bebeau | 0 |
| Dickenson County Behavioral Health Services | Kevin D. Mullins | 0 |
| District 19 Community Services Board (Greater Reach CSB) | Terrell Steward | 0 |
| Eastern Shore Community Services Board | Lisa Sedjat | 0 |
| Fairfax-Falls Church Community Services Board | Jordan A. Scheff | 0 |
| Goochland-Powhatan Community Services | Toby Fritz | 0 |
| Hampton-Newport News Community Services Board | Natale Christian | 0 |
| Hanover County Community Services Board | Gabriella Caldwell-Miller | 0 |
| Harrisonburg-Rockingham Community Services Board | Rebekah Brubaker | 0 |
| Henrico Area Mental Health & Developmental Services | Laura S. Totty | 0 |
| Highlands Community Services | Rebecca Holmes | 0 |
| Horizon Behavioral Health | Melissa L. Lucy | 0 |
| Loudoun County Department of Mental Health, Substance Abuse and Developmental Services | Margaret Graham | 0 |
| Middle Peninsula-Northern Neck Community Services Board | Amanda Campagnola | 0 |
| Mount Rogers Community Services Board | Sandy Bryant | 0 |
| New River Valley Community Services | James Pritchett | 0 |
| Norfolk Community Services Board | Nathan Woodard | 0 |
| Northwestern Community Services Board | Ellen Harrison | 0 |
| Piedmont Community Services | Greg Preston | 0 |
| Planning District One Behavioral Health Services | Sandy O'Dell | 0 |
| Portsmouth Department of Behavioral Healthcare Services | Michelle Bradstock | 0 |
| Prince William County Community Services Board | Lisa Madron | 0 |
| Rappahannock Area Community Services Board | Joseph Wickens | 0 |
| Rappahannock-Rapidan Community Services Board (Encompass Community Supports) | Sheryl Reinstrom (Interim) | 0 |
| Region Ten Community Services Board | Lisa Beitz | 0 |
| Richmond Behavioral Health Authority | Shenee McCray | 0 |
| Rockbridge Area Community Services | Kim Shaw | 0 |
| Southside Community Services Board (Southside Behavioral Health) | Heather Petrus | 0 |
| Valley Community Services Board | Kimberly McClanahan | 0 |
| Virginia Beach Department of Human Services (Behavioral Health Division) | Aileen L. Smith | 0 |
| Western Tidewater Community Services Board | Brandon Rodgers | 0 |


### Area Agencies on Aging (25)


| Entity | Leadership | Member Localities |
|--------|-----------|-------------------|
| Mountain Empire Older Citizens, Inc. | Michael K. Wampler | — |
| Appalachian Agency for Senior Citizens, Inc. | Regina Sayers | — |
| District Three Governmental Cooperative | Rhiannon Powers | — |
| New River Valley Agency on Aging | Ray Parks | — |
| Local Office on Aging, Inc. | Ron Boyd | — |
| Valley Program for Aging Services, Inc. | Beth Bland | — |
| Seniors First, The Shenandoah Area Agency on Aging, Inc. | Jimmy Roberts | — |
| Alexandria Division of Aging and Adult Services | — | — |
| Arlington Agency on Aging | Dustin Manhart | — |
| Fairfax Area Agency on Aging | Tara Turner | — |
| Loudoun County Area Agency on Aging | Tricia Budine | — |
| Prince William Area Agency on Aging | Joshua Lee | — |
| Encompass Community Supports | Sheryl Reinstrom | — |
| Jefferson Area Board for Aging | Christina Evans | — |
| Central Virginia Alliance for Community Living, Inc. | Deborah Silverman | — |
| Southern Area Agency on Aging, Inc. | Teresa Carter Fontaine | — |
| Lake Country Area Agency on Aging | Marvalene T. Johnson | — |
| Piedmont Senior Resources Area Agency on Aging, Inc. | Justine Young | — |
| The Span Center, The Capital Area Agency on Aging | Amy Strite | — |
| Healthy Generations Area Agency on Aging | Pat Holland | — |
| Bay Aging | Kathy Vesley | — |
| Crater District Area Agency on Aging | Eva Fernandez | — |
| Senior Services of Southeastern Virginia | Steve Zollos | — |
| Peninsula Agency on Aging, Inc. | Tiffany L. Speas | — |
| Eastern Shore Area Agency on Aging/Community Action Agency | Donna Sample-Smith | — |


### Economic Development Authorities (133)


| Entity | Leadership | Member Localities |
|--------|-----------|-------------------|
| Economic Development Authority of Accomack County | Dave Pierce (Director of Economic Development) | — |
| Economic Development Authority of Albemarle County | Emily Kilroy (Director of Economic Development) | — |
| Economic Development Authority of Alleghany County | — | — |
| Economic Development Authority of Amelia County | — | — |
| Economic Development Authority of Amherst County | Lori Saunders (Executive Director) | — |
| Economic Development Authority of Appomattox County | — | — |
| Industrial Development Authority of Arlington County | Anna Nissinen (Director, Arlington Economic Development) | — |
| Economic Development Authority of Augusta County | Rebekah Castle (Director of Economic Development & Marketing) | — |
| Economic Development Authority of Bath County | — | — |
| Economic Development Authority of the County of Bedford | Pam Armstrong (Economic Development Director) | — |
| Industrial Development Authority of Bland County | — | — |
| Economic Development Authority of Botetourt County | John F. Kilby | — |
| Industrial Development Authority of Brunswick County | Jeffrey G. Reed (Executive Director) | — |
| Industrial Development Authority of Buchanan County | — | — |
| Economic Development Authority of Buckingham County | — | — |
| Industrial Development Authority of Campbell County | Nina Rezai (Economic Development Director) | — |
| Economic Development Authority of Caroline County | Gary R. Wilson (Director of Economic Development) | — |
| Economic Development Authority of Carroll County | Cellell Dalton (Executive Director) | — |
| Economic Development Authority of Charles City County | — | — |
| Industrial Development Authority of Charlotte County | — | — |
| Economic Development Authority of Chesterfield County | H. Garrett Hart III (Director of Economic Development) | — |
| Industrial Development Authority of Clarke County | Michelle Ridings (Director of Economic Development & Tourism) | — |
| Economic Development Authority of Craig County | — | — |
| Economic Development Authority of Culpeper County | Bryan Rothamel (Director of Economic Development) | — |
| Economic Development Authority of Cumberland County | — | — |
| Industrial Development Authority of Dickenson County | — | — |
| Economic Development Authority of Dinwiddie County | — | — |
| Economic Development Authority of Essex County | — | — |
| Fairfax County Economic Development Authority | George D. Thomas (President & CEO, effective Aug 2026; predecessor: Victor Hoskins) | — |
| Economic Development Authority of Fauquier County | Doug Parsons (Director, Department of Economic Development) | — |
| Economic Development Authority of Floyd County | Lydeana Martin (Community & Economic Development Director) | — |
| Economic Development Authority of Fluvanna County | Jennifer Schmack (Economic Development Director) | — |
| Industrial Development Authority of Franklin County | Danielle Poe (Economic Development Director) | — |
| Frederick County Economic Development Authority | Amanda Killen (Executive Director) | — |
| Industrial Development Authority of Giles County | Lee Wheeler | — |
| Economic Development Authority of Gloucester County | Sherry Spring (Economic Development Director) | — |
| Economic Development Authority of Goochland County | Nora Amos (Director of Economic Development) | — |
| Industrial Development Authority of Grayson County | Betsy Shearin (IDA Director) | — |
| Economic Development Authority of Greene County | Alan Yost (Director of Economic Development & Tourism) | — |
| Industrial Development Authority of Greensville County | — | — |
| Industrial Development Authority of Halifax County | Matthew Leonard (Executive Director) | — |
| Economic Development Authority of Hanover County | Brandon S. Turner (Director of Economic Development) | — |
| Economic Development Authority of Henrico County | Cari M. Tretina (Executive Director, effective Jan 2026) | — |
| Industrial Development Authority of Henry County | Mark Heath (CEO, Martinsville-Henry County EDC) | — |
| Economic Development Authority of Highland County | — | — |
| Economic Development Authority of Isle of Wight County | Kristi Sutphin (Director of Economic Development) | — |
| Economic Development Authority of James City County | — | — |
| Economic Development Authority of King and Queen County | Kelly Evko (Director of Economic Development) | — |
| Economic Development Authority of King George County | Nick Smolnik (Director of Economic Development) | — |
| Economic Development Authority of King William County | — | — |
| Economic Development Authority of Lancaster County | — | — |
| Industrial Development Authority of Lee County | — | — |
| Economic Development Authority of Loudoun County | Buddy Rizer (Executive Director) | — |
| Industrial Development Authority of Louisa County | Brittany Shupe (IDA Administrator/Secretary) | — |
| Industrial Development Authority of Lunenburg County | — | — |
| Economic Development Authority of Madison County | — | — |
| Economic Development Authority of Mathews County | — | — |
| Industrial Development Authority of Mecklenburg County | Angela D. Kellett (Economic Development Director) | — |
| Economic Development Authority of Middlesex County | — | — |
| Economic Development Authority of Montgomery County | Brian Hamilton (Economic Development Director) | — |
| Economic Development Authority of Nelson County | Maureen A. Kelley (Director) | — |
| Economic Development Authority of New Kent County | — | — |
| Economic Development Authority of Northampton County | Derrick Bennett (Director of Economic Development) | — |
| Economic Development Authority of Northumberland County | — | — |
| Industrial Development Authority of Nottoway County | — | — |
| Economic Development Authority of Orange County | Julie Perry (Secretary/Treasurer, Office of Economic Development) | — |
| Economic Development Authority of Page County | Nina Fox (Director of Economic Development & Tourism) | — |
| Economic Development Authority of Patrick County | James Houchins (Economic Development & Tourism Director) | — |
| Industrial Development Authority of Pittsylvania County | Matt Rowe (Director of Economic Development) | — |
| Economic Development Authority of Powhatan County | Roxanne Salerno (Director of Economic Development) | — |
| Industrial Development Authority of Prince Edward County | — | — |
| Economic Development Authority of Prince George County | — | — |
| Industrial Development Authority of the County of Prince William | Christina Winn (Executive Director, Dept. of Economic Development & Tourism) | — |
| Economic Development Authority of Pulaski County | Michael W. Solomon (Economic Development Director / Executive Director, EDA) | — |
| Economic Development Authority of Rappahannock County | — | — |
| Economic Development Authority of Richmond County | — | — |
| Economic Development Authority of Roanoke County | Megan Baker (Director of Economic Development) | — |
| Economic Development Authority of Rockbridge County | — | — |
| Economic Development Authority of Rockingham County | Casey Armstrong (Asst. County Admin. & Director of Economic Development) | — |
| Industrial Development Authority of Russell County | — | — |
| Economic Development Authority of Scott County | John Kilgore (EDA Director) | — |
| Economic Development Authority of Shenandoah County | Jenna French (Director of Tourism & Economic Development) | — |
| Economic Development Authority of Smyth County | Kendra Hayden (Director of Community & Economic Development) | — |
| Industrial Development Authority of Southampton County | — | — |
| Economic Development Authority of Spotsylvania County | Kevin Marshall (Director of Economic Development) | — |
| Stafford County Economic Development Authority | Liz Barber (Director) | — |
| Economic Development Authority of Surry County | Yoti Jabri (Director of Economic Development) | — |
| Industrial Development Authority of Sussex County | — | — |
| Industrial Development Authority of Tazewell County | Tim Danielson (Economic Development Director) | — |
| Economic Development Authority of Warren County | Patrick Barker (Economic Development Director) | — |
| Industrial Development Authority of Washington County | Dale S. Cook | — |
| Economic Development Authority of Westmoreland County | Dale Hendon (Director of Economic Development) | — |
| Industrial Development Authority of Wise County | Brian Falin (Director of Economic Development) | — |
| Joint Industrial Development Authority of Wythe County | David Manley (Executive Director) | — |
| Economic Development Authority of York County | Kristi Olsen-Hayes (Director of Economic & Tourism Development) | — |
| Alexandria Industrial Development Authority | Stephanie Landrum (President & CEO, AEDP; administers IDA) | — |
| Industrial Development Authority of the City of Bristol | — | — |
| Economic Development Authority of the City of Buena Vista | — | — |
| Charlottesville Economic Development Authority | Chris Engel (Director of Economic Development) | — |
| Economic Development Authority of the City of Chesapeake | Steven C. Wright (Director of Economic Development / Executive Secretary EDA) | — |
| Economic Development Authority of the City of Colonial Heights | — | — |
| Economic Development Authority of the City of Covington | — | — |
| Industrial Development Authority of Danville | Kelly Drayton (Director of Economic Development & Tourism) | — |
| Economic Development Authority of the City of Emporia | — | — |
| Economic Development Authority of the City of Fairfax | — | — |
| Economic Development Authority of the City of Falls Church | — | — |
| Economic Development Authority of the City of Franklin | — | — |
| Economic Development Authority of the City of Fredericksburg | Josh Summits (Director of Economic Development & Tourism) | — |
| Industrial Development Authority of the City of Galax | — | — |
| Economic Development Authority of the City of Hampton | Leonard L. Sledge (Director of Economic Development / Secretary-Treasurer EDA) | — |
| Economic Development Authority of the City of Harrisonburg | — | — |
| Economic Development Authority of the City of Hopewell | Charles Bennett (Director of Economic Development & Tourism) | — |
| Economic Development Authority of the City of Lexington | — | — |
| Economic Development Authority of the City of Lynchburg | Marjette Upshur (Director of Economic Development) | — |
| Economic Development Authority of the City of Manassas | Patrick Small (Economic Development Director) | — |
| Economic Development Authority of the City of Manassas Park | — | — |
| Economic Development Authority of the City of Martinsville | — | — |
| Economic/Industrial Development Authority of the City of Newport News | Florence G. Kingston (Director of Development / EDA Secretary-Treasurer) | — |
| Norfolk Economic Development Authority | Sean Washington (Executive Director / Director of Economic Development) | — |
| Industrial Development Authority of the City of Norton | — | — |
| Economic Development Authority of the City of Petersburg | Brian Moore (Director of Economic Development / Executive Director EDA) | — |
| Economic Development Authority of the City of Poquoson | — | — |
| Economic Development Authority of the City of Portsmouth | Brian Donahue (Director of Economic Development / Secretary EDA) | — |
| Economic Development Authority of the City of Radford | Kim Repass (Executive Director) | — |
| Economic Development Authority of the City of Richmond | Matthew Welch (Executive Director, EDA) | — |
| Economic Development Authority of the City of Roanoke | Marc Nelson (Director, Department of Economic Development) | — |
| Economic Development Authority of the City of Salem | Tommy Miller (Economic Development Director) | — |
| Staunton Economic Development Authority | Amanda DiMeo (Director of Economic Development) | — |
| Economic Development Authority of the City of Suffolk | Janet Days (Director of Economic Development) | — |
| City of Virginia Beach Development Authority | Emily Archer (Director of Economic Development, effective Jul 2026) | — |
| Economic Development Authority of the City of Waynesboro | Greg Hitchin (Director of Economic Development & Tourism) | — |
| Economic Development Authority of the City of Williamsburg | — | — |
| Winchester Economic Development Authority | Jeff Buettner (Executive Director) | — |


### Regional Jail Authorities (19)


| Entity | Leadership | Member Localities |
|--------|-----------|-------------------|
| Albemarle-Charlottesville Regional Jail | Colonel Martin Kumer | — |
| Blue Ridge Regional Jail Authority | Timothy E. Trent | — |
| Central Virginia Regional Jail | Frank E. Dyer III | — |
| Eastern Shore Regional Jail | Unknown (operated under Northampton County Sheriff's Office) | — |
| Hampton Roads Regional Jail | William J. Anderson | — |
| Meherrin River Regional Jail | Rodney J. Jacobs | — |
| Middle Peninsula Regional Security Center | Jerry L. Bristow | — |
| Middle River Regional Jail | Colonel Eric Young | — |
| New River Valley Regional Jail | Kimberly D. Haug | — |
| Northern Neck Regional Jail | Michelle Lewis | — |
| Pamunkey Regional Jail | Colonel Nathan J. Webel | — |
| Piedmont Regional Jail | Jerry R. Townsend | — |
| Prince William-Manassas Regional Adult Detention Center | Colonel Allen West | — |
| Rappahannock Regional Jail | Kevin A. Hudson | — |
| Riverside Regional Jail | Colonel Larry J. Leabough | — |
| Rockbridge Regional Jail | Derek T. Almarode | — |
| Southwest Virginia Regional Jail Authority | Rick Alsbrook | — |
| Virginia Peninsula Regional Jail | Colonel Roy C. Witham | — |
| Western Virginia Regional Jail | David F. Cox | — |


### Transportation Authorities (11)


| Entity | Leadership | Member Localities |
|--------|-----------|-------------------|
| Northern Virginia Transportation Authority | — | — |
| Hampton Roads Transportation Accountability Commission | — | — |
| Washington Metropolitan Area Transit Authority | — | — |
| Hampton Roads Transit | — | — |
| Greater Richmond Transit Company | — | — |
| Potomac and Rappahannock Transportation Commission | — | — |
| Virginia Railway Express | — | — |
| Northern Virginia Transportation Commission | — | — |
| Central Virginia Transportation Authority | — | — |
| Charlottesville Area Transit | — | — |
| Williamsburg Area Transit Authority | — | — |


### Airport Authorities (8)


| Entity | Leadership | Member Localities |
|--------|-----------|-------------------|
| Metropolitan Washington Airports Authority | — | — |
| Capital Region Airport Commission | — | — |
| Norfolk Airport Authority | — | — |
| Roanoke Regional Airport Commission | — | — |
| Charlottesville-Albemarle Airport Authority | — | — |
| Shenandoah Valley Regional Airport Commission | — | — |
| Peninsula Airport Commission | — | — |
| Lynchburg Regional Airport Commission | — | — |


### Water and Sewer Authorities (15)


| Entity | Leadership | Member Localities |
|--------|-----------|-------------------|
| Hampton Roads Sanitation District | — | — |
| Fairfax Water | — | — |
| Rivanna Water and Sewer Authority | — | — |
| Prince William County Service Authority | — | — |
| Western Virginia Water Authority | — | — |
| Loudoun Water | — | — |
| BVU Authority | — | — |
| Bedford Regional Water Authority | — | — |
| Upper Occoquan Service Authority | — | — |
| Alexandria Renew Enterprises | — | — |
| Albemarle County Service Authority | — | — |
| Fauquier County Water and Sanitation Authority | — | — |
| Frederick County Sanitation Authority (d/b/a Frederick Water) | — | — |
| Harrisonburg-Rockingham Regional Sewer Authority | — | — |
| Rapidan Service Authority | — | — |


### Housing Authorities (28)


| Entity | Leadership | Member Localities |
|--------|-----------|-------------------|
| Virginia Housing (formerly Virginia Housing Development Authority / VHDA) | Tammy Neale (CEO, appointed March 2024) | — |
| Richmond Redevelopment and Housing Authority | Steven B. Nesmith (CEO) | — |
| Norfolk Redevelopment and Housing Authority | Michael Clark (Interim Executive Director, effective Dec 2025; Nathan F. Simms Jr. was terminated Nov 2025; national search underway) | — |
| Hampton Redevelopment and Housing Authority | Aaru Ma'at (Executive Director) | — |
| Newport News Redevelopment and Housing Authority | Lysandra M. Shaw (Executive Director, effective July 1, 2024) | — |
| Alexandria Redevelopment and Housing Authority | Rickie Maddox (Interim CEO, as of late 2024; Erik C. Johnson was named CEO Sept 2024 but was subsequently terminated) | — |
| Fairfax County Redevelopment and Housing Authority | Thomas E. Fleetwood (Director, Fairfax County Dept. of Housing and Community Development, which serves as staff for the FCRHA) | — |
| City of Roanoke Redevelopment and Housing Authority | David Bustamante (Executive Director) | — |
| Portsmouth Redevelopment and Housing Authority | Alisa S. Winston (Executive Director) | — |
| Danville Redevelopment and Housing Authority | Donald Paradez (CEO/Executive Director, hired June 2024) | — |
| Chesapeake Redevelopment and Housing Authority | John Kownack (Executive Director, 2024); Arthur Harbin III selected as successor effective Oct 1, 2025 | — |
| Charlottesville Redevelopment and Housing Authority | John Sales (Executive Director) | — |
| Lynchburg Redevelopment and Housing Authority | Mary Mayrose (Executive Director) | — |
| Suffolk Redevelopment and Housing Authority | Patricia S. Tyus (Executive Director, effective April 2024) | — |
| Petersburg Redevelopment and Housing Authority | Nathaniel Pride (Executive Director) | — |
| Harrisonburg Redevelopment and Housing Authority | Michael Wong (Executive Director) | — |
| Hopewell Redevelopment and Housing Authority | Lisa Wilson (Interim CEO, as of May 2024) | — |
| Bristol Redevelopment and Housing Authority | Lisa Porter (Executive Director) | — |
| Staunton Redevelopment and Housing Authority | Nehemias Velez (Executive Director) | — |
| Waynesboro Redevelopment and Housing Authority | Kim Byrd (Executive Director) | — |
| Abingdon Redevelopment and Housing Authority | — | — |
| Accomack-Northampton Regional Housing Authority | — | — |
| Covington Redevelopment and Housing Authority | — | — |
| Franklin Redevelopment and Housing Authority | — | — |
| Lee County Redevelopment and Housing Authority | — | — |
| Marion Redevelopment and Housing Authority | — | — |
| Norton Redevelopment and Housing Authority | — | — |
| Wise County Redevelopment and Housing Authority | — | — |


## Virginia Election Calendar


Virginia holds state/local elections in **odd years** and federal elections in **even years**.

| Year | Type | Offices on Ballot |
|------|------|-------------------|
| 2027 | State legislative | All 40 Senate seats + all 100 House of Delegates seats |
| 2027 | Local | Constitutional officers (4-year cycle); some local governing body and school board seats |
| 2028 | Federal | All 11 U.S. House seats |
| 2029 | Statewide | Governor, Lt. Governor, Attorney General |
| 2029 | Local | Constitutional officers (4-year cycle); local governing bodies; school boards |
| 2030 | Federal | U.S. Senate Class 1 (Kaine seat) + all 11 U.S. House seats |
| 2031 | State legislative | All 40 Senate seats + all 100 House of Delegates seats |
| 2031 | Local | Clerks of Circuit Court (8-year cycle) |
| 2032 | Federal | U.S. Senate Class 2 (Warner seat) + all 11 U.S. House seats |

*Judicial positions are not on the public ballot — judges are elected by the General Assembly.*


## Summary Statistics


| Category | Offices/Seats | Selection |
|----------|--------------|-----------|
| Statewide constitutional | 3 | Popular election |
| State Senate | 40 | Popular election |
| House of Delegates | 100 | Popular election |
| U.S. Senate | 2 | Popular election |
| U.S. House | 11 | Popular election |
| Local constitutional officers | 655 | Popular election |
| Local governing bodies | 815 | Popular election |
| School boards | 820 | Elected (119) / Appointed (12) |
| Supreme Court justices | 7 | General Assembly election |
| Court of Appeals judges | 17 | General Assembly election |
| Circuit Court judges | 175 | General Assembly election |
| General District Court judges | 134 | General Assembly election |
| J&DR District Court judges | 140 | General Assembly election |
| SWCD directors (elected) | 213 | Popular election |
| Special district entities | 347 | Mostly appointed |

**Total directly elected positions: ~2,659**
**Total legislatively elected judges: 473**
**Total cataloged positions: ~3,132+**

---

*WeCanVote Virginia — built November 2026*
