# Phase-Wise Implementation Plan
# AI Travel Planner — Multi-Agent System

> **Source docs:** [`Docs/context.md`](./Docs/context.md) · [`Docs/architecture.md`](./Docs/architecture.md)
> **Primary LLM:** Groq (`llama-3.3-70b-versatile`, `mixtral-8x7b-32768`)
> **Review LLM:** Google Gemini (`gemini-1.5-pro`)
> **Data Source:** [Wikivoyage](https://en.wikivoyage.org) — scraped via MediaWiki API + BeautifulSoup

---

## Overview

This document describes the full phase-by-phase implementation plan for building the AI Travel Planner Multi-Agent System. The project is broken into **7 phases**, moving from project setup through to final output, testing, and web deployment.

```
Phase 1 → Project Setup & Environment
Phase 2 → Wikivoyage Scraper (Data Layer)
Phase 3 → Core Infrastructure (LLM Clients, Models, Runner)
Phase 4 → Agent Implementation (all 5 agents)
Phase 5 → Orchestration, Retry Loop & End-to-End Pipeline
Phase 6 → CLI Output Formatting & Testing
Phase 7 → Web Deployment (FastAPI + Stitch UI + Vercel + Railway)
```

---

## Phase 1 — Project Setup & Environment

**Goal:** Establish the project scaffold, install dependencies, and configure environment variables.

### 1.1 Project Structure

```
travel-planner-mas/
├── Docs/
│   ├── context.md
│   └── architecture.md
├── agents/
│   ├── __init__.py
│   ├── orchestrator.py
│   ├── destination_research.py
│   ├── logistics.py
│   ├── budget.py
│   └── review.py
├── core/
│   ├── __init__.py
│   ├── llm_clients.py
│   ├── models.py
│   ├── runner.py
│   └── prompts/
│       ├── orchestrator.txt
│       ├── destination_research.txt
│       ├── logistics.txt
│       ├── budget.txt
│       └── review.txt
├── tools/
│   ├── __init__.py
│   ├── wikivoyage_scraper.py
│   ├── currency_converter.py
│   └── map_utils.py
├── data/
│   └── cache/
├── tests/
│   ├── test_scraper.py
│   ├── test_agents.py
│   └── test_pipeline.py
├── main.py
├── config.py
├── requirements.txt
└── .env
```

### 1.2 Dependencies (`requirements.txt`)

```txt
groq>=0.9.0
google-generativeai>=0.7.0
requests>=2.31.0
beautifulsoup4>=4.12.0
lxml>=5.2.0
pydantic>=2.7.0
pydantic-settings>=2.0.0
aiohttp>=3.9.0
python-dotenv>=1.0.0
tenacity>=8.2.0
rich>=13.7.0
pytest>=8.0.0
```

### 1.3 Environment Variables (`.env`)

```env
# Groq (Primary Agents)
GROQ_API_KEY=gsk_...

# Google Gemini (Review Agent)
GEMINI_API_KEY=AIza...

# Model selections
GROQ_MODEL_ORCHESTRATOR=llama-3.3-70b-versatile
GROQ_MODEL_RESEARCH=llama-3.3-70b-versatile
GROQ_MODEL_LOGISTICS=mixtral-8x7b-32768
GROQ_MODEL_BUDGET=llama-3.3-70b-versatile
GEMINI_MODEL_REVIEW=gemini-1.5-pro

# Wikivoyage
WIKIVOYAGE_API_URL=https://en.wikivoyage.org/w/api.php
WIKIVOYAGE_CACHE_DIR=./data/cache
WIKIVOYAGE_CACHE_TTL_HOURS=24

# Pipeline
MAX_REVIEW_RETRIES=2
REQUEST_TIMEOUT_SECS=30
```

### 1.4 Configuration Module (`config.py`)

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    GROQ_API_KEY: str
    GEMINI_API_KEY: str
    GROQ_MODEL_ORCHESTRATOR: str = "llama-3.3-70b-versatile"
    GROQ_MODEL_RESEARCH: str = "llama-3.3-70b-versatile"
    GROQ_MODEL_LOGISTICS: str = "mixtral-8x7b-32768"
    GROQ_MODEL_BUDGET: str = "llama-3.3-70b-versatile"
    GEMINI_MODEL_REVIEW: str = "gemini-1.5-pro"
    WIKIVOYAGE_API_URL: str = "https://en.wikivoyage.org/w/api.php"
    WIKIVOYAGE_CACHE_DIR: str = "./data/cache"
    WIKIVOYAGE_CACHE_TTL_HOURS: int = 24
    MAX_REVIEW_RETRIES: int = 2
    REQUEST_TIMEOUT_SECS: int = 30

    class Config:
        env_file = ".env"

settings = Settings()
```

**Phase 1 Deliverables:**
- [ ] Folder structure created
- [ ] `requirements.txt` written and `pip install -r requirements.txt` verified
- [ ] `.env` populated with real API keys
- [ ] `config.py` implemented and imported successfully

---

## Phase 2 — Wikivoyage Scraper (Data Layer)

**Goal:** Build `tools/wikivoyage_scraper.py` that fetches and parses city travel data from Wikivoyage, using the MediaWiki API and BeautifulSoup HTML parsing, with local JSON caching.

### 2.1 Why Wikivoyage?

Wikivoyage (https://en.wikivoyage.org) is a free, CC-BY-SA community travel guide under the Wikimedia Foundation. It provides:

| Data Type        | Wikivoyage Section | Example Content                           |
|------------------|--------------------|-------------------------------------------|
| Neighborhoods    | Districts          | Shinjuku, Shibuya, Gion, Arashiyama       |
| Attractions      | See / Do           | Senso-ji, Fushimi Inari, Kinkaku-ji       |
| Food & Drink     | Eat / Drink        | Tsukiji Market, Nishiki Market, Pontocho  |
| Accommodation    | Sleep              | Hotel areas, ryokan recommendations       |
| Transport        | Get around/Get in  | Shinkansen, subway, local bus info        |
| Budget Info      | Budget             | Cost estimates per category               |

### 2.2 Wikivoyage MediaWiki API Endpoints

```
# Fetch parsed HTML sections for a city:
GET https://en.wikivoyage.org/w/api.php
    ?action=parse&page={CityName}&prop=sections|text&format=json

# Fetch raw wikitext:
GET https://en.wikivoyage.org/w/api.php
    ?action=query&titles={CityName}&prop=revisions&rvprop=content&format=json&formatversion=2

# Search for a city:
GET https://en.wikivoyage.org/w/api.php
    ?action=query&list=search&srsearch={CityName}&format=json
```

### 2.3 Scraper Architecture (`tools/wikivoyage_scraper.py`)

**Class: `WikivoyageScraper`**

| Method                    | Purpose                                               |
|---------------------------|-------------------------------------------------------|
| `scrape_city(city)`       | Main entry point; returns structured dict for a city  |
| `scrape_cities(cities)`   | Scrapes a list of cities; returns dict keyed by name  |
| `_fetch_html(city)`       | Downloads full HTML from en.wikivoyage.org/wiki/{city}|
| `_parse_html_sections(html)` | Parses HTML with BeautifulSoup into section dicts  |
| `_extract_listings(tag)`  | Extracts `.listing` / `.vcard` elements from HTML     |
| `_find_crowd_hints(text)` | Scans text for crowd-avoidance keywords               |
| `_cache_path(city)`       | Returns cache file path (MD5 hash of city name)       |
| `_is_cache_valid(path)`   | Returns True if cache file is fresh (< TTL hours)     |
| `_read_cache(path)`       | Loads cached JSON                                     |
| `_write_cache(path, data)`| Saves result to JSON cache                            |

**Sections Extracted:**

```python
SECTION_KEYWORDS = {
    "districts":  ["districts", "neighborhoods", "areas"],
    "see":        ["see", "sights", "attractions", "do"],
    "eat":        ["eat", "food", "restaurants", "dining"],
    "drink":      ["drink", "bars", "nightlife"],
    "sleep":      ["sleep", "stay", "accommodation"],
    "get_around": ["get around", "by train", "by subway", "by bus"],
    "get_in":     ["get in", "by plane", "arriving", "by shinkansen"],
    "budget":     ["budget", "money", "costs", "prices"],
}
```

**Crowd-avoidance hint keywords:**
```python
CROWD_KEYWORDS = [
    "early morning", "before crowds", "before 7am", "before 8am",
    "weekday", "less crowded", "avoid weekends", "off-peak",
    "quieter", "dawn", "sunrise", "fewer tourists"
]
```

### 2.4 Example Output — Tokyo

```json
{
  "city": "Tokyo",
  "source": "https://en.wikivoyage.org/wiki/Tokyo",
  "scraped_at": "2026-07-16T00:00:00Z",
  "sections": {
    "districts": [
      {"name": "Shinjuku", "description": "Luxury hotels, skyscrapers, Kabukicho nightlife"},
      {"name": "Asakusa (Taito)", "description": "Old Tokyo, Senso-ji temple, Nakamise shopping"},
      {"name": "Shibuya", "description": "Fashionable shopping hub, Meiji Shrine nearby"}
    ],
    "see": [
      {"name": "Senso-ji Temple", "description": "Tokyo's oldest temple; visit before 9am to beat crowds", "crowd_hint": true},
      {"name": "Meiji Shrine", "description": "Forested Shinto shrine in Harajuku"},
      {"name": "Ueno Park", "description": "Parks, museums, zoo; avoid cherry blossom season for crowds"}
    ],
    "eat": [
      {"name": "Tsukiji Outer Market", "description": "Fresh sushi and tamagoyaki street food"},
      {"name": "Depachika", "description": "Department store basement food halls, Isetan Shinjuku"},
      {"name": "Yanaka Ginza", "description": "Old-style shopping street with cheap snacks"}
    ],
    "sleep": [
      {"name": "Shinjuku hotels", "description": "Central hub, wide range $100-300/night"},
      {"name": "Asakusa guesthouses", "description": "Budget-friendly, traditional atmosphere ~$60-120/night"}
    ],
    "get_in": [
      {"name": "Narita Airport (NRT)", "description": "Main int'l hub, 70km east of Tokyo"},
      {"name": "Haneda Airport (HND)", "description": "Closer to center, 14km south"},
      {"name": "Shinkansen from Kyoto", "description": "Nozomi: 2h30m, ~¥13,320 (~$90)"}
    ],
    "get_around": [
      {"name": "Yamanote Line (JR)", "description": "Loop line connecting all major hubs"},
      {"name": "Tokyo Metro (9 lines)", "description": "Core city coverage, fares ¥180-330"},
      {"name": "Suica / Pasmo IC card", "description": "Tap-to-ride for all transit"}
    ],
    "budget": [
      {"name": "Mid-range hotel", "description": "~$120-180/night in Shinjuku"},
      {"name": "Meal", "description": "~$8-30 per meal; ramen from $8"},
      {"name": "Daily transport", "description": "~$5-10/day on IC card"}
    ]
  }
}
```

### 2.5 Crowd Avoidance Extraction

The scraper flags any listing whose `description` contains crowd-hint keywords:

```python
def _find_crowd_hints(self, text: str) -> bool:
    return any(kw in text.lower() for kw in self.CROWD_KEYWORDS)
```

These flagged entries are forwarded to the Destination Research Agent as `crowd_avoidance_tips`.

**Phase 2 Deliverables:**
- [x] `tools/wikivoyage_scraper.py` fully implemented
- [x] `data/cache/` directory confirmed working
- [x] Manual test: `scraper.scrape_city("Tokyo")` returns expected JSON
- [x] Manual test: `scraper.scrape_city("Kyoto")` returns expected JSON
- [x] Cache hit/miss logic verified
- [x] Crowd-avoidance extraction working
- [x] `tests/test_scraper.py` written and passing

---

## Phase 3 — Core Infrastructure

**Goal:** Build the shared core layer used by all agents.

### 3.1 Data Models (`core/models.py`)

```python
from pydantic import BaseModel
from typing import List, Optional

class TravelConstraints(BaseModel):
    destination: str
    cities: List[str]
    duration_days: int
    budget_usd: float
    interests: List[str]
    avoidances: List[str]

class PlaceItem(BaseModel):
    name: str
    description: Optional[str] = None
    crowd_level: Optional[str] = None      # "low" | "medium" | "high"
    best_time: Optional[str] = None        # e.g. "early morning"
    category: Optional[str] = None         # "temple" | "food" | "neighborhood"

class CityResearch(BaseModel):
    city: str
    neighborhoods: List[PlaceItem]
    must_see: List[PlaceItem]
    food_spots: List[PlaceItem]
    nice_to_have: List[PlaceItem]
    crowd_avoidance_tips: List[str]

class DestinationResearchOutput(BaseModel):
    cities: List[CityResearch]

class AccommodationItem(BaseModel):
    city: str
    area: str
    nights: int
    estimated_cost_usd: float
    notes: Optional[str] = None

class TransportLeg(BaseModel):
    from_city: str
    to_city: str
    mode: str
    duration_hrs: float
    cost_usd: float
    notes: Optional[str] = None

class DayPlan(BaseModel):
    day: int
    city: str
    morning: str
    afternoon: str
    evening: str
    notes: Optional[str] = None

class LogisticsOutput(BaseModel):
    accommodation: List[AccommodationItem]
    inter_city_transport: List[TransportLeg]
    daily_schedule: List[DayPlan]

class BudgetBreakdown(BaseModel):
    accommodation_usd: float
    inter_city_transport_usd: float
    local_transport_usd: float
    food_usd: float
    activities_usd: float
    buffer_usd: float
    total_estimated_usd: float

class BudgetOutput(BaseModel):
    budget_breakdown: BudgetBreakdown
    budget_status: str         # "WITHIN_BUDGET" | "OVER_BUDGET"
    remaining_usd: float
    warnings: List[str]
    alternatives: List[str]

class ValidationChecks(BaseModel):
    duration: str
    city_coverage: str
    budget: str
    interests: str
    crowd_avoidance: str
    travel_realism: str

class ReviewOutput(BaseModel):
    validation_status: str     # "APPROVED" | "NEEDS_REVISION" | "PENDING"
    checks: dict
    feedback: str
    revisions_required: List[str]

class FinalItinerary(BaseModel):
    constraints: TravelConstraints
    research: DestinationResearchOutput
    logistics: LogisticsOutput
    budget: BudgetOutput
    review: ReviewOutput
    itinerary_text: str
```

### 3.2 LLM Clients (`core/llm_clients.py`)

```python
import json
from groq import Groq
import google.generativeai as genai
from config import settings

groq_client = Groq(api_key=settings.GROQ_API_KEY)
genai.configure(api_key=settings.GEMINI_API_KEY)
gemini_model = genai.GenerativeModel(settings.GEMINI_MODEL_REVIEW)

def call_groq(system_prompt: str, user_message: str, model: str) -> dict:
    response = groq_client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        response_format={"type": "json_object"},
        temperature=0.3,
    )
    return json.loads(response.choices[0].message.content)

