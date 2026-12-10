import unittest
from unittest.mock import patch

from university_recommender.chroma_retriever import ChromaRetriever
from university_recommender.recommendations import CatalogHit, SearchQuery
from university_recommender.retrieval import RetrievedChunk


@patch("university_recommender.chroma_retriever.retrieve_relevant_chunks")
class ChromaRetrieverTests(unittest.TestCase):
    def test_translates_each_campus_to_its_index_name(self, retrieve):
        retrieve.return_value = []
        for name, indexed_name in (
            ("CSUF", "California State University, Fullerton"),
            ("CSU Fullerton", "California State University, Fullerton"),
            ("CSULB", "Csulb"),
            ("CSU Long Beach", "Csulb"),
            ("CPP", "California State Polytechnic University, Pomona"),
            ("cal poly pomona", "California State Polytechnic University, Pomona"),
        ):
            with self.subTest(name=name):
                retrieve.reset_mock()
                ChromaRetriever().search(SearchQuery("degree requirements", name, "CS"))
                retrieve.assert_called_once_with(
                    query="degree requirements", universities=[indexed_name]
                )

    def test_converts_hits_without_reordering_or_mutating_metadata(self, retrieve):
        metadata = {
            "university": "California State University, Fullerton",
            "record_type": "degree_program",
            "major": "Computer Science",
            "source_url": "local_html_catalog",
        }
        retrieve.return_value = [
            RetrievedChunk("other", "Engineering excerpt", {**metadata, "major": "Engineering"}, 0.05),
            RetrievedChunk("z", "First excerpt", metadata, 0.1),
            RetrievedChunk("a", "Second excerpt", metadata, 0.2),
        ]

        hits = ChromaRetriever().search(SearchQuery("degree requirements", "CSU Fullerton", "Computer Science"))

        expected_metadata = {**metadata, "university": "CSU Fullerton"}
        self.assertEqual(hits, [
            CatalogHit("z", "First excerpt", expected_metadata),
            CatalogHit("a", "Second excerpt", expected_metadata),
        ])
        self.assertEqual(metadata["university"], "California State University, Fullerton")

    def test_empty_results(self, retrieve):
        retrieve.return_value = []
        self.assertEqual(ChromaRetriever().search(SearchQuery("degree requirements", "CSULB", "CS")), [])

    def test_rejects_wrong_or_missing_campus(self, retrieve):
        retrieve.return_value = [
            RetrievedChunk("other", "Wrong campus", {"university": "CSUF"}, 0.1),
            RetrievedChunk("unknown", "No campus", {}, 0.2),
            RetrievedChunk("match", "Matching campus", {"university": "Csulb"}, 0.3),
        ]

        hits = ChromaRetriever().search(SearchQuery("degree requirements", "CSULB", "CS"))
        self.assertEqual(hits, [CatalogHit("match", "Matching campus", {"university": "CSULB"})])

    def test_major_ignores_capitalization_and_extra_whitespace(self, retrieve):
        metadata = {
            "university": "Csulb",
            "record_type": "degree_program",
            "major": "  COMPUTER   science ",
        }
        retrieve.return_value = [RetrievedChunk("cs", "Degree excerpt", metadata, 0.1)]

        hits = ChromaRetriever().search(SearchQuery("degree requirements", "CSULB", " computer Science "))

        self.assertEqual(hits, [CatalogHit("cs", "Degree excerpt", {**metadata, "university": "CSULB"})])

    def test_no_matching_degree_major_returns_empty_results(self, retrieve):
        metadata = {"university": "Csulb", "record_type": "degree_program"}
        retrieve.return_value = [
            RetrievedChunk("engineering", "Engineering", {**metadata, "major": "Engineering"}, 0.1),
            RetrievedChunk("physics", "Physics", {**metadata, "major": "Physics"}, 0.2),
            RetrievedChunk("chemistry", "Chemistry", {**metadata, "major": "Chemistry"}, 0.3),
            RetrievedChunk("missing", "No major", metadata, 0.4),
        ]

        hits = ChromaRetriever().search(SearchQuery("degree requirements", "CSULB", "Computer Science"))

        self.assertEqual(hits, [])

    def test_course_evidence_does_not_require_a_major(self, retrieve):
        metadata = {"university": "Csulb", "record_type": "course"}
        retrieve.return_value = [RetrievedChunk("ai", "Artificial Intelligence", metadata, 0.1)]

        hits = ChromaRetriever().search(SearchQuery("AI courses", "CSULB", "Computer Science"))

        self.assertEqual(hits, [CatalogHit("ai", "Artificial Intelligence", {**metadata, "university": "CSULB"})])
