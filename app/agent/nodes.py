
from app.agent.state import AgentState
from app.database import run_readonly_sql
import json
from app.agent.llm import client, MODEL
from app.database import get_database_schema
from google.genai import types


def understand_question(state: AgentState):
    """
    Understand the user's database question.
    """

    question = state["question"]

    print("\n--- QUESTION UNDERSTANDING NODE ---")
    print("User question:", question)

    # For now, simply acknowledge the question.
    # Later, Gemini will perform actual intent analysis.

    return {
        "question": question
    }


def generate_sql(state: AgentState):
    question = state["question"]
    schema = get_database_schema()

    sql_attempts = state.get("sql_attempts", 0) + 1

    previous_sql = state.get("sql")
    previous_error = state.get("error")

    print("\n--- SQL GENERATION NODE ---")
    print("Generating SQL for:", question)
    print("Attempt:", sql_attempts)

    correction_context = ""

    if previous_error:
        correction_context = f"""
        PREVIOUS SQL ATTEMPT FAILED.

        Previous SQL:
        {previous_sql}

        Database error:
        {previous_error}

        Please analyze the error and generate a corrected SQL query.
        Do not repeat the same mistake.
        """

    prompt = f"""
    You are an expert SQLite SQL developer.

    Generate SQL to answer the user's question.

    DATABASE SCHEMA:
    {schema}

    STRICT RULES:
    1. Generate only SELECT or WITH queries.
    2. Never generate INSERT, UPDATE, DELETE, DROP or ALTER.
    3. Use only tables and columns in the provided schema.
    4. Generate valid SQLite SQL.
    5. Return only SQL.
    6. Do not include markdown code blocks.
    7. Do not explain the query.

    {correction_context}

    USER QUESTION:
    {question}
    """

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.1
        )
    )

    sql = response.text.strip()
    sql = sql.replace("```sql", "").replace("```", "").strip()

    print("Generated SQL:", sql)

    return {
        "sql": sql,
        "sql_attempts": sql_attempts,
        "error": None
    }


def validate_sql(state: AgentState):
    sql = state["sql"]
    
    print("\n--- SQL VALIDATION NODE ---")
    print("SQL to validate:", sql)

    normalized_sql = sql.strip().upper()

    is_valid = (
        normalized_sql.startswith("SELECT")
        or normalized_sql.startswith("WITH")
    )

    validation_error = None

    if not is_valid:
        validation_error = (
            "Only SELECT or WITH queries are permitted."
        )

    print("SQL valid:", is_valid)

    return {
        "sql_valid": is_valid,
        "error": validation_error
    }


def route_after_validation(state: AgentState):
    MAX_ATTEMPTS = 3

    if state["sql_valid"]:
        print("Routing: SQL is valid. Proceed to execution.")
        return "execute_sql"

    print("Routing: SQL validation failed.")

    if state.get("sql_attempts", 0) < MAX_ATTEMPTS:
        print("Sending validation error back to Gemini.")
        return "retry"

    print("Maximum SQL attempts reached.")
    return "end"

def execute_sql(state: AgentState):
    """
    Execute validated SQL against the database.
    """

    sql = state["sql"]

    print("\n--- SQL EXECUTION NODE ---")
    print("Executing SQL:", sql)

    try:
        raw_result = run_readonly_sql(sql)

        # Convert JSON string into a Python dictionary
        result = json.loads(raw_result)

        # Check whether the database returned an error
        if "error" in result:
            print("SQL execution failed:", result["error"])

            return {
                "query_result": None,
                "error": result["error"]
            }

        print("SQL execution successful.")
        print("Rows returned:", result["row_count"])

        return {
            "query_result": result,
            "error": None
        }

    except Exception as exc:
        print("Unexpected execution error:", str(exc))

        return {
            "query_result": None,
            "error": str(exc)
        }


def route_after_execution(state: AgentState):
    MAX_ATTEMPTS = 3

    if state.get("error"):
        if state.get("sql_attempts", 0) < MAX_ATTEMPTS:
            print("\nRouting: SQL execution failed.")
            print("Sending error back to Gemini for correction.")
            return "retry"

        print("\nRouting: Maximum SQL attempts reached.")
        return "end"

    print("\nRouting: SQL execution successful.")
    return "analyze"


def analyze_results(state: AgentState):
    print("\n--- RESULT ANALYSIS NODE ---")

    if state["error"]:
        return {
            "answer": f"Database query failed: {state['error']}"
        }

    question = state["question"]
    sql = state["sql"]
    result = state["query_result"]

    prompt = f"""
    You are an enterprise database assistant.

    USER QUESTION:
    {question}

    SQL EXECUTED:
    {sql}

    DATABASE RESULTS:
    {json.dumps(result, indent=2)}

    INSTRUCTIONS:
    1. Answer the user's original question directly.
    2. Use only information present in the database results.
    3. Include relevant numbers and units.
    4. If multiple rows exist, summarize them clearly.
    5. Do not invent information.
    6. Keep the answer concise and easy to understand.
    """

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.2
        )
    )

    answer = response.text.strip()

    print("Final Answer:", answer)

    return {"answer": answer}

def handle_failure(state: AgentState):
    print("\n--- FAILURE HANDLING NODE ---")

    attempts = state.get("sql_attempts", 0)

    answer = (
        f"I couldn't complete your query after "
        f"{attempts} attempts. Please try rephrasing "
        f"your question."
    )

    print(answer)

    return {"answer": answer}