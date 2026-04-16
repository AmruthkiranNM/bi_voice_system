"""
BI Voice System — Terminal App (25% Milestone)
-----------------------------------------------
Text → RAG Schema Retrieval → SQL Generation (Gemini) → Execution → Results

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
from database.create_db   import create_database, DB_PATH as DB_FILE
from rag.retriever        import retrieve_relevant_schema, format_schema_for_prompt, build_index
from sql_gen.generator    import generate_sql
from executor.runner      import execute_query, format_table

# ── Colours (terminal) ────────────────────────────────────────────────────────
CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

BANNER = f"""
{BOLD}{CYAN}╔══════════════════════════════════════════════════════════╗
║    Agentic AI-Based Business Intelligence System         ║
║    Text → RAG → SQL → Results          [25% Milestone]   ║
╚══════════════════════════════════════════════════════════╝{RESET}

{YELLOW}Available tables:{RESET}  customers · products · sales · inventory

{YELLOW}Sample queries you can try:{RESET}
  • Show total sales amount by region
  • Which product category has the highest revenue?
  • List top 5 customers by total purchase amount
  • What is the current stock in each warehouse?
  • How many sales were made in January 2025?
  • Show average unit price by product category

Type {BOLD}exit{RESET} or {BOLD}quit{RESET} to stop.
Type {BOLD}schema{RESET} to view all table schemas.
{CYAN}──────────────────────────────────────────────────────────{RESET}
"""


def print_step(step: str, msg: str):
    print(f"\n{BOLD}{CYAN}[{step}]{RESET} {msg}")


def show_full_schema():
    from rag.retriever import SCHEMA, format_schema_for_prompt
    print(f"\n{BOLD}Full Database Schema:{RESET}")
    print(format_schema_for_prompt(SCHEMA))


def run_pipeline(user_query: str):
    """Full pipeline: query → schema retrieval → SQL gen → execution → display."""

    # ── Step 1: RAG — retrieve relevant schema ────────────────────────────────
    print_step("1/3", f"Retrieving relevant schema for: '{user_query}'")
    schema_subset  = retrieve_relevant_schema(user_query, top_k=3)
    schema_context = format_schema_for_prompt(schema_subset)

    tables_found = list(schema_subset.keys())
    print(f"      {GREEN}Retrieved tables:{RESET} {', '.join(tables_found)}")

    # ── Step 2: Gemini — generate SQL ─────────────────────────────────────────
    print_step("2/3", "Generating SQL query using Gemini...")
    gen_result = generate_sql(user_query, schema_context)

    if not gen_result["success"]:
        print(f"      {RED}[✘] Gemini error:{RESET} {gen_result['reason']}")
        return

    if not gen_result["safe"]:
        print(f"      {RED}[✘] Unsafe query blocked:{RESET} {gen_result['reason']}")
        print(f"      Raw output: {gen_result['raw']}")
        return

    sql = gen_result["sql"]
    print(f"      {GREEN}Generated SQL:{RESET}\n")
    print(f"      {YELLOW}{sql}{RESET}")

    # ── Step 3: Execute SQL ───────────────────────────────────────────────────
    print_step("3/3", "Executing query on database...")
    result = execute_query(sql)

    if not result["success"]:
        print(f"      {RED}[✘] Execution error:{RESET} {result['error']}")

        # Helpful hint for common errors
        if "no such column" in result["error"] or "no such table" in result["error"]:
            print(f"\n      {YELLOW}[Hint]{RESET} The LLM used an incorrect column/table name.")
            print(f"             Try rephrasing your question more specifically.")
        return

    print(f"\n{BOLD}{GREEN}Results ({result['row_count']} rows):{RESET}\n")
    print(format_table(result))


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
        print(f"    Run:  {BOLD}export GEMINI_API_KEY='your_key_here'{RESET}\n")
        sys.exit(1)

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
        else:
            run_pipeline(user_input)

        print(f"\n{CYAN}──────────────────────────────────────────────────────────{RESET}")


if __name__ == "__main__":
    main()
