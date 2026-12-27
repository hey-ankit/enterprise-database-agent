from app.agent.nodes import understand_question

initial_state = {
    "question": "Show total revenue by region",
    "sql": None,
    "sql_valid": False,
    "query_result": None,
    "answer": None,
    "error": None
}

result = understand_question(initial_state)

print("\nNode output:")
print(result)