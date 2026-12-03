"""ConnectWave Retention Desk: the API for the systems team and the web app for agents.

Run from the project folder:   uvicorn app.main:app --reload
Web app:  http://127.0.0.1:8000        API docs:  http://127.0.0.1:8000/docs
"""
import os

# Same safety settings as the notebooks: stop SHAP and scikit-learn crashing on Windows.
# They must be set before those libraries are imported.
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")

from contextlib import asynccontextmanager
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Path as PathParam, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from src.assistant.customer import CustomerAdvisor
from src.assistant.drafting import draft_offer
from src.assistant.policy_qa import PolicyAssistant

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = Path(__file__).resolve().parent / "static"
CUSTOMER_ID = r"^\d{4}-[A-Z]{5}$"            # e.g. 1400-MMYXY


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the model, data and policies once when the server starts."""
    app.state.advisor = CustomerAdvisor()
    app.state.policy = PolicyAssistant()
    app.state.call_list = pd.read_csv(PROJECT_ROOT / "reports" / "call_list_with_reasons.csv")
    app.state.scripts = {}                    # cache: one script per customer, saves API cost
    yield


app = FastAPI(
    title="ConnectWave Retention Desk API",
    description="Churn risk, reasons, policy-safe offers, call scripts and policy answers for retention agents.",
    version="1.0.0",
    lifespan=lifespan,
)


# ---------- Request and response shapes ----------
class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500, examples=["Who approves $80 of offers?"])


class PolicyAnswer(BaseModel):
    question: str
    answer: str
    covered: bool
    citations: list[str]
    unsupported_citations: list[str]


class CallScript(BaseModel):
    customer_id: str
    script: str
    passed: bool
    attempts: int
    problems: list[str]
    cached: bool


# ---------- Endpoints ----------
@app.get("/api/health", tags=["System"])
def health():
    """Check the service is running and see which model and settings it uses."""
    return {"status": "ok", "call_list_size": len(app.state.call_list),
            "offer_cap": app.state.advisor.policy["offer_cost"]}


@app.get("/api/call-list", tags=["Customers"])
def call_list(limit: int = Query(20, ge=1, le=100)):
    """This month's highest-value customers to call, ranked by expected profit."""
    top = app.state.call_list.head(limit).round(3).fillna("")
    return top.to_dict(orient="records")


@app.get("/api/customers/{customer_id}", tags=["Customers"])
def customer_profile(customer_id: str = PathParam(pattern=CUSTOMER_ID)):
    """Risk score, expected profit, top 3 reasons and a policy-safe offer bundle. No AI involved."""
    try:
        return app.state.advisor.profile(customer_id)
    except KeyError:
        raise HTTPException(404, f"Customer {customer_id} isn't in the records. Check the ID and try again.")


@app.post("/api/customers/{customer_id}/script", response_model=CallScript, tags=["Assistant"])
def call_script(customer_id: str = PathParam(pattern=CUSTOMER_ID), refresh: bool = False):
    """Write a call script with Claude and check it against policy. Cached unless refresh=true."""
    if not refresh and customer_id in app.state.scripts:
        return {**app.state.scripts[customer_id], "cached": True}
    profile = customer_profile(customer_id)
    try:
        draft = draft_offer(profile)
    except Exception as error:
        raise HTTPException(503, f"The assistant couldn't write a script right now ({type(error).__name__}). Try again.")
    result = {"customer_id": customer_id, "script": draft["script"], "passed": draft["passed"],
              "attempts": draft["attempts"], "problems": draft["problems"]}
    app.state.scripts[customer_id] = result
    return {**result, "cached": False}


@app.post("/api/policy/ask", response_model=PolicyAnswer, tags=["Assistant"])
def ask_policy(body: Question):
    """Answer a policy question from the retention policies, with checked citations."""
    try:
        return app.state.policy.ask(body.question)
    except Exception as error:
        raise HTTPException(503, f"The assistant couldn't answer right now ({type(error).__name__}). Try again.")


# ---------- The web app ----------
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def web_app():
    return FileResponse(STATIC_DIR / "index.html")
