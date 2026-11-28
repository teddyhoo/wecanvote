"""Tests for CMS detection."""
import pytest
from crawler.analysis.cms_detect import detect_cms


class TestMetaGeneratorDetection:
    """Test detection via <meta name="generator"> tag."""

    def test_drupal_generator(self):
        html = '<meta name="generator" content="Drupal 10 (https://www.drupal.org)">'
        assert detect_cms(html) == "Drupal (Drupal 10 (https://www.drupal.org))"

    def test_wordpress_generator(self):
        html = '<meta name="generator" content="WordPress 6.4">'
        assert detect_cms(html) == "WordPress (WordPress 6.4)"

    def test_joomla_generator(self):
        html = '<meta name="generator" content="Joomla! - Open Source Content Management">'
        assert detect_cms(html) == "Joomla (Joomla! - Open Source Content Management)"

    def test_civicplus_generator(self):
        html = '<meta name="generator" content="CivicPlus Content Management">'
        assert detect_cms(html) == "CivicPlus (CivicPlus Content Management)"

    def test_typo3_generator(self):
        html = '<meta name="generator" content="TYPO3 CMS">'
        assert detect_cms(html) == "TYPO3 (TYPO3 CMS)"

    def test_kentico_generator(self):
        html = '<meta name="generator" content="Kentico CMS 12.0">'
        assert detect_cms(html) == "Kentico (Kentico CMS 12.0)"

    def test_hubspot_generator(self):
        html = '<meta name="generator" content="HubSpot">'
        assert detect_cms(html) == "HubSpot (HubSpot)"

    def test_unknown_generator_returns_raw(self):
        html = '<meta name="generator" content="SomeObscureCMS 2.0">'
        assert detect_cms(html) == "SomeObscureCMS 2.0"

    def test_generator_reversed_attrs(self):
        """Generator tag with content before name attribute."""
        html = '<meta content="WordPress 6.4" name="generator">'
        assert detect_cms(html) == "WordPress (WordPress 6.4)"


class TestPatternDetection:
    """Test detection via HTML content patterns."""

    def test_wordpress_wp_content(self):
        html = '<link rel="stylesheet" href="/wp-content/themes/theme/style.css">'
        assert detect_cms(html) == "WordPress"

    def test_wordpress_wp_includes(self):
        html = '<script src="/wp-includes/js/jquery.min.js"></script>'
        assert detect_cms(html) == "WordPress"

    def test_drupal_settings(self):
        html = '<script>Drupal.settings = {}; drupal-settings-json</script>'
        assert detect_cms(html) == "Drupal"

    def test_drupal_sites_default(self):
        html = '<link href="/sites/default/files/css/style.css"> Drupal'
        assert detect_cms(html) == "Drupal"

    def test_civicplus_pattern(self):
        html = '<div class="civicplus-footer">Powered by CivicPlus</div>'
        assert detect_cms(html) == "CivicPlus"

    def test_granicus_civicengage(self):
        html = '<div>Powered by Granicus CivicEngage Platform</div>'
        assert detect_cms(html) == "Granicus CivicEngage"

    def test_squarespace(self):
        html = '<script src="//static1.squarespace.com/static/assets/main.js"></script>'
        assert detect_cms(html) == "Squarespace"

    def test_wix(self):
        html = '<meta http-equiv="X-Wix-Meta-Site-Id"><link href="//static.wix.com/style.css">'
        assert detect_cms(html) == "Wix"

    def test_finalsite(self):
        html = '<div class="finalsite-content">School Website</div>'
        assert detect_cms(html) == "Finalsite"

    def test_govoffice_in_html(self):
        html = '<div>Powered by GovOffice</div>'
        assert detect_cms(html) == "GovOffice"

    def test_govoffice_in_url(self):
        html = "<html><body>Welcome</body></html>"
        assert detect_cms(html, "http://www.townofexample.govoffice.com") == "GovOffice"

    def test_revize(self):
        html = '<div class="revize-container">Powered by Revize</div>'
        assert detect_cms(html) == "Revize"

    def test_sitecore(self):
        html = '<link href="/sitecore/media/library/style.css">'
        assert detect_cms(html) == "Sitecore"

    def test_webflow(self):
        html = '<div class="w-webflow-badge">Built on Webflow</div>'
        assert detect_cms(html) == "Webflow"

    def test_duda(self):
        html = '<script src="https://cdn.duda.co/assets/main.js">dudaone</script>'
        assert detect_cms(html) == "Duda"

    def test_schoolpointe_in_html(self):
        html = '<div>Powered by SchoolPointe</div>'
        assert detect_cms(html) == "SchoolPointe"

    def test_schoolpointe_in_url(self):
        html = "<html><body>School</body></html>"
        assert detect_cms(html, "https://www.example.schoolpointe.com") == "SchoolPointe"

    def test_virtual_towns(self):
        html = '<div>Powered by Virtual-Towns and Schools</div>'
        assert detect_cms(html) == "Virtual Towns & Schools"

    def test_vts_net(self):
        html = '<script src="https://cdn.vt-s.net/main.js"></script>'
        assert detect_cms(html) == "Virtual Towns & Schools"

    def test_evogov(self):
        html = '<div class="evogov-container">Powered by EvoGov</div>'
        assert detect_cms(html) == "EvoGov"

    def test_apptegy(self):
        html = '<div>Powered by Apptegy</div>'
        assert detect_cms(html) == "Apptegy"

    def test_thrillshare(self):
        html = '<script src="https://cdn.thrillshare.com/main.js"></script>'
        assert detect_cms(html) == "Apptegy"

    def test_opencities(self):
        html = '<div class="opencities-wrapper">Powered by OpenCities</div>'
        assert detect_cms(html) == "OpenCities"

    def test_dotnetnuke(self):
        html = '<div class="DnnModule" id="dnn_content">/DesktopModules/Module/View.ascx</div>'
        assert detect_cms(html) == "DotNetNuke"

    def test_nextjs(self):
        html = '<div id="__next"><script src="/_next/static/chunks/main.js"></script></div>'
        assert detect_cms(html) == "Next.js"

    def test_socs(self):
        html = '<div>SOCS - School district website builder</div>'
        assert detect_cms(html) == "SOCS"

    def test_rural_water(self):
        html = '<div>Powered by RuralWater Inc</div>'
        assert detect_cms(html) == "Rural Water Inc"


class TestNoDetection:
    """Test that plain HTML returns None."""

    def test_empty_html(self):
        assert detect_cms("") is None

    def test_plain_html(self):
        html = "<html><head><title>Welcome</title></head><body>Hello</body></html>"
        assert detect_cms(html) is None

    def test_no_false_positive_on_generic_page(self):
        html = """
        <html><head><title>City of Example</title></head>
        <body><h1>Welcome to the City</h1><p>Municipal government website</p></body>
        </html>
        """
        assert detect_cms(html) is None
