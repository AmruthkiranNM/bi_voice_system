"""
Agentic Reasoning Loop
-----------------------
Upgrades the pipeline from a one-shot call to a genuine reasoning loop:

  1. Simple query  →  Generate SQL → Execute → (retry up to 3× on error/empty)
  2. Complex query →  Decompose into sub-queries → Run each → Combine answers

Complexity detection uses a lightweight keyword heuristic so no extra LLM call
is wasted on straightforward questions.
"""

import os
import re
import google.generativeai as genai

from rag.retriever import retrieve_relevant_schema, format_schema_for_prompt
from sql_gen.generator import generate_sql, is_safe_query
from executor.runner import execute_query, format_table

# ── Constants ─────────────────────────────────────────────────────────────────
MAX_RETRIES = 3

# Keywords that strongly suggest a compound / multi-step question
COMPLEX_PATTERNS = [
    r"\bcompare\b", r"\bvs\.?\b", r"\bversus\b",
    r"\btrend\b", r"\bover time\b", r"\bmonth.by.month\b",
    r"\bquarter\b", r"\brank\b.*\band\b", r"\bbest.*worst\b",
    r"\bhighest.*lowest\b", r"\btop.*and\b",
    r"\bunderperform\b", r"\boutperform\b",
]


def _get_model():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise EnvironmentError("GEMINI_API_KEY not set.")
    genai.configure(api_key=api_key)
    return genai.GenerativeModel("gemini-1.5-flash")


# ── Complexity check ──────────────────────────────────────────────────────────

def is_complex_query(user_query: str) -> bool:
    """Return True if the query likely needs multi-step decomposition."""
    q = user_query.lower()
    return any(re.search(p, q) for p in COMPLEX_PATTERNS)


# ── Sub-query decomposition ───────────────────────────────────────────────────

def decompose_query(user_query: str, schema_context: str) -> list[str]:
    """
    Ask Gemini to break a complex question into 2-4 simpler sub-questions.
    Returns a list of plain-English sub-questions.
    """
    model = _get_model()
    available_tables = ", ".join(re.findall(r"Table: (\w+)", schema_context))
    prompt = f"""You are a business intelligence assistant.
A user asked a complex question that requires multiple data lookups to answer fully.
Break it into 2 to 4 simpler, self-contained sub-questions that can each be answered
with a single SQL SELECT query.

Available tables: {available_tables}

Complex question: {user_query}

Output ONLY a numbered list of sub-questions, one per line, nothing else.
Example:
1. What is the total sales amount per region?
2. What is the total sales amount per region for last quarter?
"""
    try:
        response = model.generate_content(prompt)
        lines = [l.strip() for l in response.text.strip().splitlines() if l.strip()]
        sub_qs = []
        for line in lines:
            # Strip leading numbering like "1." or "1)"
            clean = re.sub(r"^\d+[\.\)]\s*", "", line).strip()
            if clean:
                sub_qs.append(clean)
        return sub_qs[:4]   # cap at 4
    except Exception:
        return [user_query]  # fallback: treat as simple


# ── Error-aware SQL fixer ─────────────────────────────────────────────────────

def fix_sql(original_query: str, bad_sql: str, error: str, schema_context: str) -> dict:
    """
    Ask Gemini to produce a corrected SQL query given the error message.
    Returns same dict shape as generate_sql().
    """
    model = _get_model()
    prompt = f"""You are an expert SQLite assistant.
The following SQL query failed with an error. Fix it so it runs correctly.

Original natural language question: {original_query}

Failed SQL:
{bad_sql}

Error:
{error}

Schema:
{schema_context}

Rules:
- Output ONLY the corrected raw SQL query.
- No markdown, no explanation.
- Only SELECT statements allowed.
- End with a semicolon.
"""
    try:
        response = model.generate_content(prompt)
        raw = response.text.strip()
        sql = re.sub(r"```(?:sql)?", "", raw, flags=re.IGNORECASE).replace("```", "").strip()
        safe, reason = is_safe_query(sql)
        return {
            "success": True,
            "sql": sql if safe else "",
            "safe": safe,
            "reason": reason,
            "raw": raw,
        }
    except Exception as e:
        return {"success": False, "sql": "", "safe": False, "reason": str(e), "raw": ""}


# ── Combine narrative ─────────────────────────────────────────────────────────

