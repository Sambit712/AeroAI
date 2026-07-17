# Edge Cases & Corner Scenarios
# AI Travel Planner — Multi-Agent System

> Derived from: `Docs/context.md` · `Docs/architecture.md` · `Docs/implementation-plan.md`

---

## Overview

This document catalogues every known edge case, corner scenario, and failure mode across all layers of the AI Travel Planner Multi-Agent System — from raw user input through Wikivoyage scraping, LLM calls, agent logic, orchestration, budget arithmetic, review validation, and final output.

Each entry is structured as:
- **Scenario** — what could go wrong or behave unexpectedly
- **Risk** — impact level (🔴 High / 🟡 Medium / 🟢 Low)
- **Detection** — how to identify it
- **Handling Strategy** — what the system should do
- **Affected Component** — which file / phase is responsible

---

## 1. User Input Edge Cases

### EC-001 — Empty or Blank Request
**Risk:** 🔴 High
**Scenario:** User submits an empty string, whitespace-only input, or single punctuation.
**Detection:** `len(user_request.strip()) == 0` before calling any LLM.
**Handling:** Reject immediately with user-facing error:
> "Please describe your trip — destination, duration, and budget."
**Affected:** `main.py` → `run_pipeline()` (input guard before any LLM call)

---

### EC-002 — No Destination Mentioned
**Risk:** 🔴 High
**Scenario:** User provides duration and budget but no location.
**Example:** `"Plan a 5-day trip. $2,000 budget. Love hiking."`
**Detection:** Orchestrator LLM returns `cities: []` or `destination: ""`.
**Handling:** Raise `ConstraintParseError`:
> "No destination found. Please specify at least one city or country."
**Affected:** `agents/orchestrator.py` → `parse_constraints()`

---

### EC-003 — No Duration Mentioned
**Risk:** 🟡 Medium
**Scenario:** User mentions destination and budget but no trip length.
**Detection:** Orchestrator returns `duration_days: 0` or omits the field.
**Handling:** Default to 7 days. Add Pydantic `@field_validator` on `TravelConstraints` that sets 7 when value is 0 or None. Log: "No duration specified — defaulting to 7 days."
**Affected:** `agents/orchestrator.py`, `core/models.py`

---

### EC-004 — No Budget Mentioned
**Risk:** 🟡 Medium
**Scenario:** User provides destination and duration but no budget figure.
**Detection:** Orchestrator returns `budget_usd: 0` or null.
**Handling:** Default to $5,000. Flag with a visible warning in Rich CLI output.
**Affected:** `agents/orchestrator.py`, `core/models.py`

---

### EC-005 — Non-USD Budget Currency
**Risk:** 🟡 Medium
**Scenario:** Budget expressed in JPY, EUR, GBP, INR, etc.
**Example:** `"Plan a trip to Italy. 2,000 EUR budget."`
**Detection:** LLM detects non-USD symbol in request text.
**Handling:** Orchestrator prompt instructs LLM to convert to USD. Fallback: `tools/currency_converter.py` applies static rate table. Log the conversion applied.
**Affected:** `agents/orchestrator.py`, `tools/currency_converter.py`

---

### EC-006 — Unrealistically Low Budget
**Risk:** 🟡 Medium
**Scenario:** Budget is technically valid but impossibly low for the destination and duration.
**Example:** `"5-day trip to Tokyo. $50 budget."`
**Detection:** Budget Agent sets `budget_status: OVER_BUDGET` even with the cheapest alternatives.
**Handling:** Budget Agent adds a specific warning:
> "A $50 budget is insufficient for a 5-day trip to Tokyo (minimum estimate ~$400). Consider increasing your budget."
Return best-effort plan with `OVER_BUDGET` status.
**Affected:** `agents/budget.py`, `agents/review.py`

---

