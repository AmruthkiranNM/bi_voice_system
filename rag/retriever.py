"""
RAG Module — Schema Retrieval
Converts the database schema into embeddings and retrieves the most
relevant tables for a given user query using cosine similarity (FAISS).
"""

import os
import json
import sqlite3
import numpy as np

DB_PATH    = os.path.join(os.path.dirname(__file__), "../database/business.db")
INDEX_PATH = os.path.join(os.path.dirname(__file__), "schema_index.json")

# ── Full schema definitions ────────────────────────────────────────────────────

SCHEMA = {
    "customers": {
        "description": "Stores customer information including name, region, and segment type.",
        "columns": {
            "customer_id": "INTEGER PRIMARY KEY — unique customer identifier",
            "name":        "TEXT — full name of the customer",
            "region":      "TEXT — geographic region: South, North, East, West",
            "segment":     "TEXT — customer type: Retail, Wholesale, Online",
            "email":       "TEXT — customer email address",
        },
        "sample_query": "SELECT region, COUNT(*) FROM customers GROUP BY region"
    },
    "products": {
        "description": "Contains product catalog with category and pricing information.",
        "columns": {
            "product_id":  "INTEGER PRIMARY KEY — unique product identifier",
            "name":        "TEXT — product name",
            "category":    "TEXT — product category: Electronics, Clothing, Food",
            "unit_price":  "REAL — selling price per unit in INR",
        },
        "sample_query": "SELECT category, AVG(unit_price) FROM products GROUP BY category"
    },
    "sales": {
        "description": "Records all sales transactions with customer, product, quantity, amount, and date.",
        "columns": {
            "sale_id":      "INTEGER PRIMARY KEY — unique sale identifier",
            "customer_id":  "INTEGER — foreign key referencing customers",
            "product_id":   "INTEGER — foreign key referencing products",
            "quantity":     "INTEGER — number of units sold",
            "total_amount": "REAL — total sale value in INR",
            "sale_date":    "TEXT — date of sale in YYYY-MM-DD format",
        },
        "sample_query": "SELECT SUM(total_amount) FROM sales WHERE sale_date >= '2025-01-01'"
    },
    "inventory": {
        "description": "Tracks current stock levels for each product across warehouses.",
        "columns": {
            "inventory_id": "INTEGER PRIMARY KEY — unique inventory record",
            "product_id":   "INTEGER — foreign key referencing products",
            "stock_qty":    "INTEGER — current quantity available in stock",
            "warehouse":    "TEXT — warehouse location name",
            "last_updated": "TEXT — date when stock was last updated YYYY-MM-DD",
        },
        "sample_query": "SELECT warehouse, SUM(stock_qty) FROM inventory GROUP BY warehouse"
    },
}


def _get_embedder():
    """Lazy-load the sentence transformer model."""
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("all-MiniLM-L6-v2")


def build_index():
    """
    Embed each table's description + column names and save to a JSON index.
    Call once (or whenever schema changes).
    """
    import faiss

    model = _get_embedder()
    texts  = []
    labels = []

    for table, info in SCHEMA.items():
        col_text = ", ".join(info["columns"].keys())
        full_text = f"Table: {table}. {info['description']} Columns: {col_text}."
        texts.append(full_text)
        labels.append(table)

    embeddings = model.encode(texts, normalize_embeddings=True)
    dim        = embeddings.shape[1]

    index = faiss.IndexFlatIP(dim)          # inner-product = cosine on normalised vecs
    index.add(np.array(embeddings, dtype="float32"))

    # Persist: store raw embeddings + labels as JSON (portable, no faiss file needed)
    data = {
        "labels":     labels,
        "embeddings": embeddings.tolist(),
        "texts":      texts,
    }
    with open(INDEX_PATH, "w") as f:
        json.dump(data, f)

    print(f"[✔] Schema index built — {len(labels)} tables indexed.")
    return data


def _load_index():
    if not os.path.exists(INDEX_PATH):
        return build_index()
    with open(INDEX_PATH) as f:
        return json.load(f)


def retrieve_relevant_schema(user_query: str, top_k: int = 3) -> dict:
    """
    Given a natural language query, return the top_k most relevant
    table schemas as a dict ready to be injected into the LLM prompt.
    """
    model = _get_embedder()
    data  = _load_index()

    labels     = data["labels"]
    embeddings = np.array(data["embeddings"], dtype="float32")

    query_vec = model.encode([user_query], normalize_embeddings=True)
    scores    = (embeddings @ query_vec.T).flatten()         # cosine similarity

    top_indices = np.argsort(scores)[::-1][:top_k]

    result = {}
    for i in top_indices:
        table = labels[i]
        result[table] = SCHEMA[table]

    return result


def format_schema_for_prompt(schema_subset: dict) -> str:
    """Convert retrieved schema dict into a readable string for LLM context."""
    lines = []
    for table, info in schema_subset.items():
        lines.append(f"Table: {table}")
        lines.append(f"  Description: {info['description']}")
        lines.append("  Columns:")
        for col, desc in info["columns"].items():
            lines.append(f"    - {col}: {desc}")
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    build_index()
    query = "total sales by region"
    schema = retrieve_relevant_schema(query)
    print(f"\nQuery: '{query}'")
    print("Retrieved tables:", list(schema.keys()))
    print("\nFormatted schema:\n")
    print(format_schema_for_prompt(schema))
