from app.agent.graph import graph


initial_state = {
   "question": "Which customer has spent the most?",
    "sql": None,
    "sql_valid": False,
    "query_result": None,
    "answer": None,
    "error": None,
    "sql_attempts": 0
}


result = graph.invoke(initial_state)

print("\nFinal Answer:")
print(result["answer"])

print("\nFinal Graph State:")
print(result)