### EC-007 — Contradictory Preferences
**Risk:** 🟡 Medium
**Scenario:** User's interests and avoidances directly contradict each other.
**Examples:** `"Love crowds and hate crowds"` / `"Love nightlife and hate noise"`
**Detection:** Fuzzy string overlap between `interests` list and `avoidances` list.
**Handling:** Destination Research Agent logs the conflict and defaults to quieter options:
> "Note: conflicting preference detected. Defaulting to quieter recommendations."
**Affected:** `agents/destination_research.py`

---

### EC-008 — Single City Request (No Inter-city Travel)
**Risk:** 🟢 Low
**Scenario:** Only one city is requested — no inter-city travel needed.
**Detection:** `len(constraints.cities) == 1`
**Handling:** Logistics Agent skips `inter_city_transport` section entirely. Budget Agent sets `inter_city_transport_usd: 0`. Daily schedule distributes all days within one city.
**Affected:** `agents/logistics.py`, `agents/budget.py`

---

### EC-009 — Too Many Cities for Duration
**Risk:** 🟡 Medium
**Scenario:** More cities requested than days allow meaningful visits.
**Example:** `"3-day trip to Tokyo, Kyoto, Osaka, Hiroshima, Nara."`
**Detection:** `len(constraints.cities) > constraints.duration_days`
**Handling:** Logistics Agent notes: "5 cities in 3 days is unrealistic. Recommending focus on Tokyo + Kyoto." Review Agent marks `travel_realism: FAIL` unless plan is adjusted.
**Affected:** `agents/logistics.py`, `agents/review.py`

---

### EC-010 — Ambiguous City Name (Multiple Matches)
**Risk:** 🟡 Medium
**Scenario:** City name is ambiguous or shared by multiple locations.
**Examples:** "Nice" (France vs. adjective), "Bath" (UK vs. literal), "Florence" (Italy vs. Alabama)
**Detection:** Wikivoyage search returns disambiguation page or multiple matches.
**Handling:** Scraper uses first result; Orchestrator LLM uses destination context (inferred country) to clarify. Log which interpretation was used.
**Affected:** `tools/wikivoyage_scraper.py` → `scrape_city()`

---

### EC-011 — Non-Existent or Misspelled City
**Risk:** 🟡 Medium
**Scenario:** City is misspelled ("Tokio"), fictional ("Atlantis"), or uses a Unicode variant ("Kyoto" with macrons).
**Detection:** Wikivoyage returns HTTP 404 or empty search results.
**Handling:** Catch `requests.HTTPError`. Fall back to LLM knowledge with logged warning:
> "Wikivoyage data unavailable for 'Tokio'. Using LLM knowledge as fallback."
**Affected:** `tools/wikivoyage_scraper.py`

---

### EC-012 — Non-English Language Input
**Risk:** 🟢 Low
**Scenario:** User submits request in Japanese, French, Hindi, Spanish, etc.
**Detection:** Non-ASCII characters in user request.
**Handling:** `llama-3.3-70b-versatile` handles multilingual input natively. Wikivoyage scraper always fetches English-language pages regardless of input language.
**Affected:** `agents/orchestrator.py`

---

## 2. Wikivoyage Scraper Edge Cases

### EC-013 — City Page Not Found (HTTP 404)
**Risk:** 🔴 High
**Detection:** HTTP 404 or MediaWiki API returns `{ "missing": true }`.
**Handling:**
1. Attempt fuzzy search via `action=search` API endpoint.
2. If still no match: log warning, return empty sections dict.
3. All agents fall back to LLM training knowledge for that city.
**Affected:** `tools/wikivoyage_scraper.py` → `_fetch_html()`

---

### EC-014 — Network Timeout / Connectivity Failure
**Risk:** 🔴 High
**Detection:** `requests.Timeout` or `requests.ConnectionError` raised.
**Handling:**
1. Retry once after 2-second delay.
2. On second failure: return empty sections dict, continue pipeline.
3. Never block the full pipeline on a scraper failure.
**Affected:** `tools/wikivoyage_scraper.py`

---

