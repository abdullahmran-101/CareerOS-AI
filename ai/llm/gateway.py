"""
LLM Gateway (README: LLM Architecture).

Application code calls `extract_structured_profile(...)` below, not the
Anthropic SDK directly — so swapping providers later means changing this
file only, not every call site.

If LLM_API_KEY is unset (e.g. local dev without a key), this degrades to a
much cruder keyword-based extractor rather than failing outright, so the
rest of the pipeline (chunking, storage, API) is still exercisable end to
end without credentials.
"""

from __future__ import annotations

import json
import re

from django.conf import settings

EXTRACTION_SYSTEM_PROMPT = """You are a resume/CV structured-data extractor.
Given raw resume text, extract ONLY information explicitly present in the text.
Do not infer or invent anything not stated.
Return ONLY valid JSON (no markdown fences, no commentary) matching this schema:

{
  "full_name": string | null,
  "professional_title": string | null,
  "location": string | null,
  "education": [{"degree": string, "institution": string, "start_date": string|null, "end_date": string|null, "gpa": string|null}],
  "experience": [{"company": string, "role": string, "start_date": string|null, "end_date": string|null, "is_current": bool, "responsibilities": string, "technologies": [string]}],
  "projects": [{"name": string, "description": string, "source_url": string|null, "technologies": [string]}],
  "skill_claims": [{"skill": string, "raw_text": string}]
}

"skill_claims" should capture every sentence where the candidate asserts a skill or proficiency
(e.g. "Built a production-grade RAG platform" -> {"skill": "RAG", "raw_text": "Built a production-grade RAG platform"}).
Dates should be ISO format (YYYY-MM-DD) or null if not determinable to day precision — use YYYY-01-01 if only a year is given.
"""


class ExtractionResult(dict):
    """Thin wrapper so callers get dict access but the return type is explicit."""


def extract_structured_profile(raw_text: str) -> ExtractionResult:
    if settings.LLM_API_KEY:
        return _extract_with_llm(raw_text)
    return _extract_with_heuristics(raw_text)


