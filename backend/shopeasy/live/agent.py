"""Gemini Live agent. Placeholder until Sara is built in Phase 5 (no tools yet)."""

from __future__ import annotations

from google.adk.agents import Agent

from shopeasy.config import settings


def create_live_agent(model: str | None = None) -> Agent:
    return Agent(
        name="sara",
        model=model or settings.live_model,
        description="ShopEasy voice front desk (placeholder).",
        instruction=(
            "You are Sara from ShopEasy. Keep answers to one or two short spoken sentences. "
            "You cannot look up orders or shop data yet; say so politely if asked."
        ),
    )