### EC-015 — Stale or Corrupt Cache File
**Risk:** 🟡 Medium
**Detection:** `json.JSONDecodeError` when reading cache file (partial write, encoding error).
**Handling:** Delete corrupt file. Trigger fresh fetch. Re-cache the result. Log:
> "Cache corrupt for {city}. Re-fetching from Wikivoyage."
**Affected:** `tools/wikivoyage_scraper.py` → `_read_cache()`

---

### EC-016 — Wikivoyage HTML Structure Change
**Risk:** 🟡 Medium
**Scenario:** Wikivoyage updates its HTML template; BeautifulSoup selectors return empty results.
**Detection:** All section dicts are empty after parsing a known city.
**Handling:** Log warning per empty section. Continue with LLM knowledge. Alert maintainer to update CSS selectors.
**Affected:** `tools/wikivoyage_scraper.py` → `_parse_html_sections()`

---

### EC-017 — Wikivoyage Redirect (City Renamed or Merged)
**Risk:** 🟢 Low
**Scenario:** Wikivoyage redirects "Edo" to "Tokyo", "Saigon" to "Ho Chi Minh City".
**Detection:** `requests` follows redirect automatically (default behaviour).
**Handling:** Allow redirects. Store final resolved URL in cache metadata for transparency.
**Affected:** `tools/wikivoyage_scraper.py`

---

### EC-018 — Crowd Hint False Positives
**Risk:** 🟢 Low
**Scenario:** Crowd keyword appears in unrelated context.
**Example:** "The temple was built in the early morning of Japanese civilization."
**Detection:** `_find_crowd_hints()` flags "early morning" incorrectly.
**Handling:** Acceptable false positive. The Destination Research LLM interprets context and discards irrelevant hints. No code fix required.
**Affected:** `tools/wikivoyage_scraper.py` → `_find_crowd_hints()`

---

### EC-019 — Very Large City Page (>1MB HTML)
**Risk:** 🟢 Low
**Scenario:** Major cities (Tokyo, Paris, New York) have massive Wikivoyage articles.
**Detection:** Response size > 500KB.
**Handling:** BeautifulSoup parses the full page. Limit `_extract_listings()` to first 20 items per section to prevent LLM token overflow.
**Affected:** `tools/wikivoyage_scraper.py` → `_parse_html_sections()`

---

### EC-020 — Cache Directory Missing or Non-Writable
**Risk:** 🟡 Medium
**Detection:** `FileNotFoundError` or `PermissionError` on cache write attempt.
**Handling:** Call `os.makedirs(cache_dir, exist_ok=True)` in `__init__`. If still failing: run scraper without caching and log a warning. Never crash on a cache I/O failure.
**Affected:** `tools/wikivoyage_scraper.py` → `__init__`

---

## 3. LLM / API Edge Cases

### EC-021 — Groq API Rate Limit (HTTP 429)
**Risk:** 🔴 High
**Scenario:** Three parallel Groq calls simultaneously hit the rate limit.
**Detection:** `groq.RateLimitError` raised.
**Handling:** `tenacity` retries with exponential backoff: 1s → 2s → 4s (max 3 retries per call). If all retries fail: raise `LLMCallError` identifying the agent name.
**Affected:** `core/llm_clients.py` → `call_groq()` (decorate with `@retry`)

---

### EC-022 — Groq Returns Non-JSON Despite JSON Mode
**Risk:** 🔴 High
**Scenario:** Even with `response_format={"type": "json_object"}`, LLM occasionally returns partial JSON or preamble text.
**Detection:** `json.JSONDecodeError` in `call_groq()`.
**Handling:**
1. Attempt to extract JSON with `re.search(r'\{.*\}', content, re.DOTALL)`.
2. If that fails: retry the same call once with `temperature=0`.
3. If still failing: raise `LLMParseError` with raw response logged.
**Affected:** `core/llm_clients.py` → `call_groq()`

---

