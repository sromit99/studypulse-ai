import unittest

from app.nlp.engine import (
    answer_question,
    compute_tfidf_vectors,
    cosine_similarity,
    extract_keywords,
    generate_flashcards,
    generate_quiz,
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
    def test_tfidf_and_cosine_similarity(self):
        docs = [
            tokenize("machine learning supervised classification"),
            tokenize("machine learning regression models"),
            tokenize("operating systems virtual memory paging"),
        ]
        vecs, _ = compute_tfidf_vectors(docs)
        sim_related = cosine_similarity(vecs[0], vecs[1])
        sim_unrelated = cosine_similarity(vecs[0], vecs[2])
        self.assertGreater(sim_related, sim_unrelated)

    def test_textrank_summarize(self):
        res = textrank_summarize(SAMPLE_TEXT, num_sentences=3)
        self.assertEqual(len(res["summary"]), 3)
        self.assertGreater(res["stats"]["compression_percent"], 0)
        self.assertTrue(len(res["keywords"]) > 0)

    def test_flashcards_generation(self):
        cards = generate_flashcards(SAMPLE_TEXT, count=4)
        self.assertGreater(len(cards), 0)
        for card in cards:
            self.assertIn("front", card)
            self.assertIn("back", card)
            self.assertIn("tag", card)

    def test_quiz_generation(self):
        quiz = generate_quiz(SAMPLE_TEXT, count=3)
        self.assertGreater(len(quiz), 0)
        for q in quiz:
            self.assertEqual(len(q["options"]), 4)
            self.assertIn(q["correct_index"], range(4))

    def test_semantic_qa(self):
        answers = answer_question(SAMPLE_TEXT, "How do we prevent overfitting?", top_k=2)
        self.assertGreater(len(answers), 0)
        self.assertIn("overfitting", answers[0]["passage"].lower())


if __name__ == "__main__":
    unittest.main()
