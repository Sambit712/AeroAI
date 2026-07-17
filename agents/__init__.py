"""agents/ — AI agent modules for the Travel Planner Multi-Agent System.

Agents:
    orchestrator         — Parses request, coordinates all agents, synthesizes itinerary
    destination_research — Recommends places, food, and neighborhoods (Groq)
    logistics            — Plans accommodation, transport, daily schedule (Groq)
    budget               — Produces cost breakdown and budget validation (Groq)
    review               — Validates the final itinerary against all constraints (Gemini)
"""