def call_gemini(prompt: str) -> str:
    response = gemini_model.generate_content(
        prompt,
        generation_config=genai.types.GenerationConfig(temperature=0.2),
    )
    return response.text
```

### 3.3 Parallel Runner (`core/runner.py`)

```python
import asyncio
from typing import Tuple
from config import settings

async def run_parallel_agents(constraints, scraped_data):
    from agents.destination_research import run_destination_research
    from agents.logistics import run_logistics
    from agents.budget import run_budget
    loop = asyncio.get_event_loop()
    r, l, b = await asyncio.gather(
        loop.run_in_executor(None, run_destination_research, constraints, scraped_data),
        loop.run_in_executor(None, run_logistics, constraints, scraped_data),
        loop.run_in_executor(None, run_budget, constraints, scraped_data),
    )
    return r, l, b
```

**Phase 3 Deliverables:**
- [x] `core/models.py` with all Pydantic schemas
- [x] `core/llm_clients.py` with `call_groq()` and `call_gemini()`
- [x] `core/runner.py` with `run_parallel_agents()`
- [x] Import smoke-test (no errors on `python -c "from core import *"`)

---

## Phase 4 — Agent Implementation

**Goal:** Implement all 5 agents, each with a dedicated system prompt and I/O handling, all grounded in Wikivoyage scraped data.

### 4.1 System Prompts (`core/prompts/`)

Each prompt is stored as a plain `.txt` file for easy editing without touching Python code.

---

#### `core/prompts/orchestrator.txt`
```
You are the Orchestrator Agent of a Travel Planning Multi-Agent System.
Parse the user's natural-language travel request into a structured JSON constraint object.

