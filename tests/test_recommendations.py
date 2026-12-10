import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from university_recommender.recommendations import (
    CatalogHit,
    FixtureRetriever,
    InvalidModelResponse,
    NRPClient,
    StudentPreferences,
    build_queries,
    recommend,
)


DATA_DIR = Path(__file__).resolve().parent / "fixtures" / "catalog"
PREFERENCES = StudentPreferences(
    interests=("Artificial intelligence", "Machine learning"),
    academic_goals=("Prepare for applied AI work",),
    preferred_major="Computer Science",
    universities=("CSUF", "CSULB"),
)

EXAMPLE_FINDINGS = [
    {"text": "CSUF lists CPSC 481 Artificial Intelligence.", "evidence_ids": ["E1"]},
    {"text": "CSULB lists CECS 457 Applied Machine Learning.", "evidence_ids": ["E2"]},
]
EXAMPLE_LIMITATION = "The excerpts do not establish which courses are required."


class FakeLLM:
    def __init__(self, findings=None, limitations=""):
        self.calls = []
        self.findings = EXAMPLE_FINDINGS if findings is None else findings
        self.limitations = limitations

    def complete(self, *, system, user):
        self.calls.append(json.loads(user))
        return json.dumps({"findings": self.findings, "limitations": self.limitations})


