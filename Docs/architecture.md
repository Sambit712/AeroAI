# Architecture: AI Travel Planner — Multi-Agent System

> **Source context:** [`Docs/context.md`](./Docs/context.md)
> **Primary LLM:** [Groq](https://groq.com) (`llama-3.3-70b-versatile` / `mixtral-8x7b-32768`)
> **Review Agent LLM:** [Google Gemini](https://ai.google.dev) (`gemini-1.5-pro`)

---

## 1. System Overview

The **AI Travel Planner** is a **Multi-Agent System (MAS)** that converts a short, natural-language travel request into a validated, structured trip itinerary. Five specialized AI agents collaborate under the coordination of an Orchestrator, each powered by an appropriate LLM backend.

```
+----------------------------------------------------------+
|                      User Interface                      |
|              (CLI / Web API / Chat Interface)            |
+-------------------------+--------------------------------+
                          |  Natural-Language Travel Request
                          v
+----------------------------------------------------------+
|                  Orchestrator Agent                      |
|                  LLM: Groq (llama-3.3-70b)               |
|  * Parses request  * Delegates tasks  * Synthesizes      |
+----+------------------+------------------+---------------+
     |                  |                  |
     v                  v                  v
+-----------+    +-----------+    +---------------+
| Destination|   | Logistics |   |   Budget      |
| Research   |   |  Agent    |   |   Agent       |
|   Agent    |   |           |   |               |
| Groq LLM  |   | Groq LLM  |   |  Groq LLM     |
+-----------+    +-----------+    +---------------+
     |                  |                  |
     +------------------+------------------+
                        |  Combined Outputs
                        v
+----------------------------------------------------------+
|                    Review Agent                          |
|              LLM: Gemini 1.5 Pro                         |
|  * Quality validation  * Constraint checking             |
+-------------------------+--------------------------------+
                          |  Validated Final Itinerary
                          v
+----------------------------------------------------------+
|                  Final Output to User                    |
|     (Structured Itinerary + Budget Breakdown)            |
+----------------------------------------------------------+
```

---

## 2. LLM Strategy

| Agent                      | LLM Provider  | Model                       | Rationale                                                        |
|----------------------------|---------------|-----------------------------|------------------------------------------------------------------|
| Orchestrator Agent         | Groq          | `llama-3.3-70b-versatile`   | Fast orchestration, structured JSON output, low latency          |
| Destination Research Agent | Groq          | `llama-3.3-70b-versatile`   | Strong reasoning for nuanced preference matching                 |
| Logistics Agent            | Groq          | `mixtral-8x7b-32768`        | Long-context handling for multi-city route planning              |
| Budget Agent               | Groq          | `llama-3.3-70b-versatile`   | Reliable arithmetic reasoning + structured cost breakdowns       |
| Review Agent               | Google Gemini | `gemini-1.5-pro`            | Thorough multi-dimensional validation; strong at checklist tasks |

### Why Groq for primary agents?
- **Ultra-low latency** inference (tokens/sec far exceeds hosted alternatives)
- **Parallel agent execution** benefits greatly from fast responses
- **Cost-efficient** for high-frequency orchestration calls
- Native support for structured/JSON output modes

### Why Gemini for the Review Agent?
- Gemini 1.5 Pro's **large context window (1M tokens)** is ideal for reviewing the full combined output of all three parallel agents
- Strong **instruction-following for checklist-style validation tasks**
- Acts as an **independent auditor** using a different model family, reducing single-model bias

---

## 3. Agent Specifications

### 3.1 Orchestrator Agent

| Property  | Value                                              |
|-----------|----------------------------------------------------|
| Role      | Master coordinator and plan synthesizer            |
| LLM       | Groq — `llama-3.3-70b-versatile`                   |
| Input     | Raw natural-language travel request from the user  |
| Output    | Structured task specs for sub-agents + final plan  |
| Tools     | None (pure reasoning + delegation)                 |

**Responsibilities:**
1. Parse the user request into a structured constraint object:
   ```json
   {
     "destination": "Japan",
     "cities": ["Tokyo", "Kyoto"],
     "duration_days": 5,
     "budget_usd": 3000,
     "interests": ["food", "temples"],
     "avoidances": ["crowds"]
   }
   ```
2. Dispatch parallel tasks to Destination Research, Logistics, and Budget agents.
3. Collect all sub-agent outputs and synthesize into a unified trip plan.
4. Pass synthesized plan to the Review Agent.
5. Return the review-approved itinerary to the user.

---

### 3.2 Destination Research Agent

| Property  | Value                                                          |
|-----------|----------------------------------------------------------------|
| Role      | Finds places, experiences, and food recommendations           |
| LLM       | Groq — `llama-3.3-70b-versatile`                               |
| Input     | Constraint object (cities, interests, avoidances)             |
| Output    | Ranked list of recommended places categorized by city         |
| Tools     | (Optional) Web search via Tavily / SerpAPI                    |

**Output Schema:**
```json
{
  "tokyo": {
    "neighborhoods": ["Yanaka", "Shimokitazawa"],
    "food_spots": ["Tsukiji Outer Market", "Depachika basement food halls"],
    "must_do": ["Senso-ji (early morning)", "Ueno Park"],
    "nice_to_have": ["teamLab Planets", "Akihabara"]
  },
  "kyoto": {
    "neighborhoods": ["Fushimi", "Arashiyama"],
    "temples": ["Fushimi Inari (at dawn)", "Ryoan-ji", "Kinkaku-ji (weekday)"],
    "food_spots": ["Nishiki Market", "Pontocho Alley"],
    "crowd_avoidance_tips": ["Visit Fushimi Inari before 7am", "Skip Arashiyama on weekends"]
  }
}
```

---

### 3.3 Logistics Agent

| Property  | Value                                                              |
|-----------|--------------------------------------------------------------------|
| Role      | Manages accommodation, transport, and day-by-day sequencing        |
| LLM       | Groq — `mixtral-8x7b-32768`                                        |
| Input     | Constraint object + Destination Research output                    |
| Output    | Hotel suggestions, transport plan, daily schedule template         |
| Tools     | (Optional) Maps API / distance calculator / hotel pricing API      |

**Output Schema:**
```json
{
  "accommodation": {
    "tokyo": { "area": "Shinjuku", "nights": 2, "estimated_cost_usd": 280 },
    "kyoto": { "area": "Gion", "nights": 2, "estimated_cost_usd": 260 }
  },
  "inter_city_transport": {
    "mode": "Shinkansen (Nozomi)",
    "route": "Tokyo to Kyoto",
    "duration_hrs": 2.5,
    "cost_usd": 130
  },
  "daily_schedule": [
    { "day": 1, "city": "Tokyo", "focus": "Arrival + Senso-ji evening" },
    { "day": 2, "city": "Tokyo", "focus": "Tsukiji + Yanaka + teamLab" },
    { "day": 3, "city": "Kyoto", "focus": "Travel day + Fushimi Inari" },
    { "day": 4, "city": "Kyoto", "focus": "Temples + Nishiki Market" },
    { "day": 5, "city": "Flexible", "focus": "Departure or bonus half-day" }
  ]
}
```

---

### 3.4 Budget Agent

| Property  | Value                                                                |
|-----------|----------------------------------------------------------------------|
| Role      | Breaks down costs, validates total, suggests alternatives            |
| LLM       | Groq — `llama-3.3-70b-versatile`                                     |
| Input     | Constraint object + Logistics output (hotels, transport)             |
| Output    | Categorized budget breakdown + warnings + alternatives               |
| Tools     | (Optional) Currency conversion API / hotel price lookup              |

**Output Schema:**
```json
{
  "budget_breakdown": {
    "accommodation_usd": 540,
    "inter_city_transport_usd": 130,
    "local_transport_usd": 120,
    "food_usd": 450,
    "activities_usd": 200,
    "buffer_usd": 200,
    "total_estimated_usd": 1640
  },
  "budget_status": "WITHIN_BUDGET",
  "remaining_usd": 1360,
  "warnings": [],
  "alternatives": [
    "Swap Gion ryokan for a Kyoto guesthouse to save ~$80/night"
  ]
}
```

---

### 3.5 Review Agent

| Property  | Value                                                                 |
|-----------|-----------------------------------------------------------------------|
| Role      | Independent quality validator and constraint checker                  |
| LLM       | Google Gemini — `gemini-1.5-pro`                                      |
| Input     | Complete synthesized itinerary from the Orchestrator                  |
| Output    | Validation report with PASS/FAIL per criterion + corrected plan       |
| Tools     | None (pure analysis)                                                  |

**Validation Checklist:**

| # | Check                   | Pass Condition                               |
|---|-------------------------|----------------------------------------------|
| 1 | Duration compliance     | Itinerary spans exactly 5 days               |
| 2 | City coverage           | Both Tokyo AND Kyoto are included            |
| 3 | Budget adherence        | Total estimated cost <= $3,000 USD           |
| 4 | Interest alignment      | Food + temple experiences are present        |
| 5 | Crowd avoidance         | Off-peak / quiet alternatives suggested      |
| 6 | Travel-time realism     | Day plans are logistically achievable        |

**Output Schema:**
```json
{
  "validation_status": "APPROVED",
  "checks": {
    "duration": "PASS",
    "city_coverage": "PASS",
    "budget": "PASS",
    "interests": "PASS",
    "crowd_avoidance": "PASS",
    "travel_realism": "PASS"
  },
  "feedback": "All constraints satisfied. The itinerary is well-structured with realistic travel times.",
  "revisions_required": []
}
```

> If `validation_status` is `NEEDS_REVISION`, the Orchestrator re-synthesizes with the Gemini feedback and resubmits for review (max 2 revision loops).

---

## 4. Agent Interaction Flow

```
User Request (natural language)
        |
        v
+-----------------------------------------------------------------------+
|  ORCHESTRATOR AGENT  (Groq: llama-3.3-70b-versatile)                 |
|                                                                       |
|  Step 1: Parse & extract constraints -> JSON constraint object        |
|  Step 2: Dispatch parallel tasks                                      |
+-----------------------------------------------------------------------+
        |                    |                    |
        v                    v                    v
+--------------+   +--------------+   +--------------+
| DESTINATION  |   |  LOGISTICS   |   |    BUDGET    |
|  RESEARCH    |   |    AGENT     |   |    AGENT     |
|    AGENT     |   |              |   |              |
| Groq:llama3  |   | Groq:mixtral |   | Groq:llama3  |
+--------------+   +--------------+   +--------------+
        |                    |                    |
        +--------------------+--------------------+
                             | All outputs returned
                             v
               +-------------------------------+
               |       ORCHESTRATOR            |
               |  Step 3: Synthesize combined  |
               |          plan                 |
               +---------------+---------------+
                               |
                               v
               +-------------------------------+
               |        REVIEW AGENT           |
               |  Gemini: gemini-1.5-pro        |
               |  Validates all 6 criteria      |
               +-------+---------------+--------+
                       |               |
                  APPROVED        NEEDS_REVISION
                       |               |
                       v        (re-synthesize, max 2 retries)
             Final Itinerary --> User
```

---

## 5. Project Folder Structure

```
travel-planner-mas/
|
+-- Docs/
|   +-- context.md                  # Problem statement (source of truth)
|
+-- architecture.md                 # This document
|
+-- agents/
|   +-- __init__.py
|   +-- orchestrator.py             # Orchestrator Agent (Groq)
|   +-- destination_research.py     # Destination Research Agent (Groq)
|   +-- logistics.py                # Logistics Agent (Groq)
|   +-- budget.py                   # Budget Agent (Groq)
|   +-- review.py                   # Review Agent (Gemini)
|
+-- core/
|   +-- __init__.py
|   +-- llm_clients.py              # Groq + Gemini client initializers
|   +-- models.py                   # Pydantic schemas for all I/O objects
|   +-- runner.py                   # Parallel agent execution runner
|   +-- prompts/
|       +-- orchestrator.txt
|       +-- destination_research.txt
|       +-- logistics.txt
|       +-- budget.txt
|       +-- review.txt
|
+-- tools/
|   +-- __init__.py
|   +-- web_search.py               # Optional: SerpAPI / Tavily integration
|   +-- currency_converter.py       # Optional: FX rate lookup
|   +-- map_utils.py                # Optional: distance/travel time
|
+-- main.py                         # Entry point: accepts user request
+-- config.py                       # API keys, model names, settings
+-- requirements.txt
+-- .env                            # GROQ_API_KEY, GEMINI_API_KEY, etc.
```

---

## 6. Technology Stack

| Layer              | Technology / Library                                        |
|--------------------|-------------------------------------------------------------|
| Primary LLM        | Groq API (`groq` Python SDK)                                |
| Review LLM         | Google Gemini API (`google-generativeai`)                   |
| Agent Framework    | Custom (pure Python) or LangGraph                           |
| Parallelism        | `asyncio` + `asyncio.gather()` for concurrent agent calls   |
| Data Validation    | Pydantic v2                                                 |
| Web Search (opt.)  | Tavily API or SerpAPI                                       |
| Environment        | `python-dotenv` for secret management                       |
| Runtime            | Python 3.11+                                                |

---

## 7. Environment Configuration

```env
# .env

# Groq (Primary Agents)
GROQ_API_KEY=gsk_...

# Google Gemini (Review Agent)
GEMINI_API_KEY=AIza...

# Model selections (overridable)
GROQ_MODEL_ORCHESTRATOR=llama-3.3-70b-versatile
GROQ_MODEL_RESEARCH=llama-3.3-70b-versatile
GROQ_MODEL_LOGISTICS=mixtral-8x7b-32768
GROQ_MODEL_BUDGET=llama-3.3-70b-versatile
GEMINI_MODEL_REVIEW=gemini-1.5-pro

# Optional tool API keys
TAVILY_API_KEY=tvly-...
SERPAPI_KEY=...
```

---

## 8. Core Data Models (Pydantic)

```python
# core/models.py

from pydantic import BaseModel
from typing import List, Optional

class TravelConstraints(BaseModel):
    destination: str
    cities: List[str]
    duration_days: int
    budget_usd: float
    interests: List[str]
    avoidances: List[str]

class DestinationResearchOutput(BaseModel):
    cities: dict  # keyed by city name

class AccommodationItem(BaseModel):
    area: str
    nights: int
    estimated_cost_usd: float

class DayPlan(BaseModel):
    day: int
    city: str
    focus: str

class LogisticsOutput(BaseModel):
    accommodation: dict
    inter_city_transport: dict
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
    budget_status: str   # "WITHIN_BUDGET" | "OVER_BUDGET"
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
    validation_status: str   # "APPROVED" | "NEEDS_REVISION"
    checks: ValidationChecks
    feedback: str
    revisions_required: List[str]
```

---

## 9. LLM Client Setup

```python
# core/llm_clients.py

from groq import Groq
import google.generativeai as genai
from config import settings

# Groq client (shared across all primary agents)
groq_client = Groq(api_key=settings.GROQ_API_KEY)

# Gemini client (Review Agent only)
genai.configure(api_key=settings.GEMINI_API_KEY)
gemini_model = genai.GenerativeModel(settings.GEMINI_MODEL_REVIEW)

def call_groq(system_prompt: str, user_message: str, model: str) -> str:
    response = groq_client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ],
        response_format={"type": "json_object"}
    )
    return response.choices[0].message.content

def call_gemini(prompt: str) -> str:
    response = gemini_model.generate_content(prompt)
    return response.text
```

---

## 10. Parallel Execution Pattern

```python
# core/runner.py

import asyncio
from agents.destination_research import run_destination_research
from agents.logistics import run_logistics
from agents.budget import run_budget

async def run_parallel_agents(constraints):
    """Run Destination Research, Logistics, and Budget agents concurrently."""
    research_task  = asyncio.create_task(run_destination_research(constraints))
    logistics_task = asyncio.create_task(run_logistics(constraints))
    budget_task    = asyncio.create_task(run_budget(constraints))

    research_output, logistics_output, budget_output = await asyncio.gather(
        research_task, logistics_task, budget_task
    )

    return research_output, logistics_output, budget_output
```

---

## 11. Design Principles

| Principle              | Implementation                                                              |
|------------------------|-----------------------------------------------------------------------------|
| Specialization         | Each agent owns one domain; prompts are scoped to that domain only          |
| Orchestration          | Orchestrator manages control flow; sub-agents are stateless                 |
| Parallelism            | Research, Logistics, Budget agents run concurrently via asyncio.gather      |
| Validation             | Gemini Review Agent acts as an independent, cross-model auditor             |
| Explainability         | All intermediate outputs are structured JSON — traceable at every step      |
| Retry Logic            | If Review fails, Orchestrator revises and resubmits (max 2 revision loops)  |
| Separation of LLMs     | Groq for speed-critical generation; Gemini for deep, holistic review        |

---

## 12. Revision Loop (Review Failure Handling)

```
Synthesized Plan
      |
      v
Review Agent (Gemini)
      |
   APPROVED? --YES--> Return to User (success)
      |
      NO (NEEDS_REVISION)
      |
   retry_count < 2?
      |
     YES --> Orchestrator re-synthesizes with Gemini feedback --> Review Agent
      |
      NO --> Return best-effort plan + validation warnings to User
```

---

## 13. Sample End-to-End Execution

**Input:**
```
Plan a 5-day trip to Japan. Tokyo + Kyoto. $3,000 budget. Love food and temples, hate crowds.
```

**Step 1 — Orchestrator (Groq):** Parses constraints into JSON.

**Step 2 — Parallel (Groq):**
- Destination Research -> recommends Yanaka, Tsukiji, Fushimi Inari at dawn
- Logistics -> 2 nights Tokyo, 2 nights Kyoto, Shinkansen on Day 3
- Budget -> Estimated $1,640 total, $1,360 remaining buffer

**Step 3 — Orchestrator (Groq):** Synthesizes a 5-day itinerary JSON.

**Step 4 — Review Agent (Gemini):** Validates all 6 criteria -> APPROVED

**Output:** Structured 5-day itinerary with day-by-day plan, accommodation, transport, and budget breakdown.

---

*Architecture authored for the AI Travel Planner Multi-Agent System.*
*Primary LLM: Groq | Review LLM: Google Gemini*
