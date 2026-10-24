"""
Canonical skill naming + evidence search terms.

Every module must agree on what a skill is called, otherwise a job requirement
("Kubernetes") can never be matched against a CV claim ("k8s") or a repo README.
get_or_create_skill() normalizes names on the way in; search_terms_for() and
text_mentions_skill() define what counts as a textual mention on the way out.
"""

from __future__ import annotations

import re

from .models import Skill

_CANONICAL = {
    "k8s": "Kubernetes", "kubernetes": "Kubernetes", "pytorch": "PyTorch", "torch": "PyTorch",
    "tensorflow": "TensorFlow", "postgres": "PostgreSQL", "postgresql": "PostgreSQL",
    "js": "JavaScript", "javascript": "JavaScript", "node": "Node.js", "nodejs": "Node.js",
    "node.js": "Node.js", "next": "Next.js", "nextjs": "Next.js", "next.js": "Next.js",
    "reactjs": "React", "react": "React", "golang": "Go", "python": "Python", "django": "Django",
    "docker": "Docker", "aws": "AWS", "gcp": "GCP", "azure": "Azure", "rag": "RAG", "mlops": "MLOps",
    "langchain": "LangChain", "langgraph": "LangGraph", "fastapi": "FastAPI", "redis": "Redis",
    "celery": "Celery", "pgvector": "pgvector", "opencv": "OpenCV", "sql": "SQL",
}

_SEARCH_TERMS = {
    "Kubernetes": ["kubernetes", "k8s", "kubectl", "helm"],
    "Docker": ["docker", "dockerfile", "docker-compose"],
    "PyTorch": ["pytorch", "torch"],
    "TensorFlow": ["tensorflow", "keras"],
    "RAG": ["rag", "retrieval-augmented", "retrieval augmented", "chromadb", "pgvector", "faiss",
            "pinecone", "weaviate", "langchain", "llamaindex"],
    "MLOps": ["mlops", "mlflow", "kubeflow", "model serving", "model deployment", "dvc"],
    "AWS": ["aws", "amazon web services", "boto3", "s3", "ec2", "sagemaker"],
    "GCP": ["gcp", "google cloud"],
    "PostgreSQL": ["postgresql", "postgres", "psycopg"],
    "React": ["react", "jsx"],
    "OpenCV": ["opencv", "cv2"],
    "Node.js": ["node.js", "nodejs"],
}


def canonical_skill_name(name: str) -> str:
    cleaned = (name or "").strip()
    return _CANONICAL.get(cleaned.lower(), cleaned)


def get_or_create_skill(name: str) -> Skill:
    canonical = canonical_skill_name(name)
    existing = Skill.objects.filter(name__iexact=canonical).first()
    return existing or Skill.objects.create(name=canonical)


def search_terms_for(skill_name: str) -> list[str]:
    canonical = canonical_skill_name(skill_name)
    return _SEARCH_TERMS.get(canonical, [canonical.lower()])


def text_mentions_skill(text: str, skill_name: str) -> bool:
    lowered = (text or "").lower()
    for term in search_terms_for(skill_name):
        if re.search(rf"(?<![a-z0-9]){re.escape(term)}(?![a-z0-9])", lowered):
            return True
    return False