### EC-023 — Pydantic Validation Error on Agent Output
**Risk:** 🔴 High
**Scenario:** LLM returns syntactically valid JSON but with wrong field types or missing required fields.
**Detection:** `pydantic.ValidationError` when constructing model from LLM dict.
**Handling:**
1. Log bad JSON + validation error details.
2. Retry with schema-correction prompt: "The previous response had schema errors: {errors}. Fix and retry."
3. If second attempt still fails: raise `AgentOutputError` with field errors.
**Affected:** All agent files; `core/models.py`

---

### EC-024 — Groq Model Unavailable / Deprecated
**Risk:** 🟡 Medium
**Scenario:** Configured model (e.g., `mixtral-8x7b-32768`) is retired by Groq.
**Detection:** `groq.NotFoundError` or `groq.BadRequestError` on model name.
**Handling:** Fall back to `llama-3.3-70b-versatile` for any failing model. Log:
> "Model mixtral-8x7b-32768 unavailable. Falling back to llama-3.3-70b-versatile."
**Affected:** `core/llm_clients.py`, `config.py`

---

### EC-025 — Gemini API Failure (Review Agent Down)
**Risk:** 🟡 Medium
**Detection:** `google.genai.errors.APIError` or quota exceeded.
**Handling:**
1. Retry once after 3 seconds.
2. If still failing: mark review as `APPROVED` with appended warning:
> "Review Agent unavailable — itinerary returned without final validation."
**Affected:** `agents/review.py`, `core/llm_clients.py` → `call_gemini()`

---

### EC-026 — Gemini Returns Non-JSON Text
**Risk:** 🟡 Medium
**Scenario:** Gemini wraps its JSON in markdown code blocks or adds narrative commentary.
**Detection:** `call_gemini()` response not directly parseable as JSON.
**Handling:** `review.py` extracts JSON with regex:
1. First try: `re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)`
2. Fallback: `re.search(r'\{.*\}', text, re.DOTALL)`
**Affected:** `agents/review.py` → `_extract_json_from_text()`

---

### EC-027 — LLM Context Window Overflow
**Risk:** 🟡 Medium
**Scenario:** Combined agent outputs exceed the model's context window during synthesis.
**Detection:** `groq.BadRequestError: context length exceeded`.
**Handling:** Truncate each agent output to top-5 items before synthesis. Switch to `llama-3.3-70b-versatile` (128k context) as synthesizer fallback. Log truncation applied.
**Affected:** `agents/orchestrator.py` → `synthesize_itinerary()`

---

### EC-028 — Missing API Keys at Startup
**Risk:** 🔴 High
**Detection:** `pydantic_settings.ValidationError` on `Settings()` initialization.
**Handling:** Catch and re-raise with a clear human-readable message:
> "Missing required environment variable: GROQ_API_KEY. Please set it in your .env file."
**Affected:** `config.py`

---

## 4. Orchestrator Agent Edge Cases

### EC-029 — Parallel Agent Partial Failure
**Risk:** 🔴 High
**Scenario:** One of Research / Logistics / Budget fails mid-execution while other two succeed.
**Detection:** `asyncio.gather(return_exceptions=True)` returns an exception object for one result.
**Handling:** Check each result type. If an exception: substitute empty-model default for that agent and log:
> "Logistics Agent failed. Proceeding with empty logistics data."
**Affected:** `core/runner.py` → `run_parallel_agents()`

---

### EC-030 — Cannot Parse Constraint LLM Output
**Risk:** 🟡 Medium
**Detection:** `pydantic.ValidationError` after `call_groq()` in `parse_constraints()`.
**Handling:** Retry with explicit schema-correction prompt. If second attempt fails: raise `ConstraintParseError` and terminate pipeline.
**Affected:** `agents/orchestrator.py` → `parse_constraints()`

---

### EC-031 — Infinite Retry Loop Risk
**Risk:** 🟡 Medium
**Scenario:** Review Agent persistently returns `NEEDS_REVISION` (e.g., impossible constraint like $50 Tokyo budget).
**Detection:** Retry counter reaches `MAX_REVIEW_RETRIES`.
**Handling:** Return best-effort itinerary with warning panel after max retries. `MAX_REVIEW_RETRIES` is bounded in `config.py` (default: 2). No infinite loops possible.
**Affected:** `main.py` → `run_pipeline()` retry loop

