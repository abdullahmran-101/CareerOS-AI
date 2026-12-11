<img width="2400" height="760" alt="banner" src="https://github.com/user-attachments/assets/c62f4875-5fb7-42bc-91cf-25f7ead50a74" />

# CareerOS AI

**Evidence-driven career readiness: every claim on a CV is checked against independent sources (GitHub, certificates, project docs) before it counts toward a job-match score.**

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5-092E20?style=flat-square&logo=django&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-Redis-37814A?style=flat-square&logo=celery&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-agents-1C3C3C?style=flat-square)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)
![Kubernetes](https://img.shields.io/badge/Kubernetes-manifests-326CE5?style=flat-square&logo=kubernetes&logoColor=white)

Most CV matchers compute a similarity score and stop. They cannot tell a candidate who built a RAG service from one who copied "RAG" into a skills list. CareerOS treats each claim as a hypothesis, retrieves evidence for it, and explains where the score comes from and what to build next to improve it.

## What it does

1. **Ingest**: CV upload (PDF/DOCX/TXT), public GitHub repos, job descriptions.
2. **Extract**: structured profile and skill claims from the CV; weighted requirements from the job post; observable engineering signals from repos (tests, Dockerfile, CI, Kubernetes manifests, dependencies).
3. **Retrieve**: Hybrid RAG over all of a candidate's chunks (pgvector dense search + Postgres full-text + Reciprocal Rank Fusion).
4. **Verify**: the Evidence Engine grades each skill: `verified` (independent sources), `claimed_only` (CV only), `missing`.
5. **Score**: `readiness = 100 * sum(weight * score) / sum(weight)`. The score comes from deterministic code, never from an LLM.
6. **Explain and act**: "Why not 90%?" gap analysis, an evidence-producing roadmap, a personalised mock interview, and readiness history across runs.
   
<img width="2360" height="2368" alt="sample_output" src="https://github.com/user-attachments/assets/0adec835-a50a-40aa-91bc-3e2128b0d80a" />

## Architecture

```mermaid
flowchart LR
    UI[Web UI] --> API[Django REST API]
    API --> PG[(PostgreSQL + pgvector)]
    API --> Q[(Redis)]
    Q --> W[Celery workers]
    W --> ING[Parsing / GitHub analysis / embeddings]
    ING --> PG
    W --> AG[LangGraph agent graph]
    AG --> EV[Evidence Engine]
    EV --> RAG[Hybrid RAG]
    RAG --> PG
    AG --> LLM[LLM gateway]
```

Agent graph (`ai/agents/career_graph.py`):

```mermaid
stateDiagram-v2
    [*] --> profile
    profile --> job
    job --> evidence: requirements found
    job --> [*]: none found (error)
    evidence --> gap
    gap --> recommend
    recommend --> interview
    interview --> [*]
```

### Design principles

- **Evidence first, generation last.** Parsing, retrieval and scoring are deterministic and unit-tested. The LLM only drafts structured extraction, roadmap wording, and interview text, with schema checks and a heuristic fallback if the call fails.
- **Relevance gate.** Dense retrieval always returns nearest neighbours; a chunk counts as evidence only if it actually mentions the skill or a known alias (`apps/profiles/skills.py`).
- **Tenant isolation.** Every retrieval and every queryset is scoped to the requesting user.
- **Async where it hurts.** Parsing, embedding, GitHub analysis and the agent graph run in Celery; the API returns `202` and clients poll.

## Quick start

```bash
cp .env.example .env
docker compose up --build
# open http://localhost:8000
```

Register, upload a CV, analyze a public repo (`owner/repo`), paste a job description, run the analysis. Full guide: [`GETTING_STARTED.md`](GETTING_STARTED.md).

No API keys are required. Without `LLM_API_KEY` the app falls back to keyword extraction and heuristic roadmap/interview scoring (responses carry a `method` field saying which path ran). Without `sentence-transformers`, embeddings are a non-semantic hash fallback and evidence relies on the keyword gate and lexical search.

## API

Auth: `Authorization: Token <token>` (returned by register/login).

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register/`, `/api/auth/login/` | Get a token |
| POST | `/api/documents/` | Upload CV/certificate (multipart); `202` + async parse |
| GET | `/api/profile/me/` | Structured profile and skill claims |
| POST | `/api/github/connect/` | `{"full_name": "owner/repo"}` |
| POST | `/api/jobs/` | `{"raw_text": "..."}`; extracts weighted requirements |
| POST | `/api/evidence/verify/` | Grade all CV claims against independent sources |
| POST | `/api/analysis/` | `{"job_id": N}`; runs the agent graph |
| GET | `/api/analysis/{id}/` | Readiness, breakdown, gaps, roadmap, trace |
| GET | `/api/analysis/history/?job_id=N` | Readiness over time |
| POST | `/api/interviews/` | `{"analysis_id": N}`; personalised session |
| POST | `/api/interviews/{id}/questions/{qid}/answer/` | Evaluate an answer |

## Project layout

```
apps/        accounts, profiles, documents, github_intelligence, jobs, evidence, matching, interviews
ai/          llm/ (gateway), embeddings/, rag/ (hybrid retrieval), agents/ (LangGraph)
templates/   single-page web UI
infrastructure/kubernetes/   namespace, config, Postgres, Redis, migrate Job, web, worker + HPA
.github/workflows/           CI (lint, migration check, tests) and image publish
```

## Deployment

Docker Compose for local use; Kubernetes manifests in `infrastructure/kubernetes` (see its README for Docker Desktop). Tagging `v*` publishes an image to GHCR.

## Status and limitations (read this)

| Area | State |
|---|---|
| Auth, upload, async parsing, profile | Implemented |
| GitHub analysis (public repos, signals) | Implemented. No OAuth; private repos unsupported |
| Hybrid RAG, Evidence Engine, scoring | Implemented |
| LangGraph agent graph, roadmap, interviews | Implemented |
| Reranking (cross-encoder) | Not implemented; results are RRF-fused only |
| OCR for scanned PDFs | Not implemented; routed to `needs_review` |
| Retrieval/LLM evaluation datasets | Not built, so **no accuracy numbers are claimed** |
| HPA | Scales on CPU, not queue depth (KEDA would be the next step) |
| Postgres on Kubernetes | Single pod, for demos; use a managed database in production |
| Observability (OpenTelemetry/Prometheus) | Not implemented; analysis runs store an agent trace |

Evidence scoring is keyword-grounded: it will miss skills described without their common names and can credit a passing mention. It is a transparent heuristic, not a measured classifier.

## License

MIT
