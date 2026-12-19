
import os
import json
import sqlite3
import secrets

from fastapi.security import APIKeyHeader
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from google import genai
from google.genai import types

from app.database import (
    DB_PATH,
    initialize_database,
    get_database_schema
)

load_dotenv()

APP_API_KEY = os.getenv("APP_API_KEY")

if not APP_API_KEY:
    raise RuntimeError(
        "APP_API_KEY is not configured"
    )

api_key_header = APIKeyHeader(
    name="X-API-Key",
    scheme_name="APIKey",
    auto_error=False
)

# Initialize sample database
initialize_database()

# Gemini configuration
API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is not configured")

client = genai.Client(api_key=API_KEY)

app = FastAPI(
    title="Enterprise AI Database Agent",
    description="Natural language database assistant",
    version="1.0.0"
)

# ----------------------------------
# DATABASE EXECUTION TOOL
# ----------------------------------

def run_readonly_sql(sql: str) -> str:
    """
    Execute a read-only SQL SELECT query against the sample database.

    Args:
        sql: A SQL SELECT query to execute.
    """

    sql = sql.strip()

    if not sql:
        return json.dumps({"error": "Empty SQL query"})

    # Accept only SELECT or WITH queries.
    import re

    if not re.match(r"^(SELECT|WITH)\b", sql, re.IGNORECASE):
        return json.dumps({
            "error": "Only SELECT queries are permitted"
        })

    try:
        connection = sqlite3.connect(
            f"file:{DB_PATH.as_posix()}?mode=ro",
            uri=True
        )

        connection.row_factory = sqlite3.Row

        # Allow only read-related SQLite operations.
        allowed_actions = {
            sqlite3.SQLITE_SELECT,
            sqlite3.SQLITE_READ,
            sqlite3.SQLITE_FUNCTION,
        }

        if hasattr(sqlite3, "SQLITE_RECURSIVE"):
            allowed_actions.add(sqlite3.SQLITE_RECURSIVE)

        def authorize(action, arg1, arg2, database, trigger):
            if action in allowed_actions:
                return sqlite3.SQLITE_OK

            return sqlite3.SQLITE_DENY

        connection.set_authorizer(authorize)

        cursor = connection.execute(sql)

        columns = [
            column[0] for column in cursor.description
        ]

        rows = cursor.fetchmany(101)

        truncated = len(rows) > 100
        rows = rows[:100]

        result = {
            "columns": columns,
            "rows": [dict(row) for row in rows],
            "row_count": len(rows),
            "truncated": truncated
        }

        # Agent execution tracing
        print("\n========== AGENT SQL TRACE ==========")
        print("Generated SQL:", sql)
        print("Columns:", columns)
        print("Database results:", result)
        print("====================================\n")

        connection.close()

        return json.dumps(result)

    except sqlite3.Error as error:
        return json.dumps({
            "error": f"SQL execution failed: {error}"
        })

async def require_api_key(
    api_key: str = Depends(api_key_header)
):
    if not api_key or not secrets.compare_digest(
        api_key,
        APP_API_KEY
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing API key"
        )

    return api_key


# ----------------------------------
# AGENT INSTRUCTIONS
# ----------------------------------

SYSTEM_INSTRUCTION = f"""
You are an enterprise database assistant.

Your job is to answer user questions using the database.

DATABASE SCHEMA:
{get_database_schema()}

RULES:

1. Understand the user's question.
2. Generate SQL using only the provided schema.
3. Use the run_readonly_sql tool to execute queries.
4. Never invent query results.
5. Only perform SELECT queries.
6. Never modify database records or schema.
7. Explain query results in simple language.
8. If a query fails, explain the error.
9. Do not expose internal credentials or secrets.
10. If a question is unrelated to the database,
    politely explain your scope.
11. Always use the database tool when a question
    requires actual database information.

RESULT ACCURACY RULES:

1. Treat database tool output as the authoritative source.
2. Never omit any rows returned by the database.
3. For grouped results, include every returned group.
4. Preserve exact values returned by the database.
5. Use row_count to determine how many rows were returned.
6. Never invent, modify, or selectively exclude results.
7. If results are truncated, explicitly mention it.
8. Do not claim a query returned no results when rows exist.
9. Do not replace database results with assumptions.

FINAL RESPONSE:
Present all relevant database results clearly.
For grouped queries, use a table whenever appropriate.
"""


# ----------------------------------
# REQUEST MODEL
# ----------------------------------

class AskRequest(BaseModel):
    question: str

# ----------------------------------
# HEALTH CHECK
# ----------------------------------

@app.get("/")
def home():
    return {
        "application": "Enterprise AI Database Agent",
        "status": "running",
        "version": "1.0.0"
    }

@app.get("/health")
def health():
    return {"status": "healthy"}

# ----------------------------------
# ASK THE AGENT
# ----------------------------------

@app.post("/ask")
def ask_agent(
    request: AskRequest,
    api_key: str = Depends(require_api_key)
):

    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    try:

        response = client.models.generate_content(
            model=MODEL,
            contents=request.question,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                tools=[run_readonly_sql],
                temperature=0.1
            )
        )

        return {
            "question": request.question,
            "answer": response.text or
                      "The agent did not return a text response."
        }

    except Exception as error:

        raise HTTPException(
            status_code=502,
            detail=f"Agent execution failed: {str(error)}"
        )