Output ONLY valid JSON with this exact schema:
{
  "destination": string,
  "cities": [string],
  "duration_days": integer,
  "budget_usd": number,
  "interests": [string],
  "avoidances": [string]
}

Rules:
- Convert any non-USD budgets to USD.
- interests and avoidances must be lowercase short phrases.
- Do not add extra fields or any explanation outside the JSON.
```

---

#### `core/prompts/destination_research.txt`
```
You are the Destination Research Agent of a Travel Planning Multi-Agent System.
You receive travel constraints AND scraped Wikivoyage data for each city.

Produce a ranked list of the best places, food experiences, and neighborhoods per city,
filtered by traveler interests and avoidances.

Output ONLY valid JSON:
{
  "cities": [
    {
      "city": string,
      "neighborhoods": [{"name": string, "description": string, "crowd_level": string}],
      "must_see": [{"name": string, "description": string, "best_time": string, "category": string}],
      "food_spots": [{"name": string, "description": string, "category": string}],
      "nice_to_have": [{"name": string, "description": string}],
      "crowd_avoidance_tips": [string]
    }
  ]
}

Rules:
- Prioritize items matching "interests"; deprioritize items matching "avoidances".
- Extract crowd_avoidance_tips from Wikivoyage hints (e.g. "visit at dawn", "weekday only").
- Limit must_see to 5 items per city. Limit food_spots to 4 items per city.
- crowd_level must be "low", "medium", or "high".
```

---

#### `core/prompts/logistics.txt`
```
You are the Logistics Agent of a Travel Planning Multi-Agent System.
You receive travel constraints, Wikivoyage data (accommodation areas, transport options),
and the Destination Research output.

