from langgraph.graph import StateGraph, START, END

from app.agent.state import AgentState
from app.agent.nodes import (
    understand_question,
    generate_sql,
    validate_sql,
    route_after_validation,
    execute_sql,
    route_after_execution,
    analyze_results,
    handle_failure
)


builder = StateGraph(AgentState)

builder.add_node("understand_question", understand_question)
builder.add_node("generate_sql", generate_sql)
builder.add_node("validate_sql", validate_sql)
builder.add_node("execute_sql", execute_sql)
builder.add_node("analyze_results", analyze_results)
builder.add_node("handle_failure", handle_failure)

builder.add_edge(START, "understand_question")
builder.add_edge("understand_question", "generate_sql")
builder.add_edge("generate_sql", "validate_sql")

builder.add_conditional_edges(
    "validate_sql",
    route_after_validation,
    {
        "execute_sql": "execute_sql",
        "retry": "generate_sql",
        "end": "handle_failure"
    }
)

builder.add_conditional_edges(
    "execute_sql",
    route_after_execution,
    {
        "retry": "generate_sql",
        "analyze": "analyze_results",
        "end": "handle_failure"
    }
)
builder.add_edge("analyze_results", END)
builder.add_edge("handle_failure", END)

graph = builder.compile()