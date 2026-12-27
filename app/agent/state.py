from typing import TypedDict, Optional, Any

class AgentState(TypedDict):
    question: str
    sql: Optional[str]
    sql_valid: bool
    query_result: Optional[Any]
    answer: Optional[str]
    error: Optional[str]
    sql_attempts: int