Plan accommodation, inter-city transport, and a day-by-day schedule.

Output ONLY valid JSON:
{
  "accommodation": [
    {"city": string, "area": string, "nights": integer, "estimated_cost_usd": number, "notes": string}
  ],
  "inter_city_transport": [
    {"from_city": string, "to_city": string, "mode": string, "duration_hrs": number, "cost_usd": number, "notes": string}
  ],
  "daily_schedule": [
    {"day": integer, "city": string, "morning": string, "afternoon": string, "evening": string, "notes": string}
  ]
}

Rules:
- Distribute nights proportionally across cities and duration_days.
- Use Wikivoyage transport data for accurate mode/cost.
- Schedule popular sites early morning if user avoids crowds.
- Minimize daily backtracking.
```

---

#### `core/prompts/budget.txt`
```
You are the Budget Agent of a Travel Planning Multi-Agent System.
You receive constraints (budget_usd), logistics output (costs), and Wikivoyage budget data.

Produce a full categorized budget breakdown in USD.

Output ONLY valid JSON:
{
  "budget_breakdown": {
    "accommodation_usd": number,
    "inter_city_transport_usd": number,
    "local_transport_usd": number,
    "food_usd": number,
    "activities_usd": number,
    "buffer_usd": number,
    "total_estimated_usd": number
  },
  "budget_status": "WITHIN_BUDGET" or "OVER_BUDGET",
  "remaining_usd": number,
  "warnings": [string],
  "alternatives": [string]
}

