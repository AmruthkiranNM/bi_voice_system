"""
Evaluation Framework
---------------------
Runs a benchmark of 25 natural-language queries against the system
and measures Text-to-SQL accuracy WITH and WITHOUT the RAG schema
retrieval layer.

Accuracy definition (for a project-level evaluation):
  A query is counted as "correct" if the generated SQL executes without
  error AND returns at least one row. This is a standard execution-accuracy
  metric used in Text-to-SQL research (e.g., Spider benchmark).

Difficulty tiers
----------------
  EASY   (5)  — single table, simple aggregation
  MEDIUM (15) — multi-table joins, filters, date operations
  HARD   (5)  — complex joins, ranking, comparison across categories

Usage
-----
  python -m evaluation.evaluate
  OR type  eval  inside the interactive terminal (app.py).
"""

import time
from sql_gen.generator import generate_sql, is_safe_query
from executor.runner import execute_query
from rag.retriever import retrieve_relevant_schema, format_schema_for_prompt, SCHEMA

# ── Benchmark queries ─────────────────────────────────────────────────────────

BENCHMARK = [
    # ── EASY ──────────────────────────────────────────────────────────────────
    {
        "difficulty": "EASY",
        "query": "How many customers are there in total?",
        "expected_tables": ["customers"],
    },
    {
        "difficulty": "EASY",
        "query": "List all product categories.",
        "expected_tables": ["products"],
    },
    {
        "difficulty": "EASY",
        "query": "What is the total number of sales transactions?",
        "expected_tables": ["sales"],
    },
    {
        "difficulty": "EASY",
        "query": "What is the current stock level in the Bangalore warehouse?",
        "expected_tables": ["inventory"],
    },
    {
        "difficulty": "EASY",
        "query": "Show all customers from the South region.",
        "expected_tables": ["customers"],
    },

    # ── MEDIUM ────────────────────────────────────────────────────────────────
    {
        "difficulty": "MEDIUM",
        "query": "Show total sales amount by region.",
        "expected_tables": ["sales", "customers"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "Which product category has the highest total revenue?",
        "expected_tables": ["sales", "products"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "List the top 5 customers by total purchase amount.",
        "expected_tables": ["sales", "customers"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "How many sales were made in January 2025?",
        "expected_tables": ["sales"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "Show average unit price by product category.",
        "expected_tables": ["products"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "What is the total revenue from Electronics products?",
        "expected_tables": ["sales", "products"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "Which warehouse has the highest total stock quantity?",
        "expected_tables": ["inventory"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "Show total sales by month in 2025.",
        "expected_tables": ["sales"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "List customers who made purchases above 50000 rupees.",
        "expected_tables": ["sales", "customers"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "What is the total quantity sold for each product?",
        "expected_tables": ["sales", "products"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "Show sales amount by customer segment.",
        "expected_tables": ["sales", "customers"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "Which products have stock below 50 units?",
        "expected_tables": ["inventory", "products"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "Show total sales for Wholesale customers.",
        "expected_tables": ["sales", "customers"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "What is the average sale amount per transaction?",
        "expected_tables": ["sales"],
    },
    {
        "difficulty": "MEDIUM",
        "query": "List products with unit price above 10000 rupees.",
        "expected_tables": ["products"],
    },

    # ── HARD ──────────────────────────────────────────────────────────────────
    {
        "difficulty": "HARD",
        "query": "Show total revenue per product category per region.",
        "expected_tables": ["sales", "products", "customers"],
    },
    {
        "difficulty": "HARD",
        "query": "Which customer has the highest number of distinct products purchased?",
        "expected_tables": ["sales", "customers"],
    },
    {
        "difficulty": "HARD",
        "query": "Rank product categories by revenue in February 2025.",
        "expected_tables": ["sales", "products"],
    },
    {
        "difficulty": "HARD",
        "query": "Show month-wise revenue trend for the Electronics category.",
        "expected_tables": ["sales", "products"],
    },
    {
        "difficulty": "HARD",
        "query": "For each warehouse, show the product with the highest stock quantity.",
        "expected_tables": ["inventory", "products"],
    },
]

# ── Full schema (no RAG) ──────────────────────────────────────────────────────
FULL_SCHEMA_CONTEXT = format_schema_for_prompt(SCHEMA)

# ── Colours ───────────────────────────────────────────────────────────────────
CYAN   = "\033[96m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
BOLD   = "\033[1m"
RESET  = "\033[0m"
DIM    = "\033[2m"


def _run_one(query: str, schema_context: str, label: str) -> dict:
    """Generate SQL and execute it. Return result dict."""
    gen = generate_sql(query, schema_context)
    if not gen["success"] or not gen["safe"]:
        return {"correct": False, "sql": gen.get("sql", ""), "error": gen.get("reason", "")}

    result = execute_query(gen["sql"])
    correct = result["success"] and result["row_count"] > 0
    return {
        "correct": correct,
        "sql":     gen["sql"],
        "error":   result.get("error", "") if not result["success"] else "",
    }


def run_evaluation(verbose: bool = True) -> dict:
    """
    Run the full benchmark.

    Returns a dict with:
        with_rag_accuracy    : float (0–1)
        without_rag_accuracy : float (0–1)
        results              : list of per-query result dicts
    """
    total       = len(BENCHMARK)
    rag_correct = 0
    no_rag_correct = 0
    results     = []

    if verbose:
        print(f"\n{BOLD}{CYAN}{'═' * 62}{RESET}")
        print(f"{BOLD}{CYAN}  Evaluation Benchmark  —  {total} queries{RESET}")
        print(f"{CYAN}{'═' * 62}{RESET}")
        print(f"  {'#':<3} {'Diff':<8} {'NoRAG':>6} {'RAG':>6}  Query")
        print(f"  {'-'*3} {'-'*8} {'-'*6} {'-'*6}  {'-'*35}")

    for idx, item in enumerate(BENCHMARK, 1):
        query      = item["query"]
        difficulty = item["difficulty"]

        # ── WITHOUT RAG: use the full schema always ───────────────────────────
        no_rag_res = _run_one(query, FULL_SCHEMA_CONTEXT, "NO-RAG")
        time.sleep(0.4)  # avoid rate-limit on Gemini free tier

        # ── WITH RAG: retrieve only relevant tables ───────────────────────────
        subset     = retrieve_relevant_schema(query, top_k=3)
        rag_ctx    = format_schema_for_prompt(subset)
        rag_res    = _run_one(query, rag_ctx, "RAG")
        time.sleep(0.4)

        if no_rag_res["correct"]:
            no_rag_correct += 1
        if rag_res["correct"]:
            rag_correct += 1

        results.append({
            "query":      query,
            "difficulty": difficulty,
            "no_rag":     no_rag_res,
            "rag":        rag_res,
        })

        if verbose:
            nr_icon = f"{GREEN}✔{RESET}" if no_rag_res["correct"] else f"{RED}✘{RESET}"
            rg_icon = f"{GREEN}✔{RESET}" if rag_res["correct"]    else f"{RED}✘{RESET}"
            short_q = query[:45] + ("…" if len(query) > 45 else "")
            diff_col = {"EASY": GREEN, "MEDIUM": YELLOW, "HARD": RED}.get(difficulty, RESET)
            print(f"  {idx:<3} {diff_col}{difficulty:<8}{RESET}   {nr_icon}      {rg_icon}   {DIM}{short_q}{RESET}")

    rag_acc    = rag_correct    / total
    no_rag_acc = no_rag_correct / total

    if verbose:
        _print_summary(rag_acc, no_rag_acc, rag_correct, no_rag_correct, total, results)

    return {
        "with_rag_accuracy":    rag_acc,
        "without_rag_accuracy": no_rag_acc,
        "results":              results,
    }


def _print_summary(rag_acc, no_rag_acc, rag_c, no_rag_c, total, results):
    improvement = rag_acc - no_rag_acc
    impr_str    = f"+{improvement*100:.1f}%" if improvement >= 0 else f"{improvement*100:.1f}%"
    impr_col    = GREEN if improvement >= 0 else RED

    print(f"\n{CYAN}{'═' * 62}{RESET}")
    print(f"{BOLD}  Results Summary{RESET}")
    print(f"{CYAN}{'─' * 62}{RESET}")
    print(f"  {'Metric':<35} {'NoRAG':>8} {'RAG':>8}")
    print(f"  {'-'*35} {'-'*8} {'-'*8}")
    print(f"  {'Correct queries':<35} {no_rag_c:>8} {rag_c:>8}")
    print(f"  {'Total queries':<35} {total:>8} {total:>8}")
    print(f"  {'Accuracy':<35} {no_rag_acc*100:>7.1f}% {rag_acc*100:>7.1f}%")
    print(f"  {'RAG improvement':<35} {impr_col}{impr_str:>17}{RESET}")
    print(f"{CYAN}{'─' * 62}{RESET}")

    # Per-difficulty breakdown
    for diff in ["EASY", "MEDIUM", "HARD"]:
        subset  = [r for r in results if r["difficulty"] == diff]
        nr_c    = sum(1 for r in subset if r["no_rag"]["correct"])
        rg_c    = sum(1 for r in subset if r["rag"]["correct"])
        n       = len(subset)
        d_col   = {"EASY": GREEN, "MEDIUM": YELLOW, "HARD": RED}.get(diff, RESET)
        print(f"  {d_col}{diff:<35}{RESET} {nr_c}/{n}     {rg_c}/{n}")

    print(f"{CYAN}{'═' * 62}{RESET}\n")


if __name__ == "__main__":
    run_evaluation(verbose=True)
