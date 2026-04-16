"""
Multi-turn Conversation Memory
--------------------------------
Stores the last N conversation turns so follow-up questions like
"Now filter that for Electronics" or "Show the same for last month"
can be resolved into a self-contained question before being sent to
the agent.

Architecture
------------
  ConversationMemory
    └─ add_turn(user_query, result_summary)
    └─ resolve_followup(new_query) → enriched_query (str)
    └─ clear()
    └─ history  (list of Turn dicts)

Resolution uses Gemini with the last N turns as chat context to rewrite
ambiguous pronouns and references into a fully self-contained question.
If the new query is already self-contained, Gemini returns it unchanged.
"""

import os
import re
from dataclasses import dataclass, field
from typing import Optional
import google.generativeai as genai


MAX_HISTORY = 6  # keep last 6 turns (3 user + 3 system summaries)

# Follow-up signal words — if none are present we skip the LLM rewrite call
FOLLOWUP_SIGNALS = [
    r"\bthat\b", r"\bthose\b", r"\bthis\b", r"\bsame\b",
    r"\bprevious\b", r"\bit\b", r"\bthem\b", r"\babove\b",
    r"\bfilter\b", r"\bbreak.?down\b", r"\bmore detail\b",
    r"\bnow\b", r"\binstead\b", r"\bbut only\b", r"\bjust\b",
]


@dataclass
class Turn:
    role: str          # "user" | "assistant"
    content: str


@dataclass
class ConversationMemory:
    turns: list = field(default_factory=list)

    # ── public API ────────────────────────────────────────────────────────────

    def add_turn(self, user_query: str, result_summary: str):
        """Record one user question and a brief summary of what was returned."""
        self.turns.append(Turn(role="user",      content=user_query))
        self.turns.append(Turn(role="assistant", content=result_summary))
        # Trim to MAX_HISTORY turns (pairs)
        if len(self.turns) > MAX_HISTORY * 2:
            self.turns = self.turns[-(MAX_HISTORY * 2):]

    def resolve_followup(self, new_query: str) -> str:
        """
        If new_query looks like a follow-up, rewrite it to be self-contained
        using conversation history. Otherwise return it unchanged.
        """
        if not self.turns:
            return new_query
        if not self._is_followup(new_query):
            return new_query
        return self._rewrite(new_query)

    def clear(self):
        self.turns.clear()

    @property
    def history(self) -> list:
        return self.turns

    def summary_for_display(self) -> str:
        """Return a short human-readable history for debugging."""
        lines = []
        for t in self.turns:
            prefix = "You" if t.role == "user" else "System"
            lines.append(f"  [{prefix}] {t.content[:80]}{'…' if len(t.content)>80 else ''}")
        return "\n".join(lines) if lines else "  (no history yet)"

    # ── internals ─────────────────────────────────────────────────────────────

    def _is_followup(self, query: str) -> bool:
        q = query.lower()
        return any(re.search(p, q) for p in FOLLOWUP_SIGNALS)

    def _build_context(self) -> str:
        parts = []
        for t in self.turns[-6:]:   # last 3 pairs max
            label = "User" if t.role == "user" else "Assistant"
            parts.append(f"{label}: {t.content}")
        return "\n".join(parts)

    def _rewrite(self, new_query: str) -> str:
        """Ask Gemini to produce a self-contained version of new_query."""
        try:
            api_key = os.environ.get("GEMINI_API_KEY")
            if not api_key:
                return new_query
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")

            context = self._build_context()
            prompt  = f"""You are a query resolution assistant for a business intelligence system.

Given the conversation history below and a new user question, rewrite the new question
so it is fully self-contained and unambiguous — resolve all pronouns, references like
"that", "those", "same", "previous result", etc., by substituting the actual subject
from the conversation history.

If the new question is already self-contained, return it EXACTLY as-is.
Output ONLY the rewritten question. No explanation.

Conversation history:
{context}

New question: {new_query}

Rewritten question:"""

            response = model.generate_content(prompt)
            rewritten = response.text.strip()

            # Guard: if Gemini returns something very long or multi-line, fall back
            if len(rewritten) > 300 or "\n" in rewritten:
                return new_query

            return rewritten

        except Exception:
            return new_query   # fail gracefully — don't break the pipeline
