"""
test_scraper.py — Unit tests for the WikivoyageScraper (Phase 6).

Tests scraping, HTML parsing, cache mechanics, and crowd-hint flagging.
Uses `pytest-mock` to mock `httpx.get` so no actual network requests are made.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest import mock

import pytest
from requests.models import Response

from tools.wikivoyage_scraper import WikivoyageScraper


@pytest.fixture
def temp_cache_dir():
    with tempfile.TemporaryDirectory() as d:
        yield d


@pytest.fixture
def mock_html_response():
    """Mock a realistic Wikivoyage API HTML response."""
    html_content = """
    <div class="mw-parser-output">
        <p>Welcome to MockCity.</p>
        
        <div class="mw-heading mw-heading2"><h2 id="Get_in">Get in</h2></div>
        <p>Fly into the main airport.</p>
        
        <div class="mw-heading mw-heading2"><h2 id="See">See</h2></div>
        <ul>
            <li>
                <span class="vcard">
                    <span class="fn">Big Temple</span>. 
                    A huge temple. <b>Visit early morning to avoid crowds.</b>
                </span>
            </li>
            <li>
                <span class="vcard">
                    <span class="fn">Standard Museum</span>. 
                    A nice museum.
                </span>
            </li>
        </ul>
        
        <div class="mw-heading mw-heading2"><h2 id="Eat">Eat</h2></div>
        <p>Eat at the local market.</p>
    </div>
    """
    return {
        "parse": {
            "title": "MockCity",
            "text": {"*": html_content}
        }
    }


def test_scrape_city_network(temp_cache_dir, mock_html_response):
    """Test scraping a city when cache is empty (network fetch)."""
    scraper = WikivoyageScraper(cache_dir=temp_cache_dir)
    
    mock_resp = mock.Mock(spec=Response)
    mock_resp.status_code = 200
    mock_resp.json.return_value = mock_html_response

    with mock.patch("tools.wikivoyage_scraper.requests.Session.get", return_value=mock_resp) as mock_get:
        data = scraper.scrape_city("MockCity")
        
        # Verify network was called
        mock_get.assert_called_once()
        
        # Verify parsing
        assert data["city"] == "MockCity"
        assert "see" in data["sections"]
        assert "get_in" in data["sections"]
        assert "eat" in data["sections"]
        
        # Verify crowd avoidance hint (EC-015)
        see_items = data["sections"]["see"]
        assert len(see_items) == 2
        
        temple = next(i for i in see_items if i["name"] == "Big Temple")
        assert temple["crowd_hint"] is True
        
        museum = next(i for i in see_items if i["name"] == "Standard Museum")
        assert museum["crowd_hint"] is False


def test_scrape_city_cache_hit(temp_cache_dir, mock_html_response):
    """Test that a recent cache file avoids the network request."""
    scraper = WikivoyageScraper(cache_dir=temp_cache_dir)
    
    # Pre-populate cache
    cache_file = scraper._cache_path("MockCity")
    cache_data = {"city": "MockCity", "cached": True, "source": "mock", "scraped_at": "now", "sections": {}}
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(cache_data, f)
        
    with mock.patch("tools.wikivoyage_scraper.requests.Session.get") as mock_get:
        data = scraper.scrape_city("MockCity")
        
        # Verify network was NOT called
        mock_get.assert_not_called()
        assert data.get("cached") is True


def test_scrape_city_cache_expiry(temp_cache_dir, mock_html_response):
    """Test that an expired cache file triggers a fresh network request."""
    import time
    import os
    
    # Set cache TTL to 0 hours (always expired)
    scraper = WikivoyageScraper(cache_dir=temp_cache_dir, cache_ttl_hours=0)
    
    # Pre-populate cache
    cache_file = scraper._cache_path("MockCity")
    cache_data = {"city": "MockCity", "cached": True, "scraped_at": "now", "sections": {}}
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(cache_data, f)
        
    # Force the file modification time to be old just in case
    old_time = time.time() - 3600
    os.utime(cache_file, (old_time, old_time))
        
    mock_resp = mock.Mock(spec=Response)
    mock_resp.status_code = 200
    mock_resp.json.return_value = mock_html_response

    with mock.patch("tools.wikivoyage_scraper.requests.Session.get", return_value=mock_resp) as mock_get:
        data = scraper.scrape_city("MockCity")
        
        # Verify network WAS called because cache expired
        mock_get.assert_called_once()
        assert data.get("cached") is None  # New data doesn't have the mocked 'cached' flag
