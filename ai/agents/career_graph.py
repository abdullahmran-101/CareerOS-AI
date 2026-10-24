"""
Career analysis agent graph (README: Agentic Workflow).

    profile -> job -> [error? END] -> evidence -> gap -> recommend -> interview -> END

A LangGraph StateGraph, not an autonomous agent: each node is a bounded step with
explicit inputs/outputs; the only branching is the conditional edge after `job`
(no parsed requirements -> stop). Nodes call deterministic code
(apps.matching.engine, apps.evidence.engine) for the scoring, and the LLM
gateway only for roadmap/question WORDING, so the numbers never come from an LLM.

If `langgraph` is not installed, run_career_graph() executes the same node
functions sequentially. Same behaviour, no graph runtime.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, TypedDict

from ai.llm.gateway import generate_interview_questions, generate_roadmap
from apps.jobs.models import JobDescription
from apps.matching.engine import assess_requirements, compute_readiness, summarize_profile


class CareerState(TypedDict, total=False):
    analysis_id: int
    user_id: int
    job_id: int
    job_title: str
    profile_summary: dict
    requirements_count: int
    items: list
    report: dict
    roadmap: dict
    questions: list
    error: str
    trace: list


def _trace(state: CareerState, node: str) -> list:
    return list(state.get("trace", [])) + [{"node": node, "at": datetime.now(timezone.utc).isoformat()}]


def profile_node(state: CareerState) -> dict:
    return {"profile_summary": summarize_profile(state["user_id"]), "trace": _trace(state, "profile")}


def job_node(state: CareerState) -> dict:
    job = JobDescription.objects.filter(id=state["job_id"], owner_id=state["user_id"]).first()
    if job is None:
        return {"error": "Job not found.", "trace": _trace(state, "job")}
    count = job.requirements.count()
    if count == 0:
        return {"error": "No requirements were extracted from this job description.", "trace": _trace(state, "job")}
    return {"job_title": job.title or f"Job #{job.id}", "requirements_count": count, "trace": _trace(state, "job")}


def evidence_node(state: CareerState) -> dict:
    job = JobDescription.objects.get(id=state["job_id"])
    return {"items": assess_requirements(state["user_id"], job), "trace": _trace(state, "evidence")}


def gap_node(state: CareerState) -> dict:
    return {"report": compute_readiness(state["items"]), "trace": _trace(state, "gap")}


def recommend_node(state: CareerState) -> dict:
    report = state["report"]
    gaps = report["gaps"] or [{**g, "importance": "medium"} for g in report["path_to_target"]]
    roadmap = generate_roadmap(state.get("job_title", ""), gaps, state["profile_summary"].get("projects", []))
    return {"roadmap": roadmap, "trace": _trace(state, "recommend")}


def interview_node(state: CareerState) -> dict:
    report = state["report"]
    questions = generate_interview_questions(
        state.get("job_title", ""), state["profile_summary"].get("projects", []), report["gaps"], report["strengths"]
    )
    return {"questions": questions, "trace": _trace(state, "interview")}


def route_after_job(state: CareerState) -> str:
    return "end" if state.get("error") else "evidence"


_NODES = [("profile", profile_node), ("job", job_node), ("evidence", evidence_node),
          ("gap", gap_node), ("recommend", recommend_node), ("interview", interview_node)]


def build_graph():
    from langgraph.graph import END, StateGraph

    graph = StateGraph(CareerState)
    for name, fn in _NODES:
        graph.add_node(name, fn)
    graph.set_entry_point("profile")
    graph.add_edge("profile", "job")
    graph.add_conditional_edges("job", route_after_job, {"evidence": "evidence", "end": END})
    graph.add_edge("evidence", "gap")
    graph.add_edge("gap", "recommend")
    graph.add_edge("recommend", "interview")
    graph.add_edge("interview", END)
    return graph.compile()


def _run_sequential(state: dict) -> dict:
    state = dict(state)
    for name, fn in _NODES:
        state.update(fn(state))
        if name == "job" and route_after_job(state) == "end":
            break
    return state


def run_career_graph(initial: dict[str, Any]) -> dict:
    try:
        graph = build_graph()
    except ImportError:
        return _run_sequential(initial)
    return graph.invoke(initial)