---

## 5. Agent-Specific Edge Cases

### EC-032 — Interest Has No Matching Attractions (Research Agent)
**Risk:** 🟡 Medium
**Scenario:** User interest (e.g., "surfing") has no relevant Wikivoyage data for chosen city (e.g., Kyoto).
**Handling:** Agent notes in output: "No surfing spots in Kyoto. Nearest alternative: Kamakura coast (~1.5hr from Tokyo)."
**Affected:** `agents/destination_research.py`

---

### EC-033 — All Attractions Are High-Crowd (Research Agent)
**Risk:** 🟡 Medium
**Scenario:** User hates crowds but the destination has no realistically low-crowd options (Kyoto during Golden Week).
**Handling:** Surface best crowd-reduction strategies (earliest opening times, shoulder season). Flag in output.
**Affected:** `agents/destination_research.py`

---

### EC-034 — Wikivoyage Data Is Sparse (Research Agent)
**Risk:** 🟡 Medium
**Detection:** `len(sections["see"]) < 2` after scraping.
**Handling:** LLM supplements with training knowledge. Flag: "Limited Wikivoyage data for {city}. Recommendations supplemented from LLM knowledge."
**Affected:** `agents/destination_research.py`

---

### EC-035 — Duration Too Short for Multi-City (Logistics Agent)
**Risk:** 🟡 Medium
**Scenario:** 1-day trip with two distant cities requested.
**Detection:** `duration_days == 1` and `len(cities) > 1`
**Handling:** Recommend one city; note: "1-day itinerary cannot cover Tokyo + Kyoto (2.5hr travel each way). Focusing on Tokyo."
**Affected:** `agents/logistics.py`

---

### EC-036 — Nights Calculation Does Not Add Up (Logistics Agent)
**Risk:** 🟡 Medium
**Detection:** `sum(acc.nights for acc in logistics.accommodation) != duration_days - 1`
**Handling:** Pydantic `@model_validator` auto-corrects by adding the remainder to the last city.
**Affected:** `core/models.py` → `LogisticsOutput` validator

---

### EC-037 — No Transport Route Between Cities (Logistics Agent)
**Risk:** 🟢 Low
**Scenario:** Cities have no direct train/bus link (island + mainland, etc.).
**Handling:** Logistics Agent includes ferry or domestic flight with accurate cost/duration from Wikivoyage `get_in` data.
**Affected:** `agents/logistics.py`

---

### EC-038 — Accommodation Exceeds Budget Before Activities (Budget Agent)
**Risk:** 🟡 Medium
**Detection:** `accommodation_usd > budget_usd * 0.6` (accommodation >60% of budget).
**Handling:** Budget Agent flags and provides alternatives: "Shinjuku hotel ($280/night x 2) is 93% of $600 budget. Suggest Asakusa guesthouse ($80/night)."
**Affected:** `agents/budget.py`

---

### EC-039 — Float Precision Error in Budget Total (Budget Agent)
**Risk:** 🟢 Low
**Detection:** `abs(total - sum_of_categories) > 0.01`
**Handling:** Recompute `total_estimated_usd` by summing all categories server-side; override LLM value. Use `round(..., 2)`.
**Affected:** `agents/budget.py`

---

### EC-040 — Buffer Pushes Total Over Budget (Budget Agent)
**Risk:** 🟡 Medium
**Detection:** `total_with_buffer > budget_usd` but `total_without_buffer <= budget_usd`.
**Handling:** Reduce buffer to whatever fits within budget; never omit entirely. Warn: "Buffer reduced to $50 (from standard $200) to stay within budget."
**Affected:** `agents/budget.py`

---

