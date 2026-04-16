"""
BI Voice System — Enhanced Terminal App (50% Milestone)
---------------------------------------------------------
Text → Memory → Agent (RAG + Retry + Decompose) → Results
                                    ↓
               Prescriptive Analytics (Insight + Recommendation)

New commands:
  eval    — run the 25-query benchmark and print accuracy table
  memory  — show last N conversation turns
  clear   — clear conversation memory
  schema  — view full database schema
  exit    — quit

Usage:
    python app.py
"""

import os
import sys

# ── Dependency check ──────────────────────────────────────────────────────────
def check_dependencies():
    missing = []
    for pkg in ["google.generativeai", "sentence_transformers", "faiss", "numpy"]:
        try:
            __import__(pkg.replace("-", "_"))
        except ImportError:
            missing.append(pkg)
    if missing:
        print("\n[✘] Missing packages. Run:\n")
        print("    pip install -r requirements.txt\n")
        sys.exit(1)

check_dependencies()

# ── Imports ───────────────────────────────────────────────────────────────────
from database.create_db      import create_database, DB_PATH as DB_FILE
from rag.retriever           import build_index
from agent.agent             import run_agent
from analytics.prescriptive  import generate_insights, render_insights
from memory.conversation     import ConversationMemory
from executor.runner         import format_table

# ── Colours ───────────────────────────────────────────────────────────────────
CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
RESET  = "\033[0m"

BANNER = f"""
{BOLD}{CYAN}╔══════════════════════════════════════════════════════════╗
║    Agentic AI-Based Business Intelligence System         ║
║    Text → Agent → RAG → SQL → Insights  [50% Milestone] ║
╚══════════════════════════════════════════════════════════╝{RESET}

{YELLOW}Available tables:{RESET}  customers · products · sales · inventory

{YELLOW}Sample queries:{RESET}
  • Show total sales amount by region
  • Which product category has the highest revenue?
  • List top 5 customers by total purchase amount
  • Compare Electronics vs Clothing revenue
  • Which region is underperforming?

{YELLOW}Commands:{RESET}
  {BOLD}schema{RESET}  — view database schema
  {BOLD}memory{RESET}  — view conversation history
  {BOLD}clear{RESET}   — clear conversation memory
  {BOLD}eval{RESET}    — run 25-query benchmark (takes ~3 minutes)
  {BOLD}exit{RESET}    — quit
{CYAN}──────────────────────────────────────────────────────────{RESET}
"""


def print_step(step: str, msg: str):
    print(f"\n{BOLD}{CYAN}[{step}]{RESET} {msg}")


def show_full_schema():
    from rag.retriever import SCHEMA, format_schema_for_prompt
    print(f"\n{BOLD}Full Database Schema:{RESET}")
    print(format_schema_for_prompt(SCHEMA))