class RecommendationTests(unittest.TestCase):
    def setUp(self):
        self.retriever = FixtureRetriever(DATA_DIR)

    def test_queries_normalize_campuses_and_include_preferences(self):
        preferences = StudentPreferences(
            ("  Artificial intelligence ",), (" Build   useful models ",),
            " Computer Science ", ("CSUF", "csu fullerton", "CSULB"),
        )
        queries = build_queries(preferences)
        self.assertEqual([query.university for query in queries], ["CSU Fullerton", "CSU Long Beach"])
        self.assertEqual(
            queries[0].text,
            "CSU Fullerton. Computer Science Bachelor of Science degree and course requirements. "
            "Interests: Artificial intelligence. Academic goals: Build useful models",
        )
        self.assertEqual(queries, build_queries(preferences))

    def test_recommendation_sends_evidence_guardrails_to_the_model(self):
        llm = FakeLLM()
        with patch.object(llm, "complete", wraps=llm.complete) as complete:
            recommend(PREFERENCES, self.retriever, llm)

        complete.assert_called_once()
        prompt = " ".join(complete.call_args.kwargs["system"].split())
        for instruction in (
            "listed in the retrieved catalog record",
            "without classifying them as core, elective, required, or optional",
            "Do not infer current availability, course difficulty, or detailed content from titles alone",
            "End the findings with a short, qualified recommendation tied to the student's interests and the retrieved evidence",
            "If the evidence supports a distinction, explain which university to investigate first and why",
            "acknowledge the alternative's relevant strengths",
            "do not invent information to force a recommendation",
            "available excerpts do not establish which program is objectively better",
            "Do not count examples to claim that one program has more AI/ML courses than another",
            "A named concentration does not establish its requirements",
            "does not establish whether one exists; do not infer its absence",
            "Explain what the excerpts cannot establish in the limitations",
            "Cite the supplied evidence ID or IDs that support each finding, including the recommendation",
        ):
            with self.subTest(instruction=instruction):
                self.assertIn(instruction, prompt)

    def test_retrieves_both_campuses_and_renders_local_citations(self):
        llm = FakeLLM(limitations=EXAMPLE_LIMITATION)
        with patch.object(self.retriever, "search", wraps=self.retriever.search) as search:
            result = recommend(PREFERENCES, self.retriever, llm)

        self.assertEqual(tuple(call.args[0] for call in search.call_args_list), build_queries(PREFERENCES))
        excerpts = llm.calls[0]["evidence"]
        self.assertEqual([item["university"] for item in excerpts], ["CSU Fullerton", "CSU Long Beach"])
        for excerpt in excerpts:
            self.assertNotIn("total_units", json.loads(excerpt["catalog_excerpt"]))
        self.assertEqual(result.findings[0].citations[0].chunk_id, "csu-fullerton-bs-computer-science-2026-2027")
        self.assertEqual(result.findings[1].citations[0].chunk_id, "csu-long-beach-bs-computer-science-2026-2027")
        rendered = result.render()
        self.assertIn("CSU Long Beach, Computer Science, 2026-2027", rendered)
        self.assertIn("Local catalog record", rendered)
        self.assertIn(EXAMPLE_LIMITATION, rendered)
        self.assertNotIn("https://", rendered)

    def test_chroma_context_omits_totals_without_changing_evidence_or_citations(self):
        hits = {}
        for campus, total, course in (
            ("CSU Fullerton", 121, "CPSC 481 Artificial Intelligence"),
            ("CSU Long Beach", 120, "CECS 457 Applied Machine Learning"),
        ):
            hits[campus] = CatalogHit(
                chunk_id=f"{campus}-cs",
                text=f"Catalog Year: 2026-2027 | Total Units: {total}\nElective Courses: {course}",
                metadata={
                    "university": campus,
                    "major": "Computer Science",
                    "catalog_year": "2026-2027",
                    "source_url": "https://example.edu/catalog",
                    "total_units": total,
                },
            )
        llm = FakeLLM()
        with patch.object(self.retriever, "search", side_effect=lambda query: [hits[query.university]]):
            result = recommend(PREFERENCES, self.retriever, llm)

        evidence = llm.calls[0]["evidence"]
        self.assertEqual(len(evidence), 2)
        for item, finding in zip(evidence, result.findings):
            hit = hits[item["university"]]
            total = hit.metadata["total_units"]
            self.assertNotIn(str(total), json.dumps(item))
            self.assertEqual(
                item["catalog_excerpt"],
                hit.text.replace(f" | Total Units: {total}", ""),
            )
            self.assertIn(f"Total Units: {total}", hit.text)
            self.assertEqual(finding.citations[0].chunk_id, hit.chunk_id)
            self.assertEqual(finding.citations[0].source_url, hit.metadata["source_url"])

    def test_unknown_citation_is_rejected(self):
        llm = FakeLLM([{"text": "Unsupported claim.", "evidence_ids": ["E9"]}])
        with self.assertRaisesRegex(InvalidModelResponse, "unknown evidence ID"):
            recommend(PREFERENCES, self.retriever, llm)

    def test_uncited_claim_and_model_link_are_rejected(self):
        for finding in (
            {"text": "Unsupported claim.", "evidence_ids": []},
            {"text": "See [catalog](https://example.edu).", "evidence_ids": ["E1"]},
        ):
            with self.subTest(finding=finding):
                with self.assertRaises(InvalidModelResponse):
                    recommend(PREFERENCES, self.retriever, FakeLLM([finding]))

    def test_partial_evidence_names_the_missing_campus(self):
        preferences = StudentPreferences((), (), "Computer Science", ("CSUF", "UCLA"))
        llm = FakeLLM(EXAMPLE_FINDINGS[:1])
        result = recommend(preferences, self.retriever, llm)
        self.assertEqual(len(result.findings), 1)
        self.assertEqual(len(llm.calls[0]["evidence"]), 1)
        self.assertIn("No catalog evidence was retrieved for Computer Science at UCLA.", result.limitations)
        self.assertEqual(llm.calls[0]["retrieval_limitations"], list(result.limitations))

    def test_no_evidence_skips_the_model(self):
        preferences = StudentPreferences((), (), "Physics", ("CSUF", "CSULB"))
        llm = FakeLLM()
        result = recommend(preferences, self.retriever, llm)
        self.assertFalse(llm.calls)
        self.assertFalse(result.findings)
        self.assertEqual(len(result.limitations), 2)

    def test_nrp_chat_request_uses_environment_key_and_model(self):
        response = io.BytesIO(b'{"choices":[{"message":{"content":"example response"}}]}')
        with patch.dict("os.environ", {
            "NRP_API_KEY": "test-key",
            "NRP_BASE_URL": "https://ellm.nrp-nautilus.io/v1",
        }):
            with patch("university_recommender.recommendations.urlopen", return_value=response) as opener:
                self.assertEqual(NRPClient().complete(system="system message", user="user message"), "example response")
        request = opener.call_args.args[0]
        self.assertEqual(request.full_url, "https://ellm.nrp-nautilus.io/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        payload = json.loads(request.data)
        self.assertEqual(payload["model"], "gpt-oss")
        self.assertEqual([message["role"] for message in payload["messages"]], ["system", "user"])

    def test_nrp_reports_missing_key_without_a_request(self):
        with patch.dict("os.environ", {"NRP_API_KEY": ""}):
            with patch("university_recommender.recommendations.urlopen") as opener:
                with self.assertRaisesRegex(RuntimeError, "Set NRP_API_KEY"):
                    NRPClient().complete(system="system message", user="user message")
        opener.assert_not_called()


if __name__ == "__main__":
    unittest.main()
