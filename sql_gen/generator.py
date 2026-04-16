"""
SQL Generation Module
Uses Google Gemini to convert a natural language query + retrieved schema
into a safe, executable SQLite SQL query.
"""

import os
import re
import google.generativeai as genai

# ── Configure Gemini ───────────────────────────────────────────────────────────

def _get_model():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "\n[✘] GEMINI_API_KEY not found.\n"
            "    Set it with:  export GEMINI_API_KEY='your_key_here'\n"
        )
    genai.configure(api_key=api_key)
    return genai.GenerativeModel("gemini-1.5-flash")


# ── Safety guard ──────────────────────────────────────────────────────────────

BLOCKED_KEYWORDS = [
    r"\bDROP\b", r"\bDELETE\b", r"\bTRUNCATE\b",
    r"\bINSERT\b", r"\bUPDATE\b", r"\bALTER\b",
    r"\bCREATE\b", r"\bEXEC\b",   r"\bEXECUTE\b",
]

def is_safe_query(sql: str) -> tuple[bool, str]:
    """Returns (is_safe, reason). Only SELECT queries are allowed."""
    sql_upper = sql.upper().strip()
    if not sql_upper.startswith("SELECT"):
        return False, "Query does not start with SELECT."
    for pattern in BLOCKED_KEYWORDS:
        if re.search(pattern, sql_upper):
            return False, f"Blocked keyword detected: {pattern}"
    return True, "OK"


# ── Core generation function ───────────────────────────────────────────────────

SYSTEM_PROMPT = """You are an expert SQL assistant for a business intelligence system.
Your job is to convert a user's natural language question into a single, correct SQLite SQL query.

Rules you MUST follow:
1. Output ONLY the raw SQL query — no explanation, no markdown, no code fences.
2. Only use SELECT statements. Never use DROP, DELETE, INSERT, UPDATE, or ALTER.
3. Use only the tables and columns provided in the schema context below.
4. For aggregations always include appropriate GROUP BY clauses.
5. Use proper SQLite syntax (e.g., strftime for date operations).
6. If joining tables, use explicit JOIN ... ON syntax.
7. End the query with a semicolon.
"""

def generate_sql(user_query: str, schema_context: str) -> dict:
    """
    Generate a SQL query from a natural language query + schema context.

    Returns a dict with keys:
        success  : bool
        sql      : str   (the generated SQL or empty string)
        safe     : bool
        reason   : str   (safety check message)
        raw      : str   (raw LLM output for debugging)
    """
    model = _get_model()

    full_prompt = f"""{SYSTEM_PROMPT}

--- DATABASE SCHEMA (use only these tables) ---
{schema_context}
---

User Question: {user_query}

SQL Query:"""

    try:
        response = model.generate_content(full_prompt)
        raw_output = response.text.strip()

        # Strip markdown code fences if model adds them anyway
        sql = re.sub(r"```(?:sql)?", "", raw_output, flags=re.IGNORECASE).replace("```", "").strip()

        safe, reason = is_safe_query(sql)

        return {
            "success": True,
            "sql":     sql if safe else "",
            "safe":    safe,
            "reason":  reason,
            "raw":     raw_output,
        }

    except Exception as e:
        return {
            "success": False,
            "sql":     "",
            "safe":    False,
            "reason":  str(e),
            "raw":     "",
        }


if __name__ == "__main__":
    # Quick standalone test (requires GEMINI_API_KEY in env)
    sample_schema = """
Table: sales
  Columns: sale_id, customer_id, product_id, quantity, total_amount, sale_date

Table: customers
  Columns: customer_id, name, region, segment, email
"""
    result = generate_sql("Show total sales amount by region", sample_schema)
    print("SQL:", result["sql"])
    print("Safe:", result["safe"])
    print("Reason:", result["reason"])
