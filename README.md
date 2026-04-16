# Agentic AI-Based Voice System for Business Intelligence
## 50% Milestone — Text → Agent → RAG → SQL → Insights

**Team:** Amruth Kiran N M | Anush N | Ashish Y G | Delwin Moras  
**Guide:** Dr. Priya Kamath | St. Joseph Engineering College, Mangaluru

---

## What This Milestone Demonstrates

| Component | Status |
|-----------|--------|
| Sample Business Database (SQLite) | ✅ |
| RAG — Schema Embedding + Retrieval (FAISS) | ✅ |
| SQL Generation using Gemini LLM | ✅ |
| SQL Safety Validation (blocks DROP/DELETE etc.) | ✅ |
| **Agentic Reasoning Loop (retry + decompose)** | ✅ |
| **Prescriptive Analytics (insight + recommendation)** | ✅ |
| **Multi-turn Conversation Memory** | ✅ |
| **Evaluation Benchmark (25 queries, RAG vs No-RAG)** | ✅ |

---

## Project Structure

```
bi_voice_system/
├── app.py                        ← Main entry point (enhanced)
├── requirements.txt
├── database/
│   └── create_db.py              ← SQLite DB with sample data
├── rag/
│   └── retriever.py              ← Schema embeddings + FAISS retrieval
├── sql_gen/
│   └── generator.py              ← Gemini SQL generation + safety guard
├── executor/
│   └── runner.py                 ← SQL execution + result formatting
├── agent/
│   └── agent.py                  ← Agentic loop (retry + decompose + combine)
├── analytics/
│   └── prescriptive.py           ← Insight + recommendation engine
├── memory/
│   └── conversation.py           ← Multi-turn conversation context
└── evaluation/
    └── evaluate.py               ← 25-query benchmark (RAG vs No-RAG)
```

---

## Setup Instructions

### 1. Install dependencies
```powershell
pip install -r requirements.txt
```

### 2. Set your Gemini API key (PowerShell)
```powershell
$env:GEMINI_API_KEY="your_gemini_api_key_here"
```
Get a free key at: https://aistudio.google.com/app/apikey

### 3. Run the system
```powershell
python app.py
```

---

## New Architecture — Agentic Pipeline

```
User types a query
       ↓
[Memory] Resolve follow-up references ("that", "same", "previous")
       ↓
[Agent] Detect complexity:
   ├── Simple query  → Generate SQL → Execute
   │                    ↓ (if error or 0 rows)
   │                 Analyse error → Fix SQL → Retry (up to 3×)
   │
   └── Complex query → Decompose into 2–4 sub-questions
                       → Run each as a simple query
                       → Combine answers into a narrative
       ↓
[Analytics] Read results → Generate:
   - 📊 Key insight (with specific numbers)
   - ⚡ Business recommendation
   - Severity: INFO | WARNING | CRITICAL
   - Trend: UP | DOWN | STABLE | MIXED
```

---

## Terminal Commands

| Command  | Action |
|----------|--------|
| *(any question)* | Run the full agentic pipeline |
| `schema` | View all table schemas |
| `memory` | View conversation history |
| `clear`  | Reset conversation memory |
| `eval`   | Run 25-query benchmark (~3 min) |
| `exit`   | Quit |

---

## Sample Interaction

```
Your query: Show total sales by region

[Agent] Processing: 'Show total sales by region'
        Mode: simple   Tables used: sales, customers   Attempts: 1

Results (4 rows):

+--------+--------------+
| region | total        |
+--------+--------------+
| East   |  11500.00    |
| North  | 301000.00    |
| South  | 158100.00    |
| West   |  10600.00    |
+--------+--------------+

──────────────────────────────────────────────────
💡 Business Insight  📉 [WARNING]
──────────────────────────────────────────────────
  Finding:        North region dominates with ₹3,01,000 (62% of revenue).
  Recommendation: East and West regions are critically underperforming.
                  Review sales rep allocation and regional marketing spend.
──────────────────────────────────────────────────

Your query: Now show that for only Electronics

[Memory] Resolved: "Show total sales by region for Electronics products"
[Agent] Processing: 'Show total sales by region for Electronics products'
        Mode: simple   Tables used: sales, customers, products   Attempts: 1
...
```

---

## Evaluation Framework

Run `eval` in the terminal or directly:
```powershell
python -m evaluation.evaluate
```

Output:
```
══════════════════════════════════════════════════════════════
  Evaluation Benchmark  —  25 queries
══════════════════════════════════════════════════════════════
  #   Diff      NoRAG    RAG   Query
  --- -------- ------- ------  -----------------------------------
  1   EASY       ✔       ✔    How many customers are there in total?
  2   EASY       ✔       ✔    List all product categories.
  ...
══════════════════════════════════════════════════════════════
  Results Summary
  ──────────────────────────────────────────────────────────────
  Metric                              NoRAG      RAG
  ----------------------------------- --------  --------
  Correct queries                        16       21
  Total queries                          25       25
  Accuracy                            64.0%    84.0%
  RAG improvement                              +20.0%
```

---

## Database Tables

| Table | Description |
|-------|-------------|
| `customers` | Customer info — name, region, segment |
| `products` | Product catalog — name, category, unit_price |
| `sales` | All transactions — quantity, amount, date |
| `inventory` | Stock levels per warehouse |

---

## Next Milestones

| Milestone | Features to Add |
|-----------|----------------|
| 75% | Voice input (Whisper), web dashboard (Streamlit), chart visualisation |
| 100% | Multilingual support, prescriptive forecasting, full deployment |
