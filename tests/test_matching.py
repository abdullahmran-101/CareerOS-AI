"""
Run: python manage.py test tests
SimpleTestCase classes need no database. AnalysisPipelineTests needs Postgres
with pgvector (docker compose / CI provide it) and uses whichever embedding
provider is available, since the relevance gate is keyword-based.
"""

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings

from ai.embeddings.service import embed_batch
from ai.llm.gateway import _heuristic_evaluation, generate_interview_questions, generate_roadmap
from apps.documents.models import Document, DocumentChunk
from apps.jobs.models import JobDescription, JobRequirement
from apps.matching.engine import assess_requirements, compute_readiness
from apps.profiles.skills import canonical_skill_name, get_or_create_skill, text_mentions_skill

User = get_user_model()


class SkillNamingTests(SimpleTestCase):
    def test_aliases_are_canonicalized(self):
        self.assertEqual(canonical_skill_name("k8s"), "Kubernetes")
        self.assertEqual(canonical_skill_name(" Postgres "), "PostgreSQL")
        self.assertEqual(canonical_skill_name("Unknown Tool"), "Unknown Tool")

    def test_mention_detection_respects_word_boundaries(self):
        self.assertTrue(text_mentions_skill("Deployed on k8s with helm", "Kubernetes"))
        self.assertTrue(text_mentions_skill("Built models in PyTorch", "PyTorch"))
        self.assertFalse(text_mentions_skill("Used torchvision only", "PyTorch"))
        self.assertFalse(text_mentions_skill("No relevant content here", "Docker"))


class ReadinessMathTests(SimpleTestCase):
    def _item(self, skill, weight, score, level, sources):
        return {"skill": skill, "importance": "high", "weight": weight, "score": score,
                "level": level, "independent_sources": sources, "resume_mentions": 1, "evidence": []}

    def test_weighted_readiness_and_gaps(self):
        report = compute_readiness([
            self._item("A", 3, 1.0, "verified", 2),
            self._item("B", 1, 0.0, "missing", 0),
        ])
        self.assertEqual(report["readiness"], 75.0)
        self.assertEqual(report["gaps"][0]["skill"], "B")
        self.assertEqual(report["gaps"][0]["points_available"], 25.0)
        self.assertEqual([p["skill"] for p in report["path_to_target"]], ["B"])

    def test_no_requirements_is_zero(self):
        self.assertEqual(compute_readiness([])["readiness"], 0.0)

    def test_perfect_score_has_empty_path(self):
        report = compute_readiness([self._item("A", 3, 1.0, "verified", 2)])
        self.assertEqual(report["readiness"], 100.0)
        self.assertEqual(report["path_to_target"], [])


@override_settings(LLM_API_KEY="")
class HeuristicGenerationTests(SimpleTestCase):
    def test_roadmap_targets_gaps_with_publishable_deliverables(self):
        gaps = [{"skill": "Kubernetes", "importance": "high", "reason": "x"}, {"skill": "AWS", "importance": "low", "reason": "y"}]
        roadmap = generate_roadmap("Senior AI Engineer", gaps, ["ResearchForge"])
        self.assertEqual(roadmap["method"], "heuristic")
        self.assertEqual(len(roadmap["weeks"]), 2)
        self.assertIn("ResearchForge", roadmap["project_recommendation"])

    def test_questions_reference_projects_and_gaps(self):
        qs = generate_interview_questions("Role", ["ResearchForge"], [{"skill": "Kubernetes"}], [{"skill": "Python"}])
        text = " ".join(q["question"] for q in qs)
        self.assertIn("ResearchForge", text)
        self.assertIn("Kubernetes", text)

    def test_longer_structured_answer_scores_deeper(self):
        short = _heuristic_evaluation("I would use it.", "Kubernetes")
        long_answer = ("I would deploy it on Kubernetes because it gives rolling updates. The trade-off is operational "
                       "complexity, so I would monitor latency, test failure scenarios and scale workers with a queue. ") * 3
        long = _heuristic_evaluation(long_answer, "Kubernetes")
        self.assertGreater(long["scores"]["depth"], short["scores"]["depth"])
        self.assertGreater(long["scores"]["architecture_thinking"], short["scores"]["architecture_thinking"])
        self.assertEqual(long["method"], "heuristic")


class AnalysisPipelineTests(TestCase):
    def test_evidence_levels_and_readiness(self):
        user = User.objects.create_user("tester", password="pw-12345-abc")
        resume = Document.objects.create(owner=user, document_type="resume", status="completed")
        repo = Document.objects.create(owner=user, document_type="github_repo", status="completed",
                                       source_url="https://github.com/a/b")
        rows = [
            (resume, "experience", "Built APIs with Python and Django. Used Kubernetes once."),
            (repo, "readme", "A Django service written in Python using Celery workers."),
            (repo, "dependencies", "Dependencies: django, celery, redis"),
        ]
        vectors = embed_batch([r[2] for r in rows])
        for i, ((doc, section, content), vec) in enumerate(zip(rows, vectors)):
            DocumentChunk.objects.create(document=doc, section=section, content=content, order=i,
                                         embedding=vec, metadata={"candidate_id": user.id})

        job = JobDescription.objects.create(owner=user, raw_text="x", status="completed")
        for name, importance in [("Python", "high"), ("Kubernetes", "high"), ("Docker", "low")]:
            JobRequirement.objects.create(job=job, skill=get_or_create_skill(name), importance=importance)

        by_skill = {i["skill"]: i for i in assess_requirements(user.id, job)}
        self.assertEqual(by_skill["Python"]["level"], "verified")       # resume + independent repo
        self.assertEqual(by_skill["Kubernetes"]["level"], "claimed_only")  # CV only
        self.assertEqual(by_skill["Docker"]["level"], "missing")        # nowhere

        report = compute_readiness(list(by_skill.values()))
        self.assertGreater(report["readiness"], 0)
        self.assertLess(report["readiness"], 100)
        self.assertEqual(report["gaps"][0]["skill"], "Kubernetes")      # biggest weighted shortfall