def run_pipeline(user_query: str, memory: ConversationMemory):
    """Full agentic pipeline: memory resolution → agent → analytics → display."""

    # ── Step 0: Resolve follow-up via memory ──────────────────────────────────
    resolved_query = memory.resolve_followup(user_query)
    if resolved_query != user_query:
        print(f"  {DIM}[Memory] Resolved: \"{resolved_query}\"{RESET}")

    # ── Step 1–3: Run agent (RAG + SQL gen + retry/decompose) ─────────────────
    print_step("Agent", f"Processing: '{resolved_query}'")
    agent_out = run_agent(resolved_query)

    mode = agent_out.get("mode", "simple")
    tables = agent_out.get("schema_tables", [])
    print(f"      {GREEN}Mode:{RESET} {mode}   "
          f"{GREEN}Tables used:{RESET} {', '.join(tables)}   "
          f"{GREEN}Attempts:{RESET} {agent_out.get('attempts', 1)}")

    # ── Display results ───────────────────────────────────────────────────────
    if mode == "complex":
        # Show sub-query tables + combined narrative
        print(f"\n{BOLD}Sub-query Results:{RESET}")
        for i, sr in enumerate(agent_out.get("sub_results", []), 1):
            print(f"\n  {CYAN}Sub-query {i}:{RESET} {sr['question']}")
            if sr["result"]["success"] and sr["result"]["row_count"] > 0:
                print(format_table(sr["result"]))
            else:
                print(f"  {YELLOW}(No results){RESET}")

        narrative = agent_out.get("narrative", "")
        if narrative:
            print(f"\n{BOLD}{GREEN}Combined Answer:{RESET}")
            print(f"  {narrative}")

        result_for_memory = narrative
        result_for_analytics = None   # complex mode — analytics on first sub-result

        # Try prescriptive on first successful sub-result
        for sr in agent_out.get("sub_results", []):
            if sr["result"]["success"] and sr["result"]["row_count"] > 0:
                result_for_analytics = sr["result"]
                break

    else:
        # Simple mode
        result = agent_out.get("result")

        if not agent_out.get("success") or result is None:
            print(f"\n  {RED}[✘] {agent_out.get('error', 'No result returned.')}{RESET}")
            if agent_out.get("sql"):
                print(f"  {DIM}Last SQL: {agent_out['sql']}{RESET}")
            memory.add_turn(user_query, "(failed)")
            return

        print(f"\n{BOLD}{GREEN}Results ({result['row_count']} rows):{RESET}\n")
        print(format_table(result))
        result_for_memory    = format_table(result, max_rows=3)
        result_for_analytics = result

    # ── Step 4: Prescriptive analytics ───────────────────────────────────────
    if result_for_analytics:
        analytics = generate_insights(resolved_query, result_for_analytics)
        render_insights(analytics)

    # ── Update memory ─────────────────────────────────────────────────────────
    memory.add_turn(
        user_query,
        result_for_memory[:200] if isinstance(result_for_memory, str) else "(results)"
    )


def main():
    # ── Setup ──────────────────────────────────────────────────────────────────
    if not os.path.exists(DB_FILE):
        print(f"{YELLOW}[i] Database not found. Creating...{RESET}")
        create_database()

    print(f"{YELLOW}[i] Building RAG schema index...{RESET}")
    build_index()

    # ── Check API key ──────────────────────────────────────────────────────────
    if not os.environ.get("GEMINI_API_KEY"):
        print(f"\n{RED}[✘] GEMINI_API_KEY environment variable not set.{RESET}")
        print(f"    Run:  {BOLD}$env:GEMINI_API_KEY='your_key_here'{RESET}  (PowerShell)\n")
        sys.exit(1)

    memory = ConversationMemory()
    print(BANNER)

    # ── Main loop ──────────────────────────────────────────────────────────────
    while True:
        try:
            user_input = input(f"\n{BOLD}Your query:{RESET} ").strip()
        except (KeyboardInterrupt, EOFError):
            print(f"\n{CYAN}Goodbye!{RESET}")
            break

        if not user_input:
            continue

        cmd = user_input.lower()

        if cmd in ("exit", "quit", "q"):
            print(f"{CYAN}Goodbye!{RESET}")
            break

        elif cmd == "schema":
            show_full_schema()

        elif cmd == "memory":
            print(f"\n{BOLD}Conversation History:{RESET}")
            print(memory.summary_for_display())

        elif cmd == "clear":
            memory.clear()
            print(f"  {GREEN}[✔] Conversation memory cleared.{RESET}")

        elif cmd == "eval":
            from evaluation.evaluate import run_evaluation
            print(f"\n{YELLOW}[i] Starting 25-query benchmark. This takes ~3 minutes...{RESET}")
            run_evaluation(verbose=True)

        else:
            run_pipeline(user_input, memory)

        print(f"\n{CYAN}──────────────────────────────────────────────────────────{RESET}")


if __name__ == "__main__":
    main()