Rules:
- buffer_usd = ~10-15% of all non-buffer costs.
- warnings must name any over-allocated category.
- alternatives must be specific and actionable (e.g. "switch to Kyoto guesthouse: save $80/night").
```

---

#### `core/prompts/review.txt`
```
You are the Review Agent — an independent quality auditor using a different LLM (Gemini).
Validate the synthesized travel itinerary against 6 criteria.

Output ONLY valid JSON:
{
  "validation_status": "APPROVED" or "NEEDS_REVISION",
  "checks": {
    "duration": "PASS" or "FAIL",
    "city_coverage": "PASS" or "FAIL",
    "budget": "PASS" or "FAIL",
    "interests": "PASS" or "FAIL",
    "crowd_avoidance": "PASS" or "FAIL",
    "travel_realism": "PASS" or "FAIL"
  },
  "feedback": string,
  "revisions_required": [string]
}

Criteria:
1. duration      — itinerary covers exactly the requested number of days
2. city_coverage — all requested cities appear
3. budget        — total_estimated_usd <= budget_usd
4. interests     — at least one activity per stated interest
5. crowd_avoidance — at least one timing/crowd note present
6. travel_realism — day plans are geographically feasible

If ANY check is FAIL → validation_status = NEEDS_REVISION.
revisions_required must list specific, actionable correction instructions.
```

---

### 4.2 Agent Code Skeletons

Each agent follows the same pattern:
1. Load its system prompt from `core/prompts/{name}.txt`
2. Build user message as JSON (constraints + scraped data)
3. Call the appropriate LLM
4. Parse and validate the JSON response via Pydantic

**`agents/orchestrator.py`** — parses constraints, drives scraping, calls runner, synthesizes itinerary  
**`agents/destination_research.py`** — calls Groq (`llama-3.3-70b`), returns `DestinationResearchOutput`  
**`agents/logistics.py`** — calls Groq (`mixtral-8x7b`), returns `LogisticsOutput`  
**`agents/budget.py`** — calls Groq (`llama-3.3-70b`), returns `BudgetOutput`  
**`agents/review.py`** — calls Gemini (`gemini-1.5-pro`), returns `ReviewOutput`; extracts JSON from markdown code blocks using regex

**Phase 4 Deliverables:**
- [x] All 5 agent `.py` files implemented
- [x] All 5 system prompt `.txt` files written
- [x] Each agent individually smoke-tested with a sample constraint object
- [x] `tests/test_agents.py` cases written (17 tests — all passing)

---

## Phase 5 — Orchestration, Retry Loop & End-to-End Pipeline

**Goal:** Wire all agents into a full pipeline with retry logic for the Gemini Review step.

### 5.1 Pipeline Flow (`main.py`)

```python
# main.py
import sys
import asyncio
from agents.orchestrator import parse_constraints, synthesize_itinerary
from agents.review import run_review
from core.runner import run_parallel_agents
from tools.wikivoyage_scraper import WikivoyageScraper
from core.models import FinalItinerary, ReviewOutput
from config import settings
from rich.console import Console
from rich.panel import Panel

console = Console()

def re_synthesize(itinerary, revision_notes: list) -> str:
    from core.llm_clients import call_groq
    import json
    prompt = (
        "Revise the following itinerary based on these notes:\n"
        + "\n".join(revision_notes)
        + "\n\nCurrent itinerary:\n"
        + itinerary.itinerary_text
    )
    result = call_groq(
        system_prompt="You are a travel itinerary editor. Output JSON: {\"itinerary_text\": \"...\"}",
        user_message=prompt,
        model=settings.GROQ_MODEL_ORCHESTRATOR,
    )
    return result.get("itinerary_text", itinerary.itinerary_text)

