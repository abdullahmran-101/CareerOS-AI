# Getting Started

## 1. Prerequisites

Docker Desktop (running) and Git. Check: `docker --version`, `docker compose version`.

## 2. Run locally

```powershell
cd careeros
copy .env.example .env
docker compose up --build
```

First build takes a few minutes. Healthy logs show: Postgres `ready to accept connections`, Django `Starting development server at http://0.0.0.0:8000/`, Celery `ready`.

Open **http://localhost:8000**.

## 3. Try the full flow in the UI

1. **Register** (top card).
2. **Upload a CV** (PDF/DOCX/TXT, type "Resume/CV"). Status goes queued, parsing, extracting, embedding, completed.
3. **Analyze a GitHub repo**: e.g. one of your own public repos as `owner/repo`.
4. **Paste a job description** and click Parse job. Use words like "required" / "nice to have"; they set requirement weights.
5. Click **Verify claims** to see each CV claim's evidence strength.
6. **Run analysis**: readiness %, per-requirement evidence, "Why not 90%?", roadmap.
7. **Start mock interview** and answer the questions.

Re-run the analysis after adding another repo to see readiness history.

## 4. Optional extras

| Want | Do |
|---|---|
| Real LLM extraction/roadmap/interview scoring | Put an API key in `.env` as `LLM_API_KEY`, then `docker compose up -d --force-recreate` |
| Higher GitHub rate limit (60 to 5000/hr) | Set `GITHUB_TOKEN` in `.env` (token with no scopes) |
| Real semantic embeddings | Uncomment `sentence-transformers` in `requirements.txt`, rebuild (large download: pulls torch) |

## 5. Verify everything

```powershell
docker compose exec web python manage.py test tests
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web python manage.py createsuperuser   # then http://localhost:8000/admin/
```

If `makemigrations --check` reports changes, run `docker compose exec web python manage.py makemigrations`, commit the generated files, and tell me what it produced.

## 6. API with curl (token auth)

```powershell
curl -X POST http://localhost:8000/api/auth/register/ -H "Content-Type: application/json" -d "{\"username\":\"jane\",\"email\":\"j@x.com\",\"password\":\"a-strong-password-123\"}"
# copy the "token" from the response, then:
curl http://localhost:8000/api/profile/me/ -H "Authorization: Token PASTE_TOKEN"
curl -X POST http://localhost:8000/api/documents/ -H "Authorization: Token PASTE_TOKEN" -F "file=@C:\path\resume.pdf" -F "document_type=resume"
```

## 7. Push to GitHub

```powershell
git init
git add .
git commit -m "CareerOS AI: evidence-driven career readiness platform"
git branch -M main
git remote add origin https://github.com/<you>/careeros.git
git push -u origin main
```

`.env` is git-ignored, so no secrets are pushed. CI (`.github/workflows/ci.yml`) runs lint, migration-sync check and tests against Postgres+pgvector on every push. To publish a container image to GHCR: `git tag v0.1.0 && git push origin v0.1.0`.

## 8. Deploy on Kubernetes

Local (Docker Desktop): follow `infrastructure/kubernetes/README.md`. UI at `http://localhost/`.

Cloud cluster: push the image (GHCR tag above), change `image:` in `05-migrate-job.yaml`, `06-web.yaml`, `07-worker.yaml` to `ghcr.io/<you>/careeros:<tag>` with `imagePullPolicy: Always`, prefer a managed Postgres (set `POSTGRES_HOST` in the ConfigMap, skip `03-postgres.yaml`), use S3-style storage instead of the shared media volume, and add an Ingress + TLS.

## 9. If something breaks

Send me the exact command, the full error output, and `docker compose ps`. Most likely first-run failures are in `migrate` (paste the traceback) or in `pip install` (langgraph/whitenoise versions).