def _extract_with_llm(raw_text: str) -> ExtractionResult:
    import anthropic

    client = anthropic.Anthropic(api_key=settings.LLM_API_KEY)
    response = client.messages.create(
        model=settings.LLM_MODEL,
        max_tokens=4000,
        system=EXTRACTION_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": raw_text[:15000]}],  # guard against runaway token cost
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    text = re.sub(r"^```json|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return ExtractionResult(json.loads(text))
    except json.JSONDecodeError as exc:
        raise ValueError(f"LLM did not return valid JSON: {exc}\nRaw output: {text[:500]}") from exc


# --- Fallback path (no LLM key configured) -----------------------------------
# Crude but dependency-free: pulls anything that looks like a known
# technology name out of the text. Good enough to prove the pipeline works
# end to end; NOT a substitute for the LLM extraction path in real use.
_KNOWN_SKILLS = [
    "Python", "Django", "FastAPI", "PyTorch", "TensorFlow", "React", "Next.js",
    "PostgreSQL", "Redis", "Celery", "Docker", "Kubernetes", "AWS", "GCP",
    "RAG", "LangGraph", "LangChain", "MLOps", "pgvector", "OpenCV",
]


JOB_EXTRACTION_SYSTEM_PROMPT = """You are a job-description structured-data extractor.
Given raw job posting text, extract ONLY information explicitly present in the text.
Return ONLY valid JSON (no markdown fences, no commentary) matching this schema:

{
  "title": string | null,
  "seniority": "junior" | "mid" | "senior" | "unknown",
  "requirements": [{"skill": string, "importance": "high"|"medium"|"low", "raw_text": string}]
}

"importance" should be "high" for skills described as required/must-have/essential,
"medium" for skills listed without strong emphasis, and "low" for skills described as
nice-to-have/bonus/preferred-but-optional.
"""


def extract_job_requirements(raw_text: str) -> ExtractionResult:
    if settings.LLM_API_KEY:
        return _extract_job_with_llm(raw_text)
    return _extract_job_with_heuristics(raw_text)


def _extract_job_with_llm(raw_text: str) -> ExtractionResult:
    import anthropic

    client = anthropic.Anthropic(api_key=settings.LLM_API_KEY)
    response = client.messages.create(
        model=settings.LLM_MODEL,
        max_tokens=2000,
        system=JOB_EXTRACTION_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": raw_text[:8000]}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    text = re.sub(r"^```json|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return ExtractionResult(json.loads(text))
    except json.JSONDecodeError as exc:
        raise ValueError(f"LLM did not return valid JSON: {exc}\nRaw output: {text[:500]}") from exc


_HIGH_IMPORTANCE_MARKERS = ["required", "must have", "must-have", "essential", "mandatory"]
_LOW_IMPORTANCE_MARKERS = ["nice to have", "nice-to-have", "bonus", "preferred", "a plus", "optional"]
_SENIORITY_MARKERS = {
    "senior": ["senior", "sr.", "lead", "staff", "principal"],
    "junior": ["junior", "jr.", "entry level", "entry-level", "graduate"],
}


def _extract_job_with_heuristics(raw_text: str) -> ExtractionResult:
    lower_text = raw_text.lower()
    seniority = "unknown"
    for level, markers in _SENIORITY_MARKERS.items():
        if any(m in lower_text for m in markers):
            seniority = level
            break
    else:
        seniority = "mid" if "mid" in lower_text else "unknown"

    # Scoped to one line at a time (not a fixed character window around each
    # match) so that an importance marker next to one bullet ("Kubernetes —
    # nice to have") doesn't bleed into an unrelated skill mentioned nearby
    # in the raw text.
    requirements = []
    seen_skills = set()
    for line in raw_text.splitlines():
        line_lower = line.lower()
        for skill in _KNOWN_SKILLS:
            if skill in seen_skills:
                continue
            if not re.search(rf"\b{re.escape(skill)}\b", line, re.IGNORECASE):
                continue
            if any(m in line_lower for m in _LOW_IMPORTANCE_MARKERS):
                importance = "low"
            elif any(m in line_lower for m in _HIGH_IMPORTANCE_MARKERS):
                importance = "high"
            else:
                importance = "medium"
            requirements.append({"skill": skill, "importance": importance, "raw_text": line.strip()})
            seen_skills.add(skill)

    return ExtractionResult({"title": None, "seniority": seniority, "requirements": requirements})


def _extract_with_heuristics(raw_text: str) -> ExtractionResult:
    found_skills = [s for s in _KNOWN_SKILLS if re.search(rf"\b{re.escape(s)}\b", raw_text, re.IGNORECASE)]
    return ExtractionResult(
        {
            "full_name": None,
            "professional_title": None,
            "location": None,
            "education": [],
            "experience": [],
            "projects": [],
            "skill_claims": [
                {"skill": s, "raw_text": f"Mentioned '{s}' in document (heuristic fallback, no LLM key set)"}
                for s in found_skills
            ],
        }
    )


# =============================================================================
# Roadmap, interview generation, answer evaluation
# Each function: LLM path if LLM_API_KEY is set (any failure -> heuristic
# fallback, logged), otherwise heuristic. Results carry a "method" field so the
# UI/API can say which path produced them.
# =============================================================================
import logging as _logging

from apps.profiles.skills import text_mentions_skill

_log = _logging.getLogger(__name__)


def _llm_json(system: str, user_content: str, max_tokens: int = 2000):
    import anthropic

    client = anthropic.Anthropic(api_key=settings.LLM_API_KEY)
    response = client.messages.create(
        model=settings.LLM_MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user_content}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    text = re.sub(r"^```json|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return json.loads(text)


# ---- Roadmap ----------------------------------------------------------------
_ROADMAP_SYSTEM = """You are a career coach for software/AI engineers.
Given a target job and a candidate's evidence gaps, produce a roadmap where every item
ends in a PUBLISHABLE artifact (a GitHub repo, deployed service, or write-up) so the
candidate creates verifiable evidence, not just study notes.
Do not invent facts about the candidate. Return ONLY JSON:
{"summary": string, "project_recommendation": string,
 "weeks": [{"week": int, "focus": string, "deliverable": string}]}"""

_SKILL_PLANS = {
    "Kubernetes": ("Kubernetes fundamentals and deployment",
                   "Deploy a containerized API to a local Kubernetes cluster (Deployment, Service, HPA) and commit the manifests to GitHub"),
    "Docker": ("Containerization",
               "Containerize an existing project with a Dockerfile and docker-compose, and document the setup in the README"),
    "AWS": ("AWS core services",
            "Deploy a small service on AWS (compute + object storage) and document the architecture in the repo README"),
    "MLOps": ("Experiment tracking and model serving",
              "Add experiment tracking and a model-serving endpoint with basic monitoring to an existing ML project"),
    "PyTorch": ("PyTorch model development",
                "Train and evaluate a small PyTorch model; publish the notebook/repo with metrics"),
    "RAG": ("Retrieval-augmented generation",
            "Build a RAG service with embeddings, retrieval and an evaluation script; publish it with a README of measured results"),
}


def generate_roadmap(job_title: str, gaps: list[dict], project_names: list[str]) -> dict:
    if settings.LLM_API_KEY and gaps:
        try:
            payload = {"job_title": job_title, "gaps": [
                {"skill": g["skill"], "importance": g["importance"], "reason": g["reason"]} for g in gaps[:6]],
                "existing_projects": project_names[:8]}
            data = _llm_json(_ROADMAP_SYSTEM, json.dumps(payload))
            if isinstance(data.get("weeks"), list) and "summary" in data and "project_recommendation" in data:
                data["method"] = "llm"
                return data
        except Exception:  # noqa: BLE001
            _log.exception("LLM roadmap failed; using heuristic fallback")
    return _heuristic_roadmap(job_title, gaps, project_names)


def _heuristic_roadmap(job_title: str, gaps: list[dict], project_names: list[str]) -> dict:
    top = gaps[:4]
    if not top:
        return {"summary": "No significant evidence gaps for this role. Keep your strongest projects documented and current.",
                "project_recommendation": "Deepen your strongest project with measured results (benchmarks, evaluation, monitoring).",
                "weeks": [], "method": "heuristic"}
    weeks = []
    for i, gap in enumerate(top, start=1):
        focus, deliverable = _SKILL_PLANS.get(
            gap["skill"],
            (f"{gap['skill']} fundamentals",
             f"Build and publish a small project using {gap['skill']}; document what you built so it counts as verifiable evidence"),
        )
        weeks.append({"week": i, "focus": focus, "deliverable": deliverable})
    skills = [g["skill"] for g in top[:3]]
    joined = ", ".join(skills[:-1]) + f" and {skills[-1]}" if len(skills) > 1 else skills[0]
    base = f"Extend your existing project '{project_names[0]}'" if project_names else "Build one new project"
    return {
        "summary": f"Close {len(top)} evidence gap(s) for {job_title or 'this role'}, largest first.",
        "project_recommendation": f"{base} so it demonstrably uses {joined}, publish it on GitHub with an architecture README: one artifact can close several gaps at once.",
        "weeks": weeks,
        "method": "heuristic",
    }


# ---- Interview questions ----------------------------------------------------
_INTERVIEW_SYSTEM = """You are a technical interviewer. Write personalised interview questions
for a candidate applying to the given job, using ONLY the projects, strengths and gaps provided.
Return ONLY JSON: {"questions": [{"question": string, "focus_skill": string, "kind": "project"|"gap"|"depth"}]}
Write 5-6 questions. Project questions must reference the named project."""


def generate_interview_questions(job_title: str, projects: list[str], gaps: list[dict], strengths: list[dict]) -> list[dict]:
    if settings.LLM_API_KEY:
        try:
            payload = {"job_title": job_title, "projects": projects[:6],
                       "gaps": [g["skill"] for g in gaps[:4]], "strengths": [s["skill"] for s in strengths[:4]]}
            data = _llm_json(_INTERVIEW_SYSTEM, json.dumps(payload), max_tokens=1500)
            qs = data.get("questions")
            if isinstance(qs, list) and qs and all("question" in q for q in qs):
                return [{"question": q["question"], "focus_skill": q.get("focus_skill", ""), "kind": q.get("kind", "depth"),
                         "method": "llm"} for q in qs[:8]]
        except Exception:  # noqa: BLE001
            _log.exception("LLM interview generation failed; using heuristic fallback")
    return _heuristic_questions(job_title, projects, gaps, strengths)


def _heuristic_questions(job_title, projects, gaps, strengths) -> list[dict]:
    qs = []
    for name in projects[:2]:
        qs.append({"question": f"You built {name}. Walk me through its architecture and the hardest tradeoff you made.",
                   "focus_skill": "", "kind": "project", "method": "heuristic"})
    for gap in gaps[:3]:
        qs.append({"question": f"This role needs {gap['skill']}. How would you approach using it in production, and what would you measure to know it works?",
                   "focus_skill": gap["skill"], "kind": "gap", "method": "heuristic"})
    for strength in strengths[:1]:
        qs.append({"question": f"Describe the most complex problem you solved with {strength['skill']} and how you would scale that solution 100x.",
                   "focus_skill": strength["skill"], "kind": "depth", "method": "heuristic"})
    if not qs:
        qs.append({"question": f"Why are you a good fit for {job_title or 'this role'}? Point to specific work you can show.",
                   "focus_skill": "", "kind": "depth", "method": "heuristic"})
    return qs


# ---- Answer evaluation ------------------------------------------------------
_EVAL_SYSTEM = """You are a strict but fair technical interviewer. Score the candidate's answer
from 0-100 on each dimension. Return ONLY JSON:
{"scores": {"technical_accuracy": int, "depth": int, "communication": int, "architecture_thinking": int},
 "feedback": string}"""

_ARCH_MARKERS = ["because", "trade-off", "tradeoff", "scale", "latency", "fail", "monitor", "test",
                 "alternative", "instead", "design", "architecture", "queue", "cache", "deploy"]


def evaluate_interview_answer(question: str, answer: str, focus_skill: str = "") -> dict:
    if settings.LLM_API_KEY:
        try:
            data = _llm_json(_EVAL_SYSTEM, json.dumps({"question": question, "answer": answer[:4000]}), max_tokens=600)
            scores = data.get("scores", {})
            if {"technical_accuracy", "depth", "communication", "architecture_thinking"} <= set(scores):
                return {"scores": {k: int(v) for k, v in scores.items()}, "feedback": data.get("feedback", ""), "method": "llm"}
        except Exception:  # noqa: BLE001
            _log.exception("LLM evaluation failed; using heuristic fallback")
    return _heuristic_evaluation(answer, focus_skill)


def _heuristic_evaluation(answer: str, focus_skill: str) -> dict:
    words = re.findall(r"\w+", answer)
    n = len(words)
    sentences = [s for s in re.split(r"[.!?]+", answer) if s.strip()]
    lowered = answer.lower()
    mentions = bool(focus_skill) and text_mentions_skill(answer, focus_skill)
    markers = sum(1 for m in _ARCH_MARKERS if m in lowered)
    scores = {
        "technical_accuracy": min(100, 35 + (30 if mentions else 0) + min(35, n // 4)),
        "depth": min(100, int(n * 100 / 150)),
        "communication": min(100, (70 if len(sentences) >= 3 else 50) + (10 if 40 <= n <= 250 else 0)),
        "architecture_thinking": min(100, 20 + 10 * markers),
    }
    return {
        "scores": scores,
        "feedback": ("Heuristic scoring (no LLM key configured): reflects answer length, structure and keyword "
                     "coverage, NOT technical correctness. Set LLM_API_KEY for a real evaluation."),
        "method": "heuristic",
    }