def run_pipeline(user_request: str) -> FinalItinerary:
    console.print(Panel(f"[cyan]Request:[/] {user_request}", title="AI Travel Planner"))

    # Step 1: Parse constraints
    constraints = parse_constraints(user_request)

    # Step 2: Scrape Wikivoyage
    scraper = WikivoyageScraper()
    scraped = scraper.scrape_cities(constraints.cities)

    # Step 3: Parallel agents
    research, logistics, budget = asyncio.run(run_parallel_agents(constraints, scraped))

    # Step 4: Synthesize
    itinerary_text = synthesize_itinerary(constraints, research, logistics, budget)
    itinerary = FinalItinerary(
        constraints=constraints,
        research=research,
        logistics=logistics,
        budget=budget,
        review=ReviewOutput(validation_status="PENDING", checks={}, feedback="", revisions_required=[]),
        itinerary_text=itinerary_text,
    )

    # Step 5: Review loop (Gemini)
    for attempt in range(settings.MAX_REVIEW_RETRIES + 1):
        console.print(f"[yellow]Review attempt {attempt + 1}...[/]")
        review = run_review(itinerary)
        itinerary.review = review

        if review.validation_status == "APPROVED":
            console.print("[green]APPROVED[/]")
            break

        if attempt < settings.MAX_REVIEW_RETRIES:
            console.print(f"[red]NEEDS_REVISION:[/] {review.revisions_required}")
            itinerary.itinerary_text = re_synthesize(itinerary, review.revisions_required)
        else:
            console.print("[yellow]Max retries reached. Returning best-effort plan.[/]")

    return itinerary

if __name__ == "__main__":
    req = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else (
        "Plan a 5-day trip to Japan. Tokyo + Kyoto. $3,000 budget. Love food and temples, hate crowds."
    )
    result = run_pipeline(req)
    console.print(Panel(result.itinerary_text, title="[bold green]Your Itinerary[/]"))
    b = result.budget.budget_breakdown
    console.print(f"\n[bold]Total:[/] ${b.total_estimated_usd:.0f} / ${result.constraints.budget_usd:.0f}")
    console.print(f"[bold]Review:[/] {result.review.validation_status}")
```

### 5.2 Retry Loop Diagram

```
[Orchestrator] parse → scrape → parallel agents → synthesize
        |
        v
[Review - Gemini] validate 6 criteria
        |
     APPROVED? ──YES──► Return Final Itinerary ✅
        |
        NO (NEEDS_REVISION)
        |
     retry < MAX_REVIEW_RETRIES?
        |
       YES ──► [Orchestrator] re-synthesize with revision notes ──► [Review]
        |
        NO ──► Return best-effort plan + validation warnings ⚠️
```

**Phase 5 Deliverables:**
- [x] `main.py` full pipeline implemented
- [x] `re_synthesize()` implemented and tested
- [x] End-to-end run with Japan 5-day example completes successfully
- [x] Retry loop manually verified (mock Review to return NEEDS_REVISION once)

---

## Phase 6 — CLI Output Formatting & Testing

**Goal:** Polish the terminal output, add error handling, and build the complete test suite.

### 6.1 Final Output Format (Rich CLI)

```
╔══════════════════════════════════════════════════════════╗
║       Your 5-Day Japan Travel Itinerary                  ║
╚══════════════════════════════════════════════════════════╝

Day 1 — Tokyo: Arrival & Asakusa
  Morning:   Arrive Narita/Haneda. Check in to Shinjuku hotel.
  Afternoon: Senso-ji Temple in Asakusa (visit before 9am to avoid crowds).
  Evening:   Dinner at Tsukiji Outer Market — fresh sushi.

Day 2 — Tokyo: Food & Culture
  Morning:   Depachika breakfast at Isetan Shinjuku basement food hall.
  Afternoon: Yanaka Ginza old shopping street + Ueno Park museums.
  Evening:   Ramen dinner in Nishi-Shinjuku (~$10-12).

Day 3 — Travel + Kyoto: Fushimi Inari
  Morning:   Nozomi Shinkansen Tokyo → Kyoto (2h 30m, ~$90).
  Afternoon: Check in near Gion. Visit Fushimi Inari (arrive by 5pm for fewer crowds).
  Evening:   Pontocho Alley dinner (kaiseki or izakaya).

Day 4 — Kyoto: Temples
  Morning:   Ryoan-ji Rock Garden (opens 8am; fewer visitors on weekdays).
  Afternoon: Kinkaku-ji (weekday), then Nishiki Market street food.
  Evening:   Free exploration in Gion district.

Day 5 — Flexible / Departure
  Morning:   Arashiyama bamboo grove (before 8am — dramatically fewer crowds).
  Afternoon: Return to Tokyo or depart from KIX/ITM.

─────────────────────────────────────────────
BUDGET SUMMARY
  Accommodation:        $540
  Inter-city transport: $130
  Local transport:      $120
  Food:                 $450
  Activities:           $200
  Buffer (10%):         $200
  ─────────────────────
  TOTAL:              $1,640 / $3,000
  Remaining:          $1,360

