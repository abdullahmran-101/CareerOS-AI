"""
Run with: python manage.py test tests

These cover the deterministic parts of the pipeline (section splitting,
heuristic skill extraction) since those don't require an LLM key or network
access — exactly the parts that should never regress silently.
"""

from django.test import TestCase

from ai.llm.gateway import _extract_with_heuristics
from apps.documents.parsing import split_into_sections

SAMPLE_RESUME = """
Jane Doe
AI Engineer

Summary
Experienced backend engineer focused on RAG systems.

Experience
Built a production-grade RAG platform using Django and pgvector.

Projects
ResearchForge: a Kubernetes-deployed inference service.

Education
BSc Computer Science, State University
"""


class SectionSplittingTests(TestCase):
    def test_splits_known_sections(self):
        chunks = split_into_sections(SAMPLE_RESUME)
        sections = {c.section for c in chunks}
        self.assertIn("experience", sections)
        self.assertIn("projects", sections)
        self.assertIn("education", sections)

    def test_preserves_content_within_section(self):
        chunks = split_into_sections(SAMPLE_RESUME)
        experience_chunk = next(c for c in chunks if c.section == "experience")
        self.assertIn("RAG platform", experience_chunk.content)


class HeuristicExtractionTests(TestCase):
    def test_finds_known_skills(self):
        result = _extract_with_heuristics(SAMPLE_RESUME)
        skill_names = {c["skill"] for c in result["skill_claims"]}
        self.assertIn("Django", skill_names)
        self.assertIn("Kubernetes", skill_names)
        self.assertIn("RAG", skill_names)

    def test_no_false_positive_on_unmentioned_skill(self):
        result = _extract_with_heuristics(SAMPLE_RESUME)
        skill_names = {c["skill"] for c in result["skill_claims"]}
        self.assertNotIn("TensorFlow", skill_names)
