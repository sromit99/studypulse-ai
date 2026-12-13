import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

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
from app.utils.file_parser import FileParseError, MAX_UPLOAD_BYTES, extract_text_from_bytes

SAMPLE_TEXT = (
    "Machine learning is a subfield of artificial intelligence that learns patterns from data. "
    "Supervised learning uses labeled datasets to train models for classification and regression tasks. "
    "Linear regression predicts continuous target values by minimizing mean squared error. "
    "Logistic regression uses the sigmoid function to output probabilities between zero and one. "
    "Overfitting occurs when a model memorizes noise and performs poorly on unseen test data. "
    "Regularization techniques penalize large weights to prevent overfitting in complex models."
)


def make_test_docx(paragraph_text: str) -> bytes:
    buf = io.BytesIO()
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{paragraph_text}</w:t></w:r></w:p></w:body>"
        "</w:document>"
    )
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", xml)
    return buf.getvalue()


def make_test_pdf(text: str) -> bytes:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET"
    objects = [
        "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n{stream}\nendstream\nendobj\n",
        "5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    pdf = "%PDF-1.4\n"
    offsets = []
    for obj in objects:
        offsets.append(len(pdf.encode("latin-1")))
        pdf += obj
    xref_pos = len(pdf.encode("latin-1"))
    pdf += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    for off in offsets:
        pdf += f"{off:010d} 00000 n \n"
    pdf += f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF"
    return pdf.encode("latin-1")


class TestStudyPulseNLP(unittest.TestCase):
    def test_split_sentences_and_tokenize(self):
        sents = split_sentences("Short. Machine learning enables systems to learn from data! Is it useful?")
        self.assertEqual(len(sents), 1)
        tokens = tokenize("The quick brown machine learning model is fast", remove_stopwords=True)
        self.assertNotIn("the", tokens)
        self.assertIn("machine", tokens)

    def test_tfidf_and_cosine_similarity(self):
        docs = [
            tokenize("machine learning supervised classification"),
            tokenize("machine learning regression models"),
            tokenize("operating systems virtual memory paging"),
        ]
        vecs, idf = compute_tfidf_vectors(docs)
        self.assertIn("machine", idf)
        self.assertGreater(cosine_similarity(vecs[0], vecs[1]), cosine_similarity(vecs[0], vecs[2]))
        self.assertEqual(cosine_similarity({}, vecs[0]), 0.0)

    def test_textrank_summarize_with_sources_and_empty(self):
        res = textrank_summarize(SAMPLE_TEXT, num_sentences=3)
        self.assertEqual(len(res["summary"]), 3)
        self.assertEqual(len(res["summary_sources"]), 3)
        indices = [s["sentence_index"] for s in res["summary_sources"]]
        self.assertEqual(indices, sorted(indices))
        self.assertGreater(res["stats"]["compression_percent"], 0)
        empty = textrank_summarize("   ", num_sentences=3)
        self.assertEqual(empty["summary"], [])

    def test_extract_keywords_bigrams(self):
        text = (
            "Neural networks learn representations from data. "
            "Deep neural networks use multiple hidden layers to extract features."
        )
        terms = [k["term"] for k in extract_keywords(text, top_k=10)]
        self.assertIn("neural networks", terms)

    def test_flashcards_quiz_and_semantic_qa(self):
        cards = generate_flashcards(SAMPLE_TEXT, count=4)
        self.assertGreater(len(cards), 0)
        self.assertGreaterEqual(cards[0]["source_sentence"], 1)

        quiz = generate_quiz(SAMPLE_TEXT, count=3)
        self.assertGreater(len(quiz), 0)
        self.assertEqual(len(quiz[0]["options"]), 4)
        self.assertGreaterEqual(quiz[0]["source_sentence"], 1)

        answers = answer_question(SAMPLE_TEXT, "How do we prevent overfitting?", top_k=2)
        self.assertGreater(len(answers), 0)
        self.assertIn("source_ref", answers[0])
        self.assertIn("overfitting", answers[0]["matched_terms"])
        self.assertEqual(answer_question(SAMPLE_TEXT, "   "), [])


class TestFileParserSecurity(unittest.TestCase):
    def test_parse_txt_docx_and_pdf(self):
        self.assertEqual(extract_text_from_bytes("notes.txt", b"Hello study notes"), "Hello study notes")

        docx_bytes = make_test_docx("Gradient descent optimizes loss functions iteratively.")
        self.assertIn("Gradient descent", extract_text_from_bytes("lecture.docx", docx_bytes))

        pdf_bytes = make_test_pdf("Support vector machines maximize the margin.")
        self.assertIn("Support vector machines", extract_text_from_bytes("slides.pdf", pdf_bytes))

    def test_reject_invalid_and_oversized_files(self):
        with self.assertRaises(FileParseError):
            extract_text_from_bytes("malware.exe", b"MZ...")
        with self.assertRaises(FileParseError):
            extract_text_from_bytes("empty.txt", b"")
        with self.assertRaises(FileParseError):
            extract_text_from_bytes("huge.txt", b"a" * (MAX_UPLOAD_BYTES + 1))


class TestStudyPulseAPIAndSecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = 8778
        cls.tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.tmp_db.close()
        env = dict(os.environ)
        env["STUDYPULSE_DB_PATH"] = cls.tmp_db.name
        env["ALLOWED_ORIGINS"] = "http://localhost:8000"
        cls.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(cls.port)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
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
        if os.path.exists(cls.tmp_db.name):
            os.unlink(cls.tmp_db.name)

    def _req(self, path, method="GET", body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else None
        hdrs = dict(headers or {})
        if body is not None:
            hdrs["Content-Type"] = "application/json"
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            headers=hdrs,
            method=method,
        )
        with urllib.request.urlopen(req) as resp:
            return resp.status, dict(resp.headers), json.loads(resp.read().decode())

    def test_cors_policy(self):
        _, hdr_ok, _ = self._req("/api/health", headers={"Origin": "http://localhost:8000"})
        self.assertEqual(hdr_ok.get("access-control-allow-origin"), "http://localhost:8000")

        _, hdr_bad, _ = self._req("/api/health", headers={"Origin": "https://evil.example"})
        self.assertIsNone(hdr_bad.get("access-control-allow-origin"))

    def test_frontend_xss_escaping_present(self):
        js_path = Path(__file__).resolve().parent.parent / "frontend" / "app.js"
        js_code = js_path.read_text(encoding="utf-8")
        self.assertIn("function escapeHtml", js_code)
        self.assertIn("escapeHtml(s.text)", js_code)
        self.assertIn("escapeHtml(a.passage)", js_code)

    def test_upload_endpoint_docx_and_invalid_type(self):
        boundary = "----StudyPulseBoundary"
        docx_bytes = make_test_docx("Backpropagation computes gradients via the chain rule.")
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="file"; filename="notes.docx"\r\n'
            "Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document\r\n\r\n"
        ).encode() + docx_bytes + f"\r\n--{boundary}--\r\n".encode()

        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/upload",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            payload = json.loads(resp.read().decode())
            self.assertIn("Backpropagation", payload["text"])

        bad_body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="file"; filename="bad.exe"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
            "MZ"
            f"\r\n--{boundary}--\r\n"
        ).encode()
        bad_req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/upload",
            data=bad_body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(bad_req)
        self.assertEqual(ctx.exception.code, 400)

    def test_sqlite_history_crud_and_validation(self):
        status, _, data = self._req(
            "/api/analyze",
            method="POST",
            body={"text": SAMPLE_TEXT, "title": "ML Study Session", "summary_sentences": 3},
        )
        self.assertEqual(status, 200)
        sid = data["session_id"]

        _, _, hist = self._req("/api/history")
        self.assertTrue(any(s["id"] == sid and s["title"] == "ML Study Session" for s in hist["sessions"]))

        _, _, item = self._req(f"/api/history/{sid}")
        self.assertEqual(item["title"], "ML Study Session")
        self.assertIn("summary", item["result"])

        status, _, deleted = self._req(f"/api/history/{sid}", method="DELETE")
        self.assertEqual(status, 200)
        self.assertEqual(deleted["status"], "deleted")

        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._req(f"/api/history/{sid}")
        self.assertEqual(ctx.exception.code, 404)

        with self.assertRaises(urllib.error.HTTPError) as ctx2:
            self._req("/api/analyze", method="POST", body={"text": "too short"})
        self.assertEqual(ctx2.exception.code, 422)


if __name__ == "__main__":
    unittest.main()
