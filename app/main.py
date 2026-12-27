
import os
import secrets

from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import APIKeyHeader
from pydantic import BaseModel

from app.database import initialize_database
from app.agent.graph import graph


load_dotenv()

APP_API_KEY = os.getenv("APP_API_KEY")

if not APP_API_KEY:
    raise RuntimeError("APP_API_KEY is not configured")


api_key_header = APIKeyHeader(
    name="X-API-Key",
    scheme_name="APIKey",
    auto_error=False
)

# Initialize sample database
initialize_database()

app = FastAPI(
    title="Enterprise AI Database Agent",
    description=(
        "Natural language database assistant.\n\n"
        "**Kindly reach out to me at ankitsaxena[dot]me[at]gmail[dot]com for getting APIKey(X-API-Key)"
        " to authorise and execute below endpoints**"
    ),
    version="2.0.0"
)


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
        "version": "2.0.0",
        "swagger":"https://enterprise-database-agent.onrender.com/docs"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


# ----------------------------------
# ASK THE AGENT - LANGGRAPH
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

    initial_state = {
        "question": request.question,
        "sql": None,
        "sql_valid": False,
        "query_result": None,
        "answer": None,
        "error": None,
        "sql_attempts": 0
    }

    try:
        result = graph.invoke(initial_state)

        return {
            "question": request.question,
            "answer": result.get("answer"),
            "sql": result.get("sql"),
            "query_result": result.get("query_result"),
            "error": result.get("error"),
            "sql_attempts": result.get("sql_attempts")
        }

    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail="Agent execution failed."
        )
