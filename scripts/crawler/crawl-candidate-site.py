import re
import json
import urllib.parse
import requests
from bs4 import BeautifulSoup
from typing import Dict, List, Any, Set

class CandidateWebsiteCrawler:
    def __init__(self, target_url: str):
        self.target_url = target_url
        self.domain = urllib.parse.urlparse(target_url).netloc
        self.visited_urls: Set[str] = set()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        
        # Recognized social media domains
        self.social_domains = {
            "twitter": "twitter.com",
            "x": "x.com",
            "facebook": "facebook.com",
            "instagram": "instagram.com",
            "youtube": "youtube.com",
            "tiktok": "tiktok.com",
            "bsky": "bsky.app",
            "linkedin": "linkedin.com"
        }

        # Regex Patterns for Metadata Extraction
        self.zip_pattern = re.compile(r'\b[A-Z]{2}\s+(\d{5}(?:-\d{4})?)\b')
        self.office_patterns = [
            re.compile(r'running for\s+([A-Za-z0-9\.\s\-]+)', re.IGNORECASE),
            re.compile(r'for\s+(U\.S\.\s+Senate|U\.S\.\s+House|Governor|State\s+Senate|City\s+Council|Mayor)', re.IGNORECASE)
        ]
        self.state_abbr_pattern = re.compile(r'\b(AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY)\b')

    def _fetch_html(self, url: str) -> Optional[BeautifulSoup]:
        """Fetch and parse HTML content safely."""
        try:
            res = requests.get(url, headers=self.headers, timeout=10)
            if res.status_code == 200:
                return BeautifulSoup(res.text, 'html.parser')
        except Exception as e:
            print(f"[!] Error fetching {url}: {e}")
        return None

    def extract_social_handles(self, soup: BeautifulSoup) -> Dict[str, str]:
        """Extract social media profile IDs and links from <a> tags."""
        social_handles = {}
        for a_tag in soup.find_all('a', href=True):
            href = a_tag['href'].lower()
            for platform, domain in self.social_domains.items():
                if domain in href:
                    # Clean handle out of URL path
                    parsed = urllib.parse.urlparse(href)
                    path = parsed.path.strip('/')
                    if path and not path.startswith(('share', 'intent')):
                        handle = path.split('/')[0]
                        social_handles[platform] = handle
        return social_handles

    def extract_location_info(self, text: str) -> Dict[str, Optional[str]]:
        """Extract City, State, and Zip code from website text."""
        location = {"city": None, "state": None, "zip": None}
        
        # Match Zip Code and State
        zip_match = self.zip_pattern.search(text)
        if zip_match:
            location["zip"] = zip_match.group(1)
        
        state_match = self.state_abbr_pattern.search(text)
        if state_match:
            location["state"] = state_match.group(1)
            
        # Standard City, State Zip regex
        city_state_match = re.search(r'([A-Z][a-zA-Z\s]+),\s*([A-Z]{2})\s+(\d{5})', text)
        if city_state_match:
            location["city"] = city_state_match.group(1).strip()
            location["state"] = city_state_match.group(2)
            location["zip"] = city_state_match.group(3)
            
        return location

    def extract_office_and_party(self, text: str) -> Dict[str, Optional[str]]:
        """Detect party affiliation and political office target."""
        data = {"office": None, "party": None}
        
        # Detect Party
        if re.search(r'\b(Democrat|Democratic|Democrat for)\b', text, re.I):
            data["party"] = "Democratic Party"
        elif re.search(r'\b(Republican|GOP|Republican for)\b', text, re.I):
            data["party"] = "Republican Party"
        elif re.search(r'\b(Independent|Libertarian|Green Party)\b', text, re.I):
            data["party"] = "Third-Party / Independent"

        # Detect Office
        for pattern in self.office_patterns:
            match = pattern.search(text)
            if match:
                data["office"] = match.group(1).strip()
                break
                
        return data

    def extract_stances_and_bio(self, soup: BeautifulSoup) -> Dict[str, Any]:
        """Scrape stance headers and candidate biography."""
        stances = []
        bio_paragraphs = []

        # Find stances usually marked by headers (h2, h3) in issue sections
        for header in soup.find_all(['h2', 'h3']):
            header_text = header.get_text().strip()
            if len(header_text) > 5 and len(header_text) < 80:
                # Filter out operational headers
                if not any(k in header_text.lower() for k in ['donate', 'join', 'contact', 'privacy', 'menu']):
                    stances.append(header_text)

        # Grab first 3 body paragraphs as basic biography summary
        for p in soup.find_all('p'):
            text = p.get_text().strip()
            if len(text) > 100:  # Filter out small navigational snippets
                bio_paragraphs.append(text)
                if len(bio_paragraphs) >= 3:
                    break

        return {
            "stances": stances[:10],
            "bio": " ".join(bio_paragraphs)
        }

    def run_crawl(self) -> Dict[str, Any]:
        """Main crawler routine that navigates candidate pages."""
        print(f"[*] Crawling Homepage: {self.target_url}")
        home_soup = self._fetch_html(self.target_url)
        if not home_soup:
            return {}

        full_text = home_soup.get_text()
        
        # 1. Extract Social Handles
        social_handles = self.extract_social_handles(home_soup)

        # 2. Extract Location
        location = self.extract_location_info(full_text)

        # 3. Extract Office & Party
        office_party = self.extract_office_and_party(full_text)

        # 4. Find and crawl sub-pages (/about, /issues)
        issues_url = None
        for a in home_soup.find_all('a', href=True):
            href = a['href']
            if any(k in href.lower() for k in ['issue', 'platform', 'about', 'priorities']):
                issues_url = urllib.parse.urljoin(self.target_url, href)
                break

        stances_and_bio = {"stances": [], "bio": ""}
        if issues_url:
            print(f"[*] Crawling Stances/Bio Page: {issues_url}")
            sub_soup = self._fetch_html(issues_url)
            if sub_soup:
                stances_and_bio = self.extract_stances_and_bio(sub_soup)
                full_text += " " + sub_soup.get_text()
                # Re-check location and office if missed on homepage
                if not location["state"]:
                    location = self.extract_location_info(full_text)
                if not office_party["office"]:
                    office_party = self.extract_office_and_party(full_text)

        # 5. Build Standardized WeCanVote Output Schema
        candidate_json = {
            "id": f"cand_{self.domain.replace('.', '_')}",
            "metadata": {
                "full_name": home_soup.title.string.split('|')[0].strip() if home_soup.title else "Unknown Candidate",
                "office": office_party["office"] or "Target Office Unspecified",
                "party_affiliation": office_party["party"] or "Unknown",
                "jurisdiction": {
                    "city": location["city"],
                    "state": location["state"],
                    "zip_code": location["zip"]
                }
            },
            "phenotype_attributes": {
                "bio_summary": stances_and_bio["bio"],
                "platform_stances": stances_and_bio["stances"],
                "social_handles": social_handles,
                "official_website": self.target_url
            }
        }
        return candidate_json

# --- Execution Example ---
if __name__ == "__main__":
    # Test crawler on candidate website
    target_site = "https://example-candidate-site.com"
    crawler = CandidateWebsiteCrawler(target_site)
    extracted_candidate = crawler.run_crawl()
    
    print(json.dumps(extracted_candidate, indent=2))