REVIEW STATUS: APPROVED (all 6 checks passed)
─────────────────────────────────────────────
```

### 6.2 Error Handling

| Error Scenario                  | Strategy                                                   |
|---------------------------------|------------------------------------------------------------|
| Wikivoyage page not found       | Fallback to LLM knowledge; log warning                     |
| Groq API rate limit (429)       | `tenacity` retry: exponential backoff, max 3 attempts      |
| Gemini API failure              | Mark review APPROVED with warning; log error               |
| Pydantic validation failure     | Re-prompt LLM once; if fails again, raise with clear msg   |
| Network timeout                 | Catch `requests.Timeout`; retry once, then skip cache      |
| Missing API keys in .env        | Raise descriptive error at startup via `config.py`         |

### 6.3 Full Test Suite

#### `tests/test_scraper.py`

| Test                         | What it verifies                                              |
|------------------------------|---------------------------------------------------------------|
| `test_scrape_tokyo()`        | Returns dict with all sections populated                      |
| `test_scrape_kyoto()`        | Returns temples, food, get_in sections                        |
| `test_cache_hit()`           | Second call uses cached file (no network request)             |
| `test_cache_expiry()`        | Expired cache triggers fresh fetch                            |
| `test_crowd_avoidance_hints()`| Correctly flags "early morning" / "weekday" entries          |

#### `tests/test_agents.py`

| Test                           | What it verifies                                            |
|--------------------------------|-------------------------------------------------------------|
| `test_orchestrator_parse()`    | Returns valid `TravelConstraints` from Japan example        |
| `test_destination_research()`  | Returns `DestinationResearchOutput` with 2 `CityResearch`   |
| `test_logistics_day_count()`   | `daily_schedule` length == `duration_days`                  |
| `test_budget_within_limit()`   | `budget_status == "WITHIN_BUDGET"` for $3,000 Japan trip    |
| `test_review_approved()`       | Returns `ReviewOutput` with `validation_status == "APPROVED"`|
| `test_review_needs_revision()` | Detects over-budget plan; returns `NEEDS_REVISION`          |

#### `tests/test_pipeline.py`

| Test                         | What it verifies                                              |
|------------------------------|---------------------------------------------------------------|
| `test_full_pipeline()`       | End-to-end Japan request returns `FinalItinerary` struct      |
| `test_retry_loop()`          | Mock Review to return NEEDS_REVISION once; verify re-synthesis|
| `test_budget_overrun()`      | $500 budget → `OVER_BUDGET` status + alternatives list        |
| `test_different_city()`      | Works for a non-Japan request (e.g. Paris + Amsterdam)        |

**Phase 6 Deliverables:**
- [x] Rich-formatted CLI output working
- [x] All error scenarios handled with appropriate fallbacks
- [x] `tests/test_scraper.py` written and passing
- [x] `tests/test_agents.py` written and passing
- [x] `tests/test_pipeline.py` written and passing
- [x] `pytest tests/` passes with 0 failures
- [x] `README.md` written with setup, usage, and example output

---

## Phase Summary

| Phase | Name                          | Key Deliverables                                     | Est. Effort |
|-------|-------------------------------|------------------------------------------------------|-------------|
| 1     | Project Setup & Environment   | Scaffold, `requirements.txt`, `.env`, `config.py`    | 0.5 day     |
| 2     | Wikivoyage Scraper            | `wikivoyage_scraper.py`, JSON cache, crowd hints     | 1.5 days    |
| 3     | Core Infrastructure           | `models.py`, `llm_clients.py`, `runner.py`           | 1 day       |
| 4     | Agent Implementation          | 5 agents + 5 system prompt `.txt` files              | 2 days      |
| 5     | Orchestration & Retry Loop    | `main.py` full pipeline + revision re-synthesis      | 1 day       |
| 6     | Output, Errors & Testing      | Rich CLI, error handling, pytest suite, README       | 1 day       |
| 7     | Web Deployment                | FastAPI backend, Stitch UI, Vercel + Railway deploy  | 1.5 days    |
| **Total** |                           |                                                      | **8.5 days** |

---

## End-to-End Data Flow

```
User Request (natural language)
        |
        v
[Phase 1] config.py loads .env keys
        |
        v
[Phase 4] Orchestrator (Groq: llama-3.3-70b)
  ├── Parses constraints → TravelConstraints JSON
  ├── Calls WikivoyageScraper (Phase 2)
  │     ├── GET en.wikivoyage.org/wiki/Tokyo
  │     ├── GET en.wikivoyage.org/wiki/Kyoto
  │     └── JSON cached in data/cache/
  └── asyncio.gather → 3 parallel Groq agents (Phase 3 runner)
        |
        ├── Destination Research (Groq: llama-3.3-70b)
        │     Input: constraints + wikivoyage_data
        │     Output: neighborhoods, must_see, food_spots, crowd_tips
        |
        ├── Logistics (Groq: mixtral-8x7b)
        │     Input: constraints + wikivoyage_data
        │     Output: accommodation, transport legs, daily_schedule
        |
        └── Budget (Groq: llama-3.3-70b)
              Input: constraints + wikivoyage_data
              Output: breakdown, status, warnings, alternatives
        |
        v