### EC-041 — Currency Conversion Rate Unavailable (Budget Agent)
**Risk:** 🟢 Low
**Detection:** FX API timeout or non-200 response in `currency_converter.py`.
**Handling:** Fall back to static rate table (EUR: 1.08, JPY: 0.0067, GBP: 1.27). Log source of rate used.
**Affected:** `tools/currency_converter.py`

---

### EC-042 — Review Passes All Checks but Plan Is Logically Flawed (Review Agent)
**Risk:** 🟡 Medium
**Scenario:** All 6 boolean checks pass but itinerary has impossible time constraints.
**Mitigation:** `travel_realism` check in prompt explicitly asks about travel-time feasibility. Grounding in Wikivoyage data reduces hallucination.
**Affected:** `core/prompts/review.txt`

---

### EC-043 — Contradictory Revision Notes Across Retries (Review Agent)
**Risk:** 🟡 Medium
**Scenario:** Retry 1 says "add more food options." After update, Retry 2 says "too many food options, remove some."
**Handling:** After `MAX_REVIEW_RETRIES`, stop and return last generated plan. Log both revision sets for debugging.
**Affected:** `main.py` → retry loop

---

### EC-044 — APPROVED With Non-Empty revisions_required (Review Agent)
**Risk:** 🟢 Low
**Detection:** `validation_status == "APPROVED"` and `len(revisions_required) > 0`.
**Handling:** Treat as APPROVED. Display revisions as "Optional Improvements" in Rich CLI output.
**Affected:** `agents/review.py`

---

### EC-045 — All 6 Review Checks Return FAIL (Review Agent)
**Risk:** 🟡 Medium
**Scenario:** Catastrophic synthesis failure — itinerary fails every criterion.
**Detection:** All values in `review.checks` are "FAIL".
**Handling:** Trigger full re-synthesis from scratch (not just a patch). Log as `CRITICAL_SYNTHESIS_FAILURE`.
**Affected:** `main.py`, `agents/orchestrator.py`

---

## 6. Pipeline & System-Level Edge Cases

### EC-046 — Asyncio Event Loop Already Running (Jupyter / IPython)
**Risk:** 🟡 Medium
**Detection:** `RuntimeError: This event loop is already running.`
**Handling:** Detect with `asyncio.get_event_loop().is_running()`. Use `nest_asyncio.apply()` patch or `loop.run_until_complete()` as fallback.
**Affected:** `main.py` → `run_pipeline()`, `core/runner.py`

---

### EC-047 — Empty itinerary_text After Synthesis
**Risk:** 🔴 High
**Detection:** `itinerary.itinerary_text.strip() == ""`
**Handling:** Retry synthesis once. If still empty: construct minimal itinerary directly from `logistics.daily_schedule` as a fallback. Log as `SYNTHESIS_EMPTY_OUTPUT`.
**Affected:** `agents/orchestrator.py` → `synthesize_itinerary()`

---

### EC-048 — Race Condition on Cache (Concurrent Requests)
**Risk:** 🟢 Low
**Scenario:** Two pipeline instances simultaneously fetch and write the same city cache file.
**Handling:** Write to a temp file first, then use `os.replace()` for an atomic rename (atomic on both Windows and Linux).
**Affected:** `tools/wikivoyage_scraper.py` → `_write_cache()`

---

### EC-049 — Disk Full — Cache Write Fails
**Risk:** 🟢 Low
**Detection:** `OSError: [Errno 28] No space left on device`
**Handling:** Catch `OSError` on cache write. Log warning; continue without caching. Never crash the pipeline on a non-critical cache failure.
**Affected:** `tools/wikivoyage_scraper.py` → `_write_cache()`

---

### EC-050 — System Prompt File Missing
**Risk:** 🔴 High
**Detection:** `FileNotFoundError` when `open(f"core/prompts/{name}.txt")` is called.
**Handling:** Catch error. Fall back to inline default prompt string baked into the agent code. Log:
> "Prompt file missing for {agent}. Using inline fallback. Please restore core/prompts/{name}.txt."
**Affected:** All agent files → `load_prompt()`

