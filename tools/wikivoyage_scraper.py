"""
wikivoyage_scraper.py — Wikivoyage data scraper (Phase 2 implementation).

Fetches structured travel data for a given city from en.wikivoyage.org using
the MediaWiki API to get parsed HTML, then extracts sections with BeautifulSoup.
Results are cached locally as JSON files to avoid redundant network calls.

Sections extracted per city:
    districts   — Neighborhoods and areas to explore
    see         — Attractions, temples, landmarks
    eat         — Restaurants, food markets, food streets
    drink       — Bars, cafes, nightlife
    sleep       — Hotel areas and accommodation types
    get_around  — Local transport (subway, bus, IC card)
    get_in      — Inter-city transport (Shinkansen, airports)
    budget      — Estimated costs per category

Edge cases handled:
  EC-013 — City page not found (404): fuzzy search fallback, then empty dict.
  EC-014 — Network timeout: single retry after 2s, then empty dict fallback.
  EC-015 — Corrupt cache: delete + re-fetch on JSONDecodeError.
  EC-016 — HTML structure change: empty sections logged, pipeline continues.
  EC-017 — Wikivoyage redirect: requests follows redirects by default.
  EC-018 — Crowd hint false positives: acceptable; LLM filters in context.
  EC-019 — Very large pages: listings capped at 20 items per section.
  EC-020 — Cache dir missing/non-writable: os.makedirs(exist_ok=True) + graceful skip.
  EC-048 — Race condition on cache write: atomic rename via os.replace().
  EC-049 — Disk full on cache write: caught OSError, pipeline continues uncached.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
import tempfile
from datetime import datetime, timezone
from typing import Any

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────────────────────

WIKIVOYAGE_API = "https://en.wikivoyage.org/w/api.php"
WIKIVOYAGE_BASE = "https://en.wikivoyage.org/wiki"

USER_AGENT = (
    "AITravelPlannerBot/1.0 "
    "(https://github.com/yourproject/ai-travel-planner; educational use)"
)

# Maps canonical section keys → Wikivoyage heading keywords (case-insensitive).
SECTION_KEYWORDS: dict[str, list[str]] = {
    "districts":  ["districts", "neighborhoods", "areas", "quarters"],
    "see":        ["see", "sights", "attractions", "do", "activities"],
    "eat":        ["eat", "food", "restaurants", "dining", "cuisine"],
    "drink":      ["drink", "bars", "nightlife", "pubs", "cafes"],
    "sleep":      ["sleep", "stay", "accommodation", "hotels", "lodging"],
    "get_around": ["get around", "by train", "by subway", "by bus", "transport",
                   "getting around", "local transport"],
    "get_in":     ["get in", "by plane", "arriving", "arrival", "by shinkansen",
                   "by air", "by rail"],
    "budget":     ["budget", "money", "costs", "prices", "finance"],
}

# Keywords that flag a listing as having a crowd-avoidance tip (EC-018).
CROWD_KEYWORDS: list[str] = [
    "early morning", "before crowds", "before 7am", "before 8am",
    "weekday", "less crowded", "avoid weekends", "off-peak",
    "quieter", "dawn", "sunrise", "fewer tourists", "before 9am",
    "before opening", "shoulder season", "avoid peak",
]

# Maximum listings returned per section (EC-019: cap to avoid token overflow).
MAX_LISTINGS_PER_SECTION = 20

# Request settings
REQUEST_TIMEOUT = 15        # seconds per HTTP call
RETRY_DELAY_SECS = 2        # wait before single retry (EC-014)


# ── WikivoyageScraper ──────────────────────────────────────────────────────────

class WikivoyageScraper:
    """
    Fetches and parses city travel data from en.wikivoyage.org.

    Usage:
        scraper = WikivoyageScraper()
        data = scraper.scrape_city("Tokyo")
        all_data = scraper.scrape_cities(["Tokyo", "Kyoto"])
    """

    def __init__(
        self,
        cache_dir: str = "./data/cache",
        cache_ttl_hours: int = 24,
    ) -> None:
        self.cache_dir = cache_dir
        self.cache_ttl_secs = cache_ttl_hours * 3600
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT})

        # EC-020: ensure cache directory exists; never crash on creation failure.
        try:
            os.makedirs(self.cache_dir, exist_ok=True)
        except OSError as exc:
            logger.warning(
                "EC-020: Cannot create cache directory '%s': %s. "
                "Scraper will run without caching.",
                self.cache_dir, exc,
            )
            self.cache_dir = None  # type: ignore[assignment]

    # ── Public API ─────────────────────────────────────────────────────────────

    def scrape_city(self, city: str) -> dict[str, Any]:
        """
        Main entry point. Returns a structured dict for one city.

        Returns a dict with keys:
            city, source, scraped_at, sections (dict of lists)

        On any unrecoverable failure returns an empty-sections dict so the
        pipeline can continue with LLM knowledge (EC-013, EC-014).
        """
        city = city.strip()
        cache_path = self._cache_path(city) if self.cache_dir else None

        # --- Cache hit ---
        if cache_path and self._is_cache_valid(cache_path):
            cached = self._read_cache(cache_path)
            if cached is not None:
                logger.info("Cache HIT for '%s' (%s)", city, cache_path)
                return cached
            # EC-015: corrupt cache handled inside _read_cache; falls through to fetch.

        # --- Fetch from Wikivoyage ---
        logger.info("Cache MISS for '%s'. Fetching from Wikivoyage...", city)
        html, resolved_url = self._fetch_html(city)

        if html is None:
            # EC-013/EC-014: network or 404 failure — return empty result.
            logger.warning(
                "EC-013/014: No HTML retrieved for '%s'. "
                "Returning empty sections. Agents will use LLM knowledge.",
                city,
            )
            return self._empty_result(city)

        sections = self._parse_html_sections(html)

        result = {
            "city": city,
            "source": resolved_url or f"{WIKIVOYAGE_BASE}/{city.replace(' ', '_')}",
            "scraped_at": datetime.now(timezone.utc).isoformat(),
            "sections": sections,
        }

        # --- Write cache ---
        if cache_path:
            self._write_cache(cache_path, result)

        return result

    def scrape_cities(self, cities: list[str]) -> dict[str, dict[str, Any]]:
        """
        Scrapes multiple cities sequentially.
        Returns a dict keyed by city name.
        """
        results: dict[str, dict[str, Any]] = {}
        for city in cities:
            results[city] = self.scrape_city(city)
        return results

    # ── Fetching ────────────────────────────────────────────────────────────────

    def _fetch_html(self, city: str) -> tuple[str | None, str | None]:
        """
        Fetches parsed HTML from Wikivoyage via the MediaWiki parse API.

        Returns (html_string, resolved_url) or (None, None) on failure.

        EC-013: If page missing, tries a fuzzy search fallback.
        EC-014: Single retry after RETRY_DELAY_SECS on network failure.
        EC-017: requests follows redirects automatically.
        """
        params = {
            "action": "parse",
            "page": city,
            "prop": "text|sections",
            "format": "json",
            "redirects": "1",
        }
        url = f"{WIKIVOYAGE_BASE}/{city.replace(' ', '_')}"

        for attempt in range(2):  # attempt 0 = first try, attempt 1 = retry
            try:
                response = self.session.get(
                    WIKIVOYAGE_API,
                    params=params,
                    timeout=REQUEST_TIMEOUT,
                    allow_redirects=True,
                )
                response.raise_for_status()
                data = response.json()

                # EC-013: page missing
                if "error" in data:
                    err_code = data["error"].get("code", "")
                    if err_code == "missingtitle":
                        logger.warning(
                            "EC-013: Wikivoyage page missing for '%s'. "
                            "Attempting fuzzy search...",
                            city,
                        )
                        return self._fuzzy_search_fetch(city)
                    logger.error(
                        "EC-013: Wikivoyage API error for '%s': %s",
                        city, data["error"],
                    )
                    return None, None

                html = data.get("parse", {}).get("text", {}).get("*", "")
                if not html:
                    logger.warning("EC-016: Empty HTML body returned for '%s'.", city)
                    return None, None

                return html, url

            except requests.Timeout:
                if attempt == 0:
                    logger.warning(
                        "EC-014: Timeout fetching '%s'. Retrying in %ss...",
                        city, RETRY_DELAY_SECS,
                    )
                    time.sleep(RETRY_DELAY_SECS)
                else:
                    logger.error("EC-014: Timeout on retry for '%s'. Giving up.", city)
                    return None, None

            except requests.ConnectionError as exc:
                if attempt == 0:
                    logger.warning(
                        "EC-014: Connection error for '%s': %s. Retrying...", city, exc,
                    )
                    time.sleep(RETRY_DELAY_SECS)
                else:
                    logger.error(
                        "EC-014: Connection failed on retry for '%s'. Giving up.", city,
                    )
                    return None, None

            except requests.HTTPError as exc:
                logger.error("EC-013: HTTP error for '%s': %s.", city, exc)
                return None, None

            except (KeyError, ValueError) as exc:
                logger.error(
                    "EC-016: Unexpected API response structure for '%s': %s.", city, exc,
                )
                return None, None

        return None, None

    def _fuzzy_search_fetch(self, city: str) -> tuple[str | None, str | None]:
        """
        EC-013 fallback: search Wikivoyage for the best matching city page,
        then fetch that page's HTML.
        """
        try:
            resp = self.session.get(
                WIKIVOYAGE_API,
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": city,
                    "format": "json",
                    "srlimit": 1,
                },
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            results = resp.json().get("query", {}).get("search", [])
            if not results:
                logger.warning(
                    "EC-013: Fuzzy search found no results for '%s'.", city,
                )
                return None, None

            best_match = results[0]["title"]
            logger.info(
                "EC-013: Fuzzy search matched '%s' → '%s'.", city, best_match,
            )
            # Recurse with the resolved title (avoid infinite loops via direct API call)
            params = {
                "action": "parse",
                "page": best_match,
                "prop": "text|sections",
                "format": "json",
                "redirects": "1",
            }
            r2 = self.session.get(WIKIVOYAGE_API, params=params, timeout=REQUEST_TIMEOUT)
            r2.raise_for_status()
            data2 = r2.json()
            html = data2.get("parse", {}).get("text", {}).get("*", "")
            url = f"{WIKIVOYAGE_BASE}/{best_match.replace(' ', '_')}"
            return (html, url) if html else (None, None)

        except (requests.RequestException, KeyError, ValueError) as exc:
            logger.error("EC-013: Fuzzy search request failed for '%s': %s.", city, exc)
            return None, None

    # ── Parsing ─────────────────────────────────────────────────────────────────

    def _parse_html_sections(self, html: str) -> dict[str, list[dict]]:
        """
        Parses full Wikivoyage article HTML with BeautifulSoup.

        Identifies Wikivoyage sections by their h2/h3 heading text, maps them to
        canonical section keys via SECTION_KEYWORDS, and extracts listings.

        Returns a dict: { section_key: [listing_dict, ...] }

        EC-016: If selectors find nothing, each section returns [] and a warning is logged.
        EC-019: Each section capped at MAX_LISTINGS_PER_SECTION items.
        """
        soup = BeautifulSoup(html, "html.parser")
        sections: dict[str, list[dict]] = {key: [] for key in SECTION_KEYWORDS}

        # Find all section headings and their sibling content blocks.
        # Wikivoyage uses h2 for top-level sections, h3 for sub-sections.
        headings = soup.find_all(["h2", "h3"])

        for heading in headings:
            heading_text = heading.get_text(strip=True).lower()
            # Remove edit-section spans from heading text
            heading_text = heading_text.replace("[edit]", "").strip()

            section_key = self._match_section_key(heading_text)
            if section_key is None:
                continue
            
            # MediaWiki now wraps <h2/h3> in <div class="mw-heading">
            # We must iterate over the wrapper's siblings if it exists.
            target = heading
            if heading.parent and heading.parent.name == "div" and "mw-heading" in heading.parent.get("class", []):
                target = heading.parent

            # Collect all sibling tags until the next same-level or higher heading
            tag_level = int(heading.name[1])  # 2 or 3
            siblings: list[Any] = []
            
            for sibling in target.find_next_siblings():
                # Check if sibling is a heading wrapper or a heading itself
                sib_heading = None
                if sibling.name in ["h2", "h3"]:
                    sib_heading = sibling
                elif sibling.name == "div" and "mw-heading" in sibling.get("class", []):
                    sib_heading = sibling.find(["h2", "h3"])
                    
                if sib_heading:
                    sib_level = int(sib_heading.name[1])
                    if sib_level <= tag_level:
                        break
                siblings.append(sibling)

            # Build a mini-soup from the collected siblings
            sibling_html = "".join(str(s) for s in siblings)
            sibling_soup = BeautifulSoup(sibling_html, "html.parser")

            listings = self._extract_listings(sibling_soup, section_key)

            # EC-019: cap to MAX_LISTINGS_PER_SECTION
            existing = sections[section_key]
            remaining_slots = MAX_LISTINGS_PER_SECTION - len(existing)
            if remaining_slots > 0:
                sections[section_key].extend(listings[:remaining_slots])

        # Log empty sections (EC-016)
        empty = [k for k, v in sections.items() if not v]
        if empty:
            logger.debug(
                "EC-016: Empty sections for this page: %s. "
                "May indicate HTML structure change or sparse article.",
                empty,
            )

        return sections

    def _match_section_key(self, heading_text: str) -> str | None:
        """
        Maps a heading string to a canonical SECTION_KEYWORDS key.
        Returns None if no match found.
        """
        for key, keywords in SECTION_KEYWORDS.items():
            for kw in keywords:
                if kw in heading_text:
                    return key
        return None

    def _extract_listings(
        self, soup: BeautifulSoup, section_key: str
    ) -> list[dict]:
        """
        Extracts individual place listings from a section's HTML content.

        Wikivoyage uses several markup patterns:
          1. <div class="listing"> or <div class="vcard"> — structured entries
          2. <li> items — unstructured list items
          3. <p> paragraphs — free-form text (used as fallback for budget/districts)

        Returns a list of dicts with keys: name, description, crowd_hint.
        """
        listings: list[dict] = []

        # Pattern 1: structured .listing / .vcard elements
        for el in soup.select(".listing, .vcard"):
            name_tag = el.select_one(".listing-name, .fn, bdi")
            desc_tag = el.select_one(".listing-content, .note, p")

            name = name_tag.get_text(strip=True) if name_tag else ""
            desc = desc_tag.get_text(strip=True) if desc_tag else el.get_text(strip=True)

            if not name:
                # Fall back to bold text inside the listing
                bold = el.find("b")
                name = bold.get_text(strip=True) if bold else ""

            if name:
                listings.append(self._make_listing(name, desc))

        # Pattern 2: <li> items (common in districts / budget sections)
        if not listings:
            for li in soup.find_all("li"):
                text = li.get_text(strip=True)
                if not text or len(text) < 5:
                    continue
                # Try to split "Name — description" or "Name: description"
                name, desc = self._split_name_desc(text)
                if name:
                    listings.append(self._make_listing(name, desc))

        # Pattern 3: paragraphs (final fallback, mainly for budget section and huge cities)
        if not listings and section_key in ("budget", "districts", "eat", "drink", "sleep", "see", "get_in", "get_around"):
            for p in soup.find_all("p"):
                text = p.get_text(strip=True)
                if len(text) < 10:
                    continue
                # Use first sentence as name, rest as description
                sentences = text.split(".")
                name = sentences[0].strip()[:80]
                desc = ".".join(sentences[1:]).strip()
                if name:
                    listings.append(self._make_listing(name, desc))

        return listings

    def _make_listing(self, name: str, description: str) -> dict:
        """Build a single listing dict, including crowd_hint flag."""
        return {
            "name": name.strip(),
            "description": description.strip(),
            "crowd_hint": self._find_crowd_hints(description),
        }

    def _split_name_desc(self, text: str) -> tuple[str, str]:
        """
        Splits a raw list-item string into (name, description).
        Handles formats: "Name — desc", "Name: desc", "Name - desc".
        Returns ("", "") if unparseable.
        """
        for sep in (" — ", " – ", " - ", ": "):
            if sep in text:
                parts = text.split(sep, 1)
                return parts[0].strip(), parts[1].strip()
        # No separator: treat whole text as name, no description
        words = text.split()
        if 1 <= len(words) <= 8:
            return text, ""
        return text[:60], text[60:].strip()

    # ── Crowd Hints ─────────────────────────────────────────────────────────────

    def _find_crowd_hints(self, text: str) -> bool:
        """
        EC-018: Returns True if `text` contains any crowd-avoidance keyword.
        False positives are acceptable — the LLM Research Agent will filter in context.
        """
        lower = text.lower()
        return any(kw in lower for kw in CROWD_KEYWORDS)

    # ── Cache ────────────────────────────────────────────────────────────────────

    def _cache_path(self, city: str) -> str:
        """
        Returns the cache file path for a city.
        Uses MD5 hash of the lowercased city name as the filename.
        """
        city_hash = hashlib.md5(city.lower().encode()).hexdigest()
        return os.path.join(self.cache_dir, f"{city_hash}.json")

    def _is_cache_valid(self, path: str) -> bool:
        """
        Returns True if the cache file exists and is younger than cache_ttl_secs.
        EC-015: Does NOT validate JSON here — that is done in _read_cache.
        """
        if not os.path.isfile(path):
            return False
        age = time.time() - os.path.getmtime(path)
        return age < self.cache_ttl_secs

    def _read_cache(self, path: str) -> dict | None:
        """
        Loads and returns cached JSON.
        EC-015: On JSONDecodeError, deletes the corrupt file and returns None
                so _fetch_html is called on the next pass.
        """
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            logger.warning(
                "EC-015: Corrupt cache file '%s'. Deleting and re-fetching.", path,
            )
            try:
                os.remove(path)
            except OSError:
                pass
            return None
        except OSError as exc:
            logger.warning("EC-020: Cannot read cache file '%s': %s.", path, exc)
            return None

    def _write_cache(self, path: str, data: dict) -> None:
        """
        Writes `data` to the cache file.

        EC-048: Uses a temp file + os.replace() for an atomic write,
                preventing partial-write corruption if two processes run concurrently.
        EC-049: Catches OSError (disk full, permissions) and logs a warning;
                the pipeline continues without caching.
        """
        try:
            # Write to a temp file in the same directory, then atomically rename.
            dir_name = os.path.dirname(path)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=dir_name,
                delete=False,
                suffix=".tmp",
            ) as tmp:
                json.dump(data, tmp, ensure_ascii=False, indent=2)
                tmp_path = tmp.name

            os.replace(tmp_path, path)  # atomic on POSIX; near-atomic on Windows
            logger.debug("Cache written for '%s' → %s", data.get("city"), path)

        except OSError as exc:
            logger.warning(
                "EC-049/020: Cache write failed for '%s': %s. "
                "Continuing without caching.",
                path, exc,
            )
            # Clean up temp file if it was created
            try:
                if "tmp_path" in dir() and os.path.exists(tmp_path):  # type: ignore
                    os.remove(tmp_path)  # type: ignore
            except OSError:
                pass

    # ── Helpers ──────────────────────────────────────────────────────────────────

    def _empty_result(self, city: str) -> dict[str, Any]:
        """Returns a valid but empty result dict for a city when scraping fails."""
        return {
            "city": city,
            "source": f"{WIKIVOYAGE_BASE}/{city.replace(' ', '_')}",
            "scraped_at": datetime.now(timezone.utc).isoformat(),
            "sections": {key: [] for key in SECTION_KEYWORDS},
        }
