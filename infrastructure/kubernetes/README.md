# Deploying CareerOS AI on Kubernetes (Docker Desktop)

This deploys the current vertical slice (auth, document upload, async
parsing, profile API) to a local Kubernetes cluster — the same cluster
that ships inside Docker Desktop, so no extra tools (minikube/kind) or
cloud account needed to get a real, working k8s deployment for a demo or
portfolio screenshot.

## Prerequisites

- Docker Desktop with **Kubernetes enabled** (Settings → Kubernetes → Enable Kubernetes → Apply & Restart)
- `kubectl` (installed automatically alongside Docker Desktop's Kubernetes)

Verify:

```powershell
kubectl config use-context docker-desktop
kubectl get nodes
```

You should see one node, `Ready`.

## 1. Build the image into Docker Desktop's local image cache

Run this from the project root (where `Dockerfile` lives):

```powershell
docker build -t careeros:latest .
```

Docker Desktop's Kubernetes shares the same image cache as `docker build`, so
`imagePullPolicy: IfNotPresent` in the manifests will find this image
without needing a registry (no Docker Hub push required for local demo use).

## 2. Create the namespace and config

```powershell
kubectl apply -f infrastructure/kubernetes/00-namespace.yaml
kubectl apply -f infrastructure/kubernetes/01-configmap.yaml
kubectl apply -f infrastructure/kubernetes/02b-media-pvc.yaml
```

## 3. Create the Secret (do this via command, not by editing the example file)

```powershell
kubectl create secret generic careeros-secret `
  --namespace=careeros `
  --from-literal=DJANGO_SECRET_KEY="$(python -c "import secrets; print(secrets.token_urlsafe(50))")" `
  --from-literal=POSTGRES_PASSWORD="careeros-demo-pw" `
  --from-literal=LLM_API_KEY="" `
  --from-literal=GITHUB_TOKEN=""
```

(If `python` isn't on PATH in PowerShell, just hardcode any random string for
`DJANGO_SECRET_KEY` instead of the `$(...)` substitution — it only needs to
be unpredictable, not cryptographically perfect, for a local demo cluster.)

`02-secret.example.yaml` in this folder documents the expected keys — don't
`kubectl apply` it directly with real values, since that risks the values
ending up committed to git if you edit it in place.

## 4. Deploy Postgres and Redis, wait for them to be ready

```powershell
kubectl apply -f infrastructure/kubernetes/03-postgres.yaml
kubectl apply -f infrastructure/kubernetes/04-redis.yaml

kubectl -n careeros rollout status statefulset/postgres
kubectl -n careeros rollout status deployment/redis
```

## 5. Run migrations (one-off Job)

```powershell
kubectl apply -f infrastructure/kubernetes/05-migrate-job.yaml
kubectl -n careeros wait --for=condition=complete job/careeros-migrate --timeout=120s
kubectl -n careeros logs job/careeros-migrate
```

You should see the usual Django "Applying ... OK" migration output.

## 6. Deploy the web and worker tiers

```powershell
kubectl apply -f infrastructure/kubernetes/06-web.yaml
kubectl apply -f infrastructure/kubernetes/07-worker.yaml

kubectl -n careeros rollout status deployment/web
kubectl -n careeros rollout status deployment/worker
```

## 7. Check everything is up

```powershell
kubectl -n careeros get pods
```

Expect: `postgres-0`, `redis-...`, 2x `web-...`, 2x `worker-...`, all
`Running` / `1/1 Ready`. The migrate Job pod will show `Completed` — that's
expected, not an error.

## 8. Open the app

Visit **http://localhost/** for the web UI (register, upload a CV, connect a repo, paste a job, run the analysis).
API base: `http://localhost/api/`.

## 8b. Or hit the API directly

Docker Desktop auto-exposes `type: LoadBalancer` Services on `localhost`:

```powershell
curl http://localhost/api/auth/register/ -X POST -H "Content-Type: application/json" -d "{\"username\":\"jane\",\"email\":\"jane@example.com\",\"password\":\"a-strong-password-123\"}"
```

If that returns a 201 with a user id, the whole cluster — Postgres, Redis,
Django, Celery worker, all running as k8s pods — is working end to end.
Continue with the same document-upload flow from `GETTING_STARTED.md`,
just against `http://localhost` instead of `http://localhost:8000`.

## 9. Useful commands while you develop against it

```powershell
kubectl -n careeros get pods -w              # watch pod status live
kubectl -n careeros logs -f deployment/web    # tail web logs
kubectl -n careeros logs -f deployment/worker # tail worker logs
kubectl -n careeros describe pod <pod-name>   # debug a crashing/pending pod
```

After changing code, rebuild and roll out the new image:

```powershell
docker build -t careeros:latest .
kubectl -n careeros rollout restart deployment/web deployment/worker
```

## 10. Tear down

```powershell
kubectl delete namespace careeros
```

Deletes everything in one shot, including the Postgres PVC data.

## What this demonstrates (for your README/portfolio writeup)

- Namespace-scoped deployment (`careeros` namespace)
- ConfigMap/Secret separation (no plaintext secrets in git)
- Stateful workload (Postgres via StatefulSet + PVC) vs. stateless workloads
  (web/worker via Deployment) — deliberately modeled differently, not
  everything jammed into Deployments
- A Job used correctly for a one-shot task (migrations) instead of baking
  `migrate` into the container's start command, which would race across
  replicas
- Readiness/liveness probes gating traffic and restarts
- A HorizontalPodAutoscaler on the worker tier (currently CPU-based — see
  the note in `07-worker.yaml` about the gap between this and the
  queue-depth-based autoscaling described in the main README, and what it
  would take to close it)

## Honest gaps vs. a real production deployment

- No Ingress/TLS — using `LoadBalancer` Services directly, fine for local
  Docker Desktop, not how you'd expose this on a real cloud cluster (you'd
  add an Ingress controller + cert-manager there).
- Postgres is a single, unbackuped pod — a real deployment uses a managed
  database service instead of running Postgres in-cluster.
- No resource-limit tuning or load testing has been done — the `resources`
  blocks are reasonable starting guesses, not measured values.
- HPA scales on CPU, not queue depth (see note above).

These are worth listing explicitly rather than glossing over if this goes in
a portfolio README — "I know what's missing for production" is a stronger
signal than pretending there's nothing missing.