def combine_results(user_query: str, sub_results: list[dict]) -> str:
    """
    Ask Gemini to compose a single cohesive answer from multiple sub-query results.
    Returns a plain-text narrative string.
    """
    model = _get_model()

    parts = []
    for i, sr in enumerate(sub_results, 1):
        parts.append(f"Sub-question {i}: {sr['question']}")
        if sr["result"]["success"] and sr["result"]["row_count"] > 0:
            parts.append(format_table(sr["result"]))
        else:
            parts.append("(No data returned)")
        parts.append("")

    combined_data = "\n".join(parts)

    prompt = f"""You are a business intelligence analyst.
A user asked: "{user_query}"

Here are the results of multiple sub-queries that together answer this question:

{combined_data}

Write a clear, concise combined answer in 3–6 sentences. Highlight key numbers and comparisons.
"""
    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return f"(Could not combine results: {e})"


# ── Main agent entry point ────────────────────────────────────────────────────

def run_agent(user_query: str) -> dict:
    """
    Full agentic pipeline for a single user question.

    Returns:
        {
          "mode":       "simple" | "complex",
          "attempts":   int,
          "sql":        str  (last generated SQL, or "" for complex),
          "result":     dict | None  (execute_query result, or None for complex),
          "narrative":  str  (combined narrative for complex queries),
          "sub_results": list  (for complex mode),
          "success":    bool,
          "error":      str,
        }
    """
    # ── Step 1: Retrieve schema ───────────────────────────────────────────────
    schema_subset  = retrieve_relevant_schema(user_query, top_k=3)
    schema_context = format_schema_for_prompt(schema_subset)

    response_base = {
        "schema_tables": list(schema_subset.keys()),
        "schema_context": schema_context,
    }

    # ── Step 2: Complexity check ──────────────────────────────────────────────
    if is_complex_query(user_query):
        return _run_complex(user_query, schema_context, schema_subset, response_base)
    else:
        return _run_simple(user_query, schema_context, schema_subset, response_base)


# ── Simple mode: generate → execute → retry ───────────────────────────────────

def _run_simple(user_query, schema_context, schema_subset, base):
    current_sql = None
    last_error  = None

    for attempt in range(1, MAX_RETRIES + 1):
        # Generate (or fix) SQL
        if attempt == 1:
            gen = generate_sql(user_query, schema_context)
        else:
            gen = fix_sql(user_query, current_sql, last_error, schema_context)

        if not gen["success"]:
            last_error = gen["reason"]
            continue

        if not gen["safe"]:
            return {**base,
                    "mode": "simple", "attempts": attempt,
                    "sql": gen["raw"], "result": None,
                    "narrative": "", "sub_results": [],
                    "success": False,
                    "error": f"Unsafe SQL blocked: {gen['reason']}"}

        current_sql = gen["sql"]
        result      = execute_query(current_sql)

        if result["success"] and result["row_count"] > 0:
            return {**base,
                    "mode": "simple", "attempts": attempt,
                    "sql": current_sql, "result": result,
                    "narrative": "", "sub_results": [],
                    "success": True, "error": ""}

        if not result["success"]:
            last_error = result["error"]
        else:
            # SQL ran but returned 0 rows — try rephrasing once more
            last_error = "Query returned no rows. The data may not match the filter applied."

    # All retries exhausted
    return {**base,
            "mode": "simple", "attempts": MAX_RETRIES,
            "sql": current_sql or "",
            "result": execute_query(current_sql) if current_sql else None,
            "narrative": "", "sub_results": [],
            "success": False,
            "error": last_error or "Max retries reached with no results."}


# ── Complex mode: decompose → run each sub-query → combine ────────────────────

def _run_complex(user_query, schema_context, schema_subset, base):
    sub_questions = decompose_query(user_query, schema_context)
    sub_results   = []

    for sq in sub_questions:
        sq_schema   = format_schema_for_prompt(retrieve_relevant_schema(sq, top_k=3))
        sq_gen      = generate_sql(sq, sq_schema)

        if sq_gen["success"] and sq_gen["safe"]:
            sq_result = execute_query(sq_gen["sql"])
        else:
            sq_result = {"success": False, "columns": [], "rows": [],
                         "row_count": 0, "error": sq_gen.get("reason", "unknown")}

        sub_results.append({
            "question": sq,
            "sql":      sq_gen.get("sql", ""),
            "result":   sq_result,
        })

    narrative = combine_results(user_query, sub_results)

    return {**base,
            "mode": "complex", "attempts": 1,
            "sql": "", "result": None,
            "narrative": narrative,
            "sub_results": sub_results,
            "success": True, "error": ""}