---

## 7. Data Integrity Edge Cases

### EC-051 — LLM Hallucinated Place Names
**Risk:** 🟡 Medium
**Scenario:** LLM recommends a non-existent restaurant, temple, or neighborhood.
**Detection:** Cannot be detected automatically without a ground-truth lookup.
**Mitigation:** Research Agent is grounded in Wikivoyage scraped data. Prompt explicitly states: "Only recommend places mentioned in the provided Wikivoyage data."
**Affected:** `core/prompts/destination_research.txt`

---

### EC-052 — Outdated Budget Estimates
**Risk:** 🟡 Medium
**Scenario:** Wikivoyage budget data is 2-3 years old; actual prices have changed.
**Detection:** Cannot be detected automatically.
**Mitigation:** Budget Agent appends disclaimer: "Prices are estimates based on available data. Verify current rates before booking." Cache TTL of 24h ensures scraped data is recent.
**Affected:** `agents/budget.py`, `core/prompts/budget.txt`

---

### EC-053 — Budget Discrepancy Between Budget Agent and Review Agent
**Risk:** 🟡 Medium
**Scenario:** Gemini's Review Agent independently recalculates budget from itinerary text and gets a different total than Groq's Budget Agent computed.
**Detection:** `review.checks.budget == "FAIL"` but `budget.budget_status == "WITHIN_BUDGET"`.
**Handling:** Review Agent's verdict is authoritative. If conflict: re-synthesize with unified budget data explicitly included in the synthesis prompt.
**Affected:** `agents/review.py`, `core/prompts/review.txt`

---

## 8. Edge Case Summary Table

