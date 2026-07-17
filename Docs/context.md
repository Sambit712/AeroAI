# Context: AI Travel Planner — Multi-Agent System

## Overview

This document captures the full detailed context of the problem statement for designing a **Travel Planning Multi-Agent System** as part of an **Automations & Multi-Agent Systems** exercise.

---

## Problem Background

Planning a trip sounds simple at first but quickly becomes overwhelming in practice. A traveler may submit a short, natural-language request such as:

> *"Plan a 5-day trip to Japan. Tokyo + Kyoto. $3,000 budget. Love food and temples, hate crowds."*

Fulfilling such a request well requires combining many different types of work:

- Understanding the traveler's goals and preferences
- Researching destinations and attractions
- Comparing hotels and transport options
- Staying within the specified budget
- Validating that the final itinerary actually matches the original request

---

## Objective

Design a simple **Travel Planning Multi-Agent System** that can automatically convert a short travel request into a useful, structured trip plan.

> **Note:** The goal is **not** to build a perfect travel product, but to demonstrate how multiple specialized AI agents can work together on a real-world problem — framed in a way that product managers can easily understand.

---

## Example User Request

```
Plan a 5-day trip to Japan. Tokyo + Kyoto. $3,000 budget. Love food and temples, hate crowds.
```

### Expected System Output

| Output Component | Description |
|---|---|
| Day-by-day trip outline | A structured itinerary for each day |
| Suggested neighborhoods | Areas to stay in each city |
| Travel logistics | How to move between cities |
| Budget recommendations | Cost-effective suggestions within the $3,000 budget |
| Final itinerary | A cohesive plan respecting user preferences and constraints |

---

## Multi-Agent System Design

The system is composed of **5 specialized agents**, each with a distinct role:

---

### 1. Orchestrator Agent

**Role:** Creates the master plan, assigns work to other agents, and combines all outputs into the final itinerary.

**Responsibilities:**
- Reads and parses the user's natural-language request
- Extracts key constraints:
  - **Destination:** Japan
  - **Duration:** 5 days
  - **Cities:** Tokyo + Kyoto
  - **Budget:** $3,000
  - **Preferences:** Food, temples
  - **Avoidances:** Crowds
- Delegates tasks to the appropriate specialized agents
- Synthesizes all agent outputs into a coherent final travel plan

---

### 2. Destination Research Agent

**Role:** Finds the best places, experiences, and food ideas based on the traveler's preferences.

**Possible Inputs:**
- Web search results
- Travel guides
- Restaurant reviews
- Attraction summaries

**Responsibilities:**
- Recommends neighborhoods, temples, food streets, and local experiences
- Suggests less-crowded alternatives where possible
- Identifies "must-do" vs "nice-to-have" items

**Example Output:**
- Best quiet temple areas in Kyoto
- Food neighborhoods in Tokyo
- Off-peak or less-crowded experiences

---

### 3. Logistics Agent

**Role:** Handles the practical side of moving between locations and finding accommodation.

**Possible Inputs:**
- Hotel APIs or sample hotel data
- Train routes / transit information
- Maps / distance tools

**Responsibilities:**
- Suggests where to stay in each city
- Estimates travel time between locations
- Recommends how to travel from Tokyo to Kyoto
- Builds a realistic sequence for each day to minimize backtracking

**Example Output:**
- 2 nights in Tokyo, 2 nights in Kyoto, 1 flexible day
- Shinkansen (bullet train) between cities
- Day plans structured to reduce unnecessary travel

---

### 4. Budget Agent

**Role:** Ensures the overall plan stays within the user's stated budget.

**Possible Inputs:**
- Currency conversion rates
- Estimated hotel costs
- Food and transport price ranges
- Attraction entry pricing

**Responsibilities:**
- Breaks the total budget into spending categories:
  - **Stay** (accommodation)
  - **Transport** (inter-city and local)
  - **Food** (meals and snacks)
  - **Activities** (temples, tours, etc.)
- Flags when any part of the plan becomes too expensive
- Suggests cheaper alternatives to keep costs in check

**Example Output:**
- Estimated total spend: $2,650
- Central Tokyo hotel cost too high → suggest alternate area

---

### 5. Review Agent

**Role:** Validates the final itinerary before it is presented to the user — acting as a quality checker.

**What it checks:**
- Does the itinerary fit within 5 days?
- Does it include both Tokyo and Kyoto?
- Is the total cost within the $3,000 budget?
- Does the plan align with the "food + temples" preferences?
- Does it attempt to avoid crowded experiences?
- Is the day-to-day plan realistic from a travel-time perspective?

---

## Agent Interaction Flow

```
User Request
     |
     v
Orchestrator Agent
  |---> Destination Research Agent  ---> (places, food, attractions)
  |---> Logistics Agent             ---> (hotels, routes, day sequence)
  |---> Budget Agent                ---> (cost breakdown, alternatives)
  |
  v  (combines all outputs)
Review Agent
  |
  v
Final Itinerary --> User
```

---

## Key Constraints & Preferences (Extracted)

| Constraint      | Value               |
|-----------------|---------------------|
| Trip Duration   | 5 days              |
| Cities          | Tokyo, Kyoto        |
| Total Budget    | $3,000 USD          |
| Interests       | Food, temples       |
| Avoidances      | Crowded experiences |

---

## Design Principles

1. **Specialization** — Each agent focuses on a single domain (research, logistics, budget, review).
2. **Orchestration** — A central agent coordinates the workflow and synthesizes outputs.
3. **Parallelism** — Research, logistics, and budget agents can operate simultaneously before the review step.
4. **Validation** — A dedicated review agent ensures output quality before it reaches the user.
5. **Explainability** — The system is scoped to be understandable by non-technical stakeholders (e.g., product managers).

---

*Source: `problemstatement` — Automations & Multi-Agent Systems course material.*
