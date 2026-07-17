# AI Travel Planner (Multi-Agent System)

An autonomous multi-agent system that plans hyper-personalized travel itineraries by scraping live data from Wikivoyage and orchestrating multiple LLMs to handle research, logistics, budgeting, and quality review.

Built with Python, Pydantic, Groq (Llama 3), and Google Gemini.

## 🚀 Features

- **Wikivoyage Integration**: Dynamically scrapes and caches live destination data (sights, food, transport, costs).
- **Multi-Agent Architecture**: 5 specialized agents working together:
  - **Orchestrator**: Parses constraints and synthesizes the final text.
  - **Destination Research**: Identifies the best spots based on your interests and avoidances.
  - **Logistics**: Builds a geographically logical day-by-day schedule and plans transport.
  - **Budget**: Calculates a strict, categorized cost breakdown.
  - **Review**: Independent auditor (Gemini) that grades the itinerary against strict criteria.
- **Self-Correcting Loop**: If the Review agent finds flaws (e.g., over budget, missed cities), the itinerary is bounced back to the Orchestrator for revision until it passes.
- **Resilient Fallbacks**: Built-in handling for rate limits (exponential backoff), deprecated models, and API outages.

## 🛠️ Installation

1. Clone this repository.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and add your API keys:
   ```bash
   GROQ_API_KEY=gsk_your_key_here
   GEMINI_API_KEY=AIza_your_key_here
   ```

## 🏃 Usage

Run the pipeline from the command line by passing your natural language request:

```bash
python main.py "Plan me a trip to Japan. Tokyo + Kyoto. $3000 budget. Love food and temples, hate crowds."
```

### Example Output

The CLI will stream progress as agents run in parallel, followed by the final output:

```
+------------------------------ Final Itinerary ------------------------------+
| Day 1 — Tokyo: Arrival & Asakusa                                            |
|   Morning: Arrive and check in to Shinjuku hotel.                           |
|   Afternoon: Senso-ji Temple in Asakusa (visit before 9am to avoid crowds). |
|   Evening: Dinner at Tsukiji Outer Market — fresh sushi.                    |
| ...                                                                         |
+-----------------------------------------------------------------------------+

Budget Estimate: $1640 / $3000
Budget Status: WITHIN_BUDGET
Review Status: APPROVED
```

## 🧪 Testing

Run the full test suite using `pytest`:

```bash
pytest tests/ -v
```

Tests cover scraper logic, agent validation, edge-case fallbacks, and the pipeline retry loop (using mocked LLM calls so no API quota is consumed).
