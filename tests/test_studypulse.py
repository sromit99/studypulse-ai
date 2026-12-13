import json
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

from app.nlp.engine import (
    answer_question,
    compute_tfidf_vectors,
    cosine_similarity,
    extract_keywords,
    generate_flashcards,
    generate_quiz,
    split_sentences,
    textrank_summarize,
    tokenize,
)

SAMPLE_TEXT = (
    "Machine learning is a subfield of artificial intelligence that learns patterns from data. "
    "Supervised learning uses labeled datasets to train models for classification and regression tasks. "
    "Linear regression predicts continuous target values by minimizing mean squared error. "
    "Logistic regression uses the sigmoid function to output probabilities between zero and one. "
    "Overfitting occurs when a model memorizes noise and performs poorly on unseen test data. "
    "Regularization techniques penalize large weights to prevent overfitting in complex models."
)


class TestStudyPulseNLP(unittest.TestCase):
    def test_split_sentences_and_tokenize(self):
        sents = split_sentences("Short. Machine learning enables systems to learn from data! Is it useful?")
        self.assertEqual(len(sents), 1)
        tokens = tokenize("The quick brown machine learning model is fast", remove_stopwords=True)
        self.assertNotIn("the", tokens)
        self.assertIn("machine", tokens)
        self.assertIn("learning", tokens)

    def test_tfidf_and_cosine_similarity(self):
        docs = [
            tokenize("machine learning supervised classification"),
            tokenize("machine learning regression models"),
            tokenize("operating systems virtual memory paging"),
        ]
        vecs, idf = compute_tfidf_vectors(docs)
        self.assertIn("machine", idf)
        sim_related = cosine_similarity(vecs[0], vecs[1])
        sim_unrelated = cosine_similarity(vecs[0], vecs[2])
        self.assertGreater(sim_related, sim_unrelated)
        self.assertEqual(cosine_similarity({}, vecs[0]), 0.0)

    def test_textrank_summarize_with_sources(self):
        res = textrank_summarize(SAMPLE_TEXT, num_sentences=3)
        self.assertEqual(len(res["summary"]), 3)
        self.assertEqual(len(res["summary_sources"]), 3)
        indices = [s["sentence_index"] for s in res["summary_sources"]]
        self.assertEqual(indices, sorted(indices))
        self.assertGreater(res["stats"]["compression_percent"], 0)
        self.assertTrue(len(res["keywords"]) > 0)

    def test_textrank_empty_input(self):
        res = textrank_summarize("   ", num_sentences=3)
        self.assertEqual(res["summary"], [])
        self.assertEqual(res["stats"]["original_sentences"], 0)

    def test_extract_keywords_bigrams(self):
        text = (
            "Neural networks learn representations from data. "
            "Deep neural networks use multiple hidden layers to extract features."
        )
        kws = extract_keywords(text, top_k=10)
        terms = [k["term"] for k in kws]
        self.assertIn("neural networks", terms)

    def test_flashcards_generation_and_sources(self):
        cards = generate_flashcards(SAMPLE_TEXT, count=4)
        self.assertGreater(len(cards), 0)
        for card in cards:
            self.assertIn("front", card)
            self.assertIn("back", card)
            self.assertIn("tag", card)
            self.assertGreaterEqual(card["source_sentence"], 1)

    def test_quiz_generation_and_sources(self):
        quiz = generate_quiz(SAMPLE_TEXT, count=3)
        self.assertGreater(len(quiz), 0)
        for q in quiz:
            self.assertEqual(len(q["options"]), 4)
            self.assertIn(q["correct_index"], range(4))
            self.assertGreaterEqual(q["source_sentence"], 1)

    def test_semantic_qa_with_source_references(self):
        answers = answer_question(SAMPLE_TEXT, "How do we prevent overfitting?", top_k=2)
        self.assertGreater(len(answers), 0)
        top = answers[0]
        self.assertIn("overfitting", top["passage"].lower())
        self.assertIn("source_sentence", top)
        self.assertIn("source_ref", top)
        self.assertIn("overfitting", top["matched_terms"])
        self.assertEqual(answer_question(SAMPLE_TEXT, "   "), [])


class TestStudyPulseAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = 8777
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(cls.port)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        for _ in range(30):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{cls.port}/api/health") as r:
                    if r.status == 200:
                        return
            except Exception:
                time.sleep(0.25)
        raise RuntimeError("Uvicorn test server failed to start")

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.proc.wait()

    def _req(self, path, method="GET", body=None):
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode())

    def test_health_and_samples(self):
        status, health = self._req("/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")

        status, samples = self._req("/api/sample-notes")
        self.assertEqual(status, 200)
        self.assertIn("ml_basics", samples)

    def test_analyze_and_ask_endpoints(self):
        status, data = self._req(
            "/api/analyze",
            method="POST",
            body={"text": SAMPLE_TEXT, "summary_sentences": 3, "flashcard_count": 4, "quiz_count": 3},
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(data["summary_sources"]), 3)
        self.assertGreater(len(data["flashcards"]), 0)
        self.assertGreater(len(data["quiz"]), 0)

        status, ans = self._req(
            "/api/ask",
            method="POST",
            body={"text": SAMPLE_TEXT, "question": "What is logistic regression?", "top_k": 2},
        )
        self.assertEqual(status, 200)
        self.assertGreater(len(ans["answers"]), 0)
        self.assertIn("source_ref", ans["answers"][0])

    def test_validation_error_on_short_text(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._req("/api/analyze", method="POST", body={"text": "too short"})
        self.assertEqual(ctx.exception.code, 422)


if __name__ == "__main__":
    unittest.main()