| ID     | Category        | Description                                        | Risk    | Phase  |
|--------|-----------------|----------------------------------------------------|---------|--------|
| EC-001 | User Input      | Empty / blank request                              | 🔴 High | 5      |
| EC-002 | User Input      | No destination mentioned                           | 🔴 High | 4      |
| EC-003 | User Input      | No duration mentioned                              | 🟡 Med  | 4      |
| EC-004 | User Input      | No budget mentioned                                | 🟡 Med  | 4      |
| EC-005 | User Input      | Non-USD currency                                   | 🟡 Med  | 4      |
| EC-006 | User Input      | Unrealistically low budget                         | 🟡 Med  | 4      |
| EC-007 | User Input      | Contradictory interests vs. avoidances             | 🟡 Med  | 4      |
| EC-008 | User Input      | Single city only                                   | 🟢 Low  | 4      |
| EC-009 | User Input      | Too many cities for duration                       | 🟡 Med  | 4      |
| EC-010 | User Input      | Ambiguous city name                                | 🟡 Med  | 2      |
| EC-011 | User Input      | Misspelled / non-existent city                     | 🟡 Med  | 2      |
| EC-012 | User Input      | Non-English language input                         | 🟢 Low  | 4      |
| EC-013 | Scraper         | City page not found (404)                          | 🔴 High | 2      |
| EC-014 | Scraper         | Network timeout / connectivity failure             | 🔴 High | 2      |
| EC-015 | Scraper         | Stale / corrupt cache file                         | 🟡 Med  | 2      |
| EC-016 | Scraper         | Wikivoyage HTML structure change                   | 🟡 Med  | 2      |
| EC-017 | Scraper         | Wikivoyage redirect (city renamed)                 | 🟢 Low  | 2      |
| EC-018 | Scraper         | Crowd hint false positives                         | 🟢 Low  | 2      |
| EC-019 | Scraper         | Very large city page (>1MB)                        | 🟢 Low  | 2      |
| EC-020 | Scraper         | Cache directory missing / non-writable             | 🟡 Med  | 2      |
| EC-021 | LLM/API         | Groq rate limit (429)                              | 🔴 High | 3      |
| EC-022 | LLM/API         | Groq returns non-JSON despite JSON mode            | 🔴 High | 3      |
| EC-023 | LLM/API         | Pydantic validation error on agent output          | 🔴 High | 3/4    |
| EC-024 | LLM/API         | Groq model unavailable / deprecated               | 🟡 Med  | 3      |
| EC-025 | LLM/API         | Gemini API failure                                 | 🟡 Med  | 4      |
| EC-026 | LLM/API         | Gemini returns non-JSON text                       | 🟡 Med  | 4      |
| EC-027 | LLM/API         | LLM context window overflow                        | 🟡 Med  | 4      |
| EC-028 | LLM/API         | Missing API keys at startup                        | 🔴 High | 1      |
| EC-029 | Orchestrator    | Parallel agent partial failure                     | 🔴 High | 3      |
| EC-030 | Orchestrator    | Cannot parse constraint LLM output                | 🟡 Med  | 4      |
| EC-031 | Orchestrator    | Infinite retry loop risk                           | 🟡 Med  | 5      |
| EC-032 | Research Agent  | Interest has no matching attractions               | 🟡 Med  | 4      |
| EC-033 | Research Agent  | All attractions are high-crowd                     | 🟡 Med  | 4      |
| EC-034 | Research Agent  | Wikivoyage data is sparse                          | 🟡 Med  | 4      |
| EC-035 | Logistics Agent | Duration too short for multi-city plan             | 🟡 Med  | 4      |
| EC-036 | Logistics Agent | Nights calculation does not add up                 | 🟡 Med  | 3      |
| EC-037 | Logistics Agent | No transport route between cities                  | 🟢 Low  | 4      |
| EC-038 | Logistics Agent | Accommodation exceeds budget before activities     | 🟡 Med  | 4      |
| EC-039 | Budget Agent    | Float precision error in total calculation         | 🟢 Low  | 4      |
| EC-040 | Budget Agent    | Buffer pushes total over budget                    | 🟡 Med  | 4      |
| EC-041 | Budget Agent    | Currency conversion rate unavailable               | 🟢 Low  | 2/4    |
| EC-042 | Review Agent    | Passes checks but plan is logically flawed         | 🟡 Med  | 4      |
| EC-043 | Review Agent    | Contradictory revision notes across retries        | 🟡 Med  | 5      |
| EC-044 | Review Agent    | APPROVED with non-empty revisions_required         | 🟢 Low  | 4      |
| EC-045 | Review Agent    | All 6 checks FAIL                                  | 🟡 Med  | 4/5    |
| EC-046 | Pipeline        | Asyncio loop already running (Jupyter)             | 🟡 Med  | 5      |
| EC-047 | Pipeline        | Empty itinerary_text after synthesis               | 🔴 High | 4      |
| EC-048 | Pipeline        | Race condition on cache (concurrent requests)      | 🟢 Low  | 2      |
| EC-049 | Pipeline        | Disk full — cache write fails                      | 🟢 Low  | 2      |
| EC-050 | Pipeline        | System prompt file missing                         | 🔴 High | 4      |
| EC-051 | Data Integrity  | LLM hallucinated place names                       | 🟡 Med  | 4      |
| EC-052 | Data Integrity  | Outdated budget estimates                          | 🟡 Med  | 4      |
| EC-053 | Data Integrity  | Budget discrepancy between agents                  | 🟡 Med  | 4      |

---

## 9. Risk Severity Reference

| Severity      | Definition                                           | System Behaviour          |
|---------------|------------------------------------------------------|---------------------------|
| 🔴 CRITICAL   | Pipeline cannot proceed; user sees an error message  | Fail fast with clear msg  |
| 🟡 DEGRADED   | Pipeline continues with reduced output quality       | Log warning + use fallback|
| 🟢 INFO       | Minor quality impact; user may not notice            | Log only; no user impact  |

---

*Edge Cases & Corner Scenarios — AI Travel Planner Multi-Agent System*
*Primary LLM: Groq | Review LLM: Google Gemini | Data: Wikivoyage (en.wikivoyage.org)*
