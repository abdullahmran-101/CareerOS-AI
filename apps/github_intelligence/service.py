"""
GitHub Intelligence (README: GitHub Intelligence module).

All engineering-depth signals here come from observable repository facts —
file presence, dependency manifests, language breakdown — fetched from the
public GitHub REST API. No LLM call in this module: the LLM's role (per the
README's design philosophy) is to *explain* a score computed from these
signals elsewhere (apps.evidence / a future scoring layer), not to invent
the score itself.

Uses unauthenticated GitHub API access by default (60 requests/hour limit,
fine for occasional manual testing). Set GITHUB_TOKEN in the environment to
raise that to 5,000/hour for real use — see settings.GITHUB_TOKEN.
"""

from __future__ import annotations

import base64
import json
import logging
import re
from dataclasses import dataclass, field

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

GITHUB_API = "https://api.github.com"


class GitHubAPIError(Exception):
    pass


def _headers() -> dict:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if settings.GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {settings.GITHUB_TOKEN}"
    return headers


def _get(path: str) -> requests.Response:
    resp = requests.get(f"{GITHUB_API}{path}", headers=_headers(), timeout=15)
    if resp.status_code == 403 and "rate limit" in resp.text.lower():
        raise GitHubAPIError("GitHub API rate limit exceeded — set GITHUB_TOKEN to raise the limit.")
    return resp


@dataclass
class RepoAnalysis:
    full_name: str
    url: str
    primary_language: str
    languages: dict
    readme_text: str
    dependency_names: list[str] = field(default_factory=list)
    engineering_signals: dict = field(default_factory=dict)


def analyze_repository(full_name: str) -> RepoAnalysis:
    """full_name is 'owner/repo', e.g. 'octocat/Hello-World'."""
    repo_resp = _get(f"/repos/{full_name}")
    if repo_resp.status_code == 404:
        raise GitHubAPIError(f"Repository not found or private: {full_name}")
    repo_resp.raise_for_status()
    repo = repo_resp.json()

    languages_resp = _get(f"/repos/{full_name}/languages")
    languages = languages_resp.json() if languages_resp.ok else {}

    readme_text = _fetch_readme(full_name)
    root_entries = _fetch_root_contents(full_name)
    dependency_names = _fetch_dependencies(full_name, root_entries)
    engineering_signals = _compute_signals(root_entries, dependency_names, readme_text)
    engineering_signals["has_ci"] = _has_workflows(full_name, root_entries)
    engineering_signals["has_k8s_manifests"] = _has_k8s(full_name, root_entries)

    return RepoAnalysis(
        full_name=full_name,
        url=repo.get("html_url", f"https://github.com/{full_name}"),
        primary_language=repo.get("language") or "",
        languages=languages,
        readme_text=readme_text,
        dependency_names=dependency_names,
        engineering_signals=engineering_signals,
    )


def _fetch_readme(full_name: str) -> str:
    resp = _get(f"/repos/{full_name}/readme")
    if not resp.ok:
        return ""
    data = resp.json()
    if data.get("encoding") == "base64":
        try:
            return base64.b64decode(data["content"]).decode("utf-8", errors="ignore")
        except Exception:  # noqa: BLE001 — malformed encoding shouldn't crash the whole analysis
            return ""
    return ""


def _fetch_root_contents(full_name: str) -> list[dict]:
    resp = _get(f"/repos/{full_name}/contents/")
    if not resp.ok:
        return []
    return resp.json() if isinstance(resp.json(), list) else []


def _fetch_dependencies(full_name: str, root_entries: list[dict]) -> list[str]:
    names_at_root = {e["name"] for e in root_entries}
    if "requirements.txt" in names_at_root:
        return _parse_requirements_txt(_fetch_file(full_name, "requirements.txt"))
    if "package.json" in names_at_root:
        return _parse_package_json(_fetch_file(full_name, "package.json"))
    if "pyproject.toml" in names_at_root:
        return _parse_pyproject_toml(_fetch_file(full_name, "pyproject.toml"))
    return []


def _fetch_file(full_name: str, path: str) -> str:
    resp = _get(f"/repos/{full_name}/contents/{path}")
    if not resp.ok:
        return ""
    data = resp.json()
    if data.get("encoding") == "base64":
        try:
            return base64.b64decode(data["content"]).decode("utf-8", errors="ignore")
        except Exception:  # noqa: BLE001
            return ""
    return ""


def _parse_requirements_txt(content: str) -> list[str]:
    names = []
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name = re.split(r"[<>=!~\[; ]", line, maxsplit=1)[0].strip()
        if name:
            names.append(name)
    return names


def _parse_package_json(content: str) -> list[str]:
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        return []
    deps = {}
    deps.update(data.get("dependencies", {}))
    deps.update(data.get("devDependencies", {}))
    return list(deps.keys())


def _parse_pyproject_toml(content: str) -> list[str]:
    # Minimal, dependency-free extraction: pull names out of a
    # `dependencies = [...]` array without a full TOML parser. Good enough
    # to surface a dependency list for the Evidence Engine; not a
    # general-purpose TOML reader.
    match = re.search(r"dependencies\s*=\s*\[(.*?)\]", content, re.DOTALL)
    if not match:
        return []
    names = []
    for entry in re.findall(r'"([^"]+)"', match.group(1)):
        name = re.split(r"[<>=!~\[; ]", entry, maxsplit=1)[0].strip()
        if name:
            names.append(name)
    return names


def _list_dir(full_name: str, path: str) -> list[dict]:
    resp = _get(f"/repos/{full_name}/contents/{path}")
    if not resp.ok:
        return []
    data = resp.json()
    return data if isinstance(data, list) else []


def _has_workflows(full_name: str, root_entries: list[dict]) -> bool:
    if ".github" not in {e["name"] for e in root_entries if e.get("type") == "dir"}:
        return False
    return any(e["name"] == "workflows" for e in _list_dir(full_name, ".github"))


def _has_k8s(full_name: str, root_entries: list[dict]) -> bool:
    dirs = {e["name"].lower(): e["name"] for e in root_entries if e.get("type") == "dir"}
    if {"k8s", "kubernetes", "helm", "charts"} & set(dirs):
        return True
    for container in ("infrastructure", "infra", "deploy", "deployment", "deployments"):
        if container in dirs:
            names = {e["name"].lower() for e in _list_dir(full_name, dirs[container])}
            if {"k8s", "kubernetes", "helm"} & names:
                return True
    return False


def _compute_signals(root_entries: list[dict], dependency_names: list[str], readme_text: str) -> dict:
    names_at_root = {e["name"].lower() for e in root_entries}
    dirs_at_root = {e["name"].lower() for e in root_entries if e.get("type") == "dir"}
    return {
        "has_dockerfile": "dockerfile" in names_at_root,
        "has_ci": ".github" in dirs_at_root,  # workflows live under .github/workflows/, root listing is enough signal
        "has_tests": bool({"tests", "test", "__tests__", "spec"} & dirs_at_root),
        "has_k8s_manifests": bool({"k8s", "kubernetes", "infrastructure"} & dirs_at_root),
        "dependency_count": len(dependency_names),
        "readme_length_chars": len(readme_text),
        "readme_present": bool(readme_text.strip()),
    }
