import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from university_recommender.recommendations import (
    FixtureRetriever,
    InvalidModelResponse,
    NRPClient,
    StudentPreferences,
    build_queries,
    recommend,
)


DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
PREFERENCES = StudentPreferences(
    interests=("Artificial intelligence", "Machine learning"),
    academic_goals=("Prepare for applied AI work",),
    preferred_major="Computer Science",
    universities=("CSUF", "CSULB"),
)

EXAMPLE_FINDINGS = [
    {
        "text": (
            "CSUF lists an Artificial Intelligence and Machine Learning concentration "
            "and courses such as CPSC 481 Artificial Intelligence and CPSC 483 "
            "Introduction to Machine Learning."
        ),
        "evidence_ids": ["E1"],
    },
    {
        "text": (
            "CSULB lists CECS 451 Artificial Intelligence, CECS 457 Applied Machine "
            "Learning, and CECS 458 Deep Learning."
        ),
        "evidence_ids": ["E2"],
    },
    {"text": "The CSUF record reports 120 total units.", "evidence_ids": ["E1"]},
]
EXAMPLE_LIMITATION = "The CSULB record does not list a total, so a credit-load comparison is unavailable."



class FakeLLM:
    def __init__(self, findings=None, limitations=""):
        self.calls = []
        self.findings = EXAMPLE_FINDINGS if findings is None else findings
        self.limitations = limitations

    def complete(self, *, system, user):
        self.calls.append(json.loads(user))
        return json.dumps({"findings": self.findings, "limitations": self.limitations})


class RecordingRetriever:
    def __init__(self):
        self.fixture = FixtureRetriever(DATA_DIR)
        self.calls = []

    def search(self, query):
        self.calls.append(query)
        return self.fixture.search(query)


class RecommendationTests(unittest.TestCase):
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

    def test_retrieves_both_campuses_and_renders_local_citations(self):
        retriever = RecordingRetriever()
        llm = FakeLLM(limitations=EXAMPLE_LIMITATION)
        result = recommend(PREFERENCES, retriever, llm)

        self.assertEqual(tuple(retriever.calls), build_queries(PREFERENCES))
        excerpts = llm.calls[0]["evidence"]
        self.assertEqual([item["university"] for item in excerpts], ["CSU Fullerton", "CSU Long Beach"])
        self.assertIsNone(json.loads(excerpts[1]["catalog_excerpt"])["total_units"])
        self.assertEqual(result.findings[0].citations[0].chunk_id, "csu-fullerton-bs-computer-science-2026-2027")
        self.assertEqual(result.findings[1].citations[0].chunk_id, "csu-long-beach-bs-computer-science-2026-2027")
        self.assertIn("CSU Long Beach, Computer Science, 2026-2027", result.render())
        self.assertIn("Local catalog record", result.render())
        self.assertIn(EXAMPLE_LIMITATION, result.render())
        self.assertNotIn("https://", result.render())

    def test_unknown_citation_is_rejected(self):
        llm = FakeLLM([{"text": "Unsupported claim.", "evidence_ids": ["E9"]}])
        with self.assertRaisesRegex(InvalidModelResponse, "unknown evidence ID"):
            recommend(PREFERENCES, FixtureRetriever(DATA_DIR), llm)

    def test_uncited_claim_and_model_link_are_rejected(self):
        for finding in (
            {"text": "Unsupported claim.", "evidence_ids": []},
            {"text": "See [catalog](https://example.edu).", "evidence_ids": ["E1"]},
        ):
            with self.subTest(finding=finding):
                with self.assertRaises(InvalidModelResponse):
                    recommend(PREFERENCES, FixtureRetriever(DATA_DIR), FakeLLM([finding]))

    def test_partial_evidence_names_the_missing_campus(self):
        preferences = StudentPreferences((), (), "Computer Science", ("CSUF", "UCLA"))
        llm = FakeLLM(EXAMPLE_FINDINGS[:1])
        result = recommend(preferences, FixtureRetriever(DATA_DIR), llm)
        self.assertEqual(len(result.findings), 1)
        self.assertEqual(len(llm.calls[0]["evidence"]), 1)
        self.assertIn("No catalog evidence was retrieved for Computer Science at UCLA.", result.limitations)
        self.assertEqual(llm.calls[0]["retrieval_limitations"], list(result.limitations))

    def test_no_evidence_skips_the_model(self):
        preferences = StudentPreferences((), (), "Physics", ("CSUF", "CSULB"))
        llm = FakeLLM()
        result = recommend(preferences, FixtureRetriever(DATA_DIR), llm)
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