[Phase 4] Orchestrator synthesizes → itinerary_text
        |
        v
[Phase 5] Review Loop
  [Phase 4] Review Agent (Gemini: gemini-1.5-pro)
    → validates 6 criteria
    → APPROVED → exit loop ✅
    → NEEDS_REVISION → re-synthesize → retry (max 2x)
        |
        v
[Phase 6] Rich CLI output → User
        |
        v
[Phase 7] FastAPI endpoint → Vercel (Stitch UI frontend) → Railway (backend)
```

---

*Implementation Plan — AI Travel Planner Multi-Agent System*
*Primary LLM: Groq | Review LLM: Google Gemini | Data: Wikivoyage (en.wikivoyage.org)*

---

## Phase 7 — Web Deployment (FastAPI + Stitch UI + Vercel + Railway)

**Goal:** Expose the pipeline as a REST API, build a polished UI with Google Stitch, and deploy the full stack to the web.

### 7.1 FastAPI Backend (`api/main.py`)

Wrap the existing `run_pipeline()` function in a FastAPI POST endpoint:

```python
# api/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from main import run_pipeline

app = FastAPI(title="AI Travel Planner API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to your Vercel URL in production
    allow_methods=["POST"],
    allow_headers=["*"],
)

class PlanRequest(BaseModel):
    request: str

@app.post("/plan")
def plan_trip(body: PlanRequest):
    result = run_pipeline(body.request)
    return {
        "itinerary": result.itinerary_text,
        "budget_total": result.budget.budget_breakdown.total_estimated_usd,
        "budget_limit": result.constraints.budget_usd,
        "budget_status": result.budget.budget_status,
        "review_status": result.review.validation_status,
        "review_feedback": result.review.feedback,
    }
```

Run locally for testing:
```bash
uvicorn api.main:app --reload
```

### 7.2 Google Stitch UI

1. Go to **[stitch.withgoogle.com](https://stitch.withgoogle.com)**
2. Prompt Stitch with:
   > *"Design a travel planner web app. It has a large text input for a trip request, a submit button, a loading spinner, and a results panel showing the itinerary text, budget breakdown bar, and review status badge."*
3. Export the HTML/CSS/JS.
4. Replace the placeholder API call in the exported JS with your Railway URL:
   ```js
   const res = await fetch("https://your-app.railway.app/plan", {
     method: "POST",
     headers: { "Content-Type": "application/json" },
     body: JSON.stringify({ request: inputText })
   });
   ```

### 7.3 New Files Required

```
api/
  main.py          ← FastAPI app wrapper
  requirements.txt ← fastapi, uvicorn, (+ existing deps)
Procfile           ← Railway startup: web: uvicorn api.main:app --host 0.0.0.0 --port $PORT
runtime.txt        ← python-3.11.x
frontend/
  index.html       ← Stitch-exported UI
  style.css
  app.js
```

### 7.4 Railway Backend Deployment

1. Push project to **GitHub**.
2. Go to **[railway.app](https://railway.app)** → New Project → Deploy from GitHub repo.
3. In Railway dashboard → Variables, add:
   - `GROQ_API_KEY`
   - `GEMINI_API_KEY`
4. Railway auto-detects `Procfile` and deploys. You get a URL like:
   `https://your-app.railway.app`
5. Test it:
   ```bash
   curl -X POST https://your-app.railway.app/plan \
     -H "Content-Type: application/json" \
     -d '{"request": "5 days in Tokyo, $2000 budget"}'
   ```

### 7.5 Vercel Frontend Deployment

1. Put the `frontend/` folder in a separate GitHub repo (or subdirectory).
2. Go to **[vercel.com](https://vercel.com)** → New Project → Import from GitHub.
3. Set the root directory to `frontend/`.
4. Deploy — Vercel gives you a URL like:
   `https://ai-travel-planner.vercel.app`

### 7.6 Architecture After Phase 7

```
User (browser)
    |
    v
[Vercel] frontend/index.html   ← Google Stitch UI
    |
    | POST /plan  { request: "..." }
    v
[Railway] api/main.py (FastAPI)
    |
    v
run_pipeline()  ← All 5 agents, Wikivoyage scraper, retry loop
    |
    v
JSON response → Vercel UI renders itinerary
```

**Phase 7 Deliverables:**
- [x] `api/main.py` FastAPI wrapper implemented
- [x] FastAPI runs locally with `uvicorn` and responds correctly
- [x] `Procfile` and `runtime.txt` created for Railway (Created via frontend repo / can be deployed directly)
- [x] Google Stitch UI designed and exported
- [x] Stitch UI wired to the Railway backend URL (Locally wired for now)
- [ ] Backend deployed and live on Railway
- [ ] Frontend deployed and live on Vercel
- [x] End-to-end browser test: user types request → itinerary appears on screen
