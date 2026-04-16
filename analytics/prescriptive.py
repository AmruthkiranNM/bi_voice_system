"""
Prescriptive Analytics Module
-------------------------------
After a query returns results, this module asks Gemini to:
  1. Summarise the key insight from the data (descriptive)
  2. Identify what looks good / bad (diagnostic)
  3. Produce an actionable business recommendation (prescriptive)
  4. Assign a severity level: INFO | WARNING | CRITICAL
  5. Indicate a trend direction: UP | DOWN | STABLE | MIXED

The output is a structured dict, displayed in the terminal with colour coding.
"""

import os
import re
import json
import google.generativeai as genai
from executor.runner import format_table


def _get_model():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise EnvironmentError("GEMINI_API_KEY not set.")
    genai.configure(api_key=api_key)
    return genai.GenerativeModel("gemini-1.5-flash")


ANALYSIS_PROMPT = """You are a senior business intelligence analyst.
A user asked: "{user_query}"

The SQL query returned the following data:
{data_table}

Provide a structured business analysis in STRICT JSON format with exactly these keys:
{{
  "insight":        "One sentence summarising the most important finding with specific numbers.",
  "recommendation": "One concrete, actionable business recommendation based on the data.",
  "severity":       "INFO" | "WARNING" | "CRITICAL",
  "trend":          "UP" | "DOWN" | "STABLE" | "MIXED"
}}

Severity rules:
- INFO: data looks healthy, no action urgently needed
- WARNING: a moderate issue worth attention in the near term
- CRITICAL: a serious problem requiring immediate action

Output ONLY valid JSON. No markdown, no explanation outside the JSON.
"""


def generate_insights(user_query: str, result: dict) -> dict:
    """
    Generate prescriptive analytics for a query result.

    Parameters
    ----------
    user_query : str
        The original natural-language question.
    result : dict
        The dict returned by executor.runner.execute_query().

    Returns
    -------
    dict with keys: insight, recommendation, severity, trend, success, error
    """
    default_fail = {
        "insight": "", "recommendation": "",
        "severity": "INFO", "trend": "STABLE",
        "success": False, "error": ""
    }

    if not result.get("success") or result.get("row_count", 0) == 0:
        default_fail["error"] = "No data to analyse."
        return default_fail

    data_table = format_table(result, max_rows=15)

    try:
        model  = _get_model()
        prompt = ANALYSIS_PROMPT.format(
            user_query=user_query,
            data_table=data_table,
        )
        response   = model.generate_content(prompt)
        raw        = response.text.strip()

        # Strip any accidental markdown code fences
        clean = re.sub(r"```(?:json)?", "", raw, flags=re.IGNORECASE).replace("```", "").strip()
        parsed = json.loads(clean)

        return {
            "insight":        parsed.get("insight", ""),
            "recommendation": parsed.get("recommendation", ""),
            "severity":       parsed.get("severity", "INFO").upper(),
            "trend":          parsed.get("trend", "STABLE").upper(),
            "success":        True,
            "error":          "",
        }

    except json.JSONDecodeError as e:
        return {**default_fail, "error": f"JSON parse error: {e}", "success": False}
    except Exception as e:
        return {**default_fail, "error": str(e), "success": False}


# ── Terminal rendering ────────────────────────────────────────────────────────

SEVERITY_COLOUR = {
    "INFO":     "\033[92m",   # green
    "WARNING":  "\033[93m",   # yellow
    "CRITICAL": "\033[91m",   # red
}

TREND_ICON = {
    "UP":     "📈",
    "DOWN":   "📉",
    "STABLE": "➡️ ",
    "MIXED":  "↕️ ",
}

BOLD  = "\033[1m"
CYAN  = "\033[96m"
RESET = "\033[0m"


def render_insights(analytics: dict):
    """Pretty-print the analytics block to the terminal."""
    if not analytics.get("success"):
        return  # silently skip — don't pollute output on LLM failure

    sev   = analytics.get("severity", "INFO")
    trend = analytics.get("trend", "STABLE")
    col   = SEVERITY_COLOUR.get(sev, "\033[92m")
    icon  = TREND_ICON.get(trend, "")

    print(f"\n{CYAN}{'─' * 58}{RESET}")
    print(f"{BOLD}💡 Business Insight{RESET}  {icon} {col}[{sev}]{RESET}")
    print(f"{CYAN}{'─' * 58}{RESET}")
    print(f"  {BOLD}Finding:{RESET}        {analytics['insight']}")
    print(f"  {BOLD}Recommendation:{RESET} {analytics['recommendation']}")
    print(f"{CYAN}{'─' * 58}{RESET}")
