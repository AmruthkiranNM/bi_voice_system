# Agentic AI-Based Voice System for Business Intelligence
## 25% Milestone — Text → RAG → SQL → Results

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
| Query Execution on Database | ✅ |
| Terminal-based Interactive Interface | ✅ |

---

## Project Structure

```
bi_voice_system/
├── app.py                  ← Main entry point
├── requirements.txt
├── database/
│   └── create_db.py        ← Creates SQLite DB with sample data
├── rag/
│   └── retriever.py        ← Schema embeddings + FAISS retrieval
├── sql_gen/
│   └── generator.py        ← Gemini-based SQL generation + safety guard
└── executor/
    └── runner.py           ← SQL execution + result formatting
```

---

## Setup Instructions

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your Gemini API key
```bash
export GEMINI_API_KEY="your_gemini_api_key_here"
```
Get a free key at: https://aistudio.google.com/app/apikey

### 3. Run the system
```bash
python app.py
```

---

## Sample Queries to Try

```
Show total sales amount by region
Which product category has the highest revenue?
List top 5 customers by total purchase amount
What is the current stock in each warehouse?
How many sales were made in January 2025?
Show average unit price by product category
```

---

## How the Pipeline Works

```
User types a query
       ↓
[Step 1] RAG Retrieval
         → Embeds user query using sentence-transformers
         → Finds most relevant tables using cosine similarity (FAISS)
         → Returns top 3 table schemas as context
       ↓
[Step 2] Gemini SQL Generation
         → Sends query + schema context to Gemini
         → Gemini generates a SQL SELECT query
         → Safety guard blocks any DROP/DELETE/INSERT/UPDATE
       ↓
[Step 3] SQL Execution
         → Runs validated SQL on SQLite database
         → Returns results as formatted table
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
| 50% | Voice input (Whisper), Streamlit dashboard, chart visualization |
| 75% | Agentic orchestration (LangChain), insight generation |
| 100% | Multilingual support, prescriptive recommendations, full deployment |
