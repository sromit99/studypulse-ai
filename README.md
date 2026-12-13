# StudyPulse AI — Local NLP Study Assistant

![CI](https://github.com/sromit99/studypulse-ai/actions/workflows/ci.yml/badge.svg)

A full-stack AI/ML study productivity web application built with **FastAPI** and a **from-scratch pure-Python NLP engine** — **no expensive LLM APIs, no API keys, and zero external model downloads required.**

> **Why no LLM API?**  
> Classical NLP algorithms (TF-IDF, Cosine Similarity, and TextRank) run deterministically in milliseconds on CPU, cost \$0 per request, work completely offline, and let every output cite its **exact source sentence** in your notes.

---

## Features

- **PDF, DOCX, TXT & Markdown Uploads**: Upload lecture slides or notes (`POST /api/upload`, max 5 MB) with automatic text extraction.
- **SQLite Study History**: Automatically saves analyzed sessions (`GET /api/history`, `GET /api/history/{id}`, `DELETE /api/history/{id}`) so you can reload past notes anytime.
- **Security Hardening**: HTML-escaped frontend rendering (XSS protection), configurable `ALLOWED_ORIGINS` CORS policy, and strict file-type/size validation.
- **TextRank Extractive Summarizer**: Ranks sentences via a cosine-similarity graph and 25-iteration damped PageRank ($d = 0.85$), preserving original reading order with **source sentence citations** (`Sentence #N`).
- **TF-IDF Key Concepts**: Extracts top unigrams and boosted bigrams ranked by smoothed TF-IDF weight.
- **Interactive Flashcards**: Generates definition and cloze-deletion flashcards with source sentence tags.
- **MCQ Quiz Mode**: Builds 4-option multiple-choice questions with smart distractors, instant scoring, and cited explanations.
- **Semantic Q&A ("Ask Notes")**: Retrieves the best-matching passages for any question using TF-IDF cosine similarity, displaying **confidence %**, **source reference** (`Source: Sentence #N of M`), and **matched terms**.

---

## Architecture Diagram

```mermaid
flowchart TD
    UI["Web UI (HTML / CSS / JS)"] -->|"POST /api/analyze"| API["FastAPI Router (/api)"]
    UI -->|"POST /api/ask"| API
    UI -->|"GET /api/sample-notes"| API

    API --> TOK["Tokenizer & Stopword Filter"]
    TOK --> TFIDF["TF-IDF Vectorizer (L2 Normalized)"]

    TFIDF --> TR["TextRank Graph Summarizer"]
    TFIDF --> KW["Key Concept Extractor"]
    TFIDF --> FC["Flashcard & MCQ Quiz Generator"]
    TFIDF --> QA["Cosine Similarity Q&A + Source Citations"]

    TR --> RESP["JSON Response + Sentence References"]
    KW --> RESP
    FC --> RESP
    QA --> RESP
    RESP --> UI
```

---

## Screenshots & Working Demo

### 1. Summary, Compression Stats & Source Citations
![StudyPulse AI Summary View](docs/screenshots/summary-view.jpg)

### 2. Semantic Q&A ("Ask Notes") with Source References & Matched Terms
![StudyPulse AI Ask Notes View](docs/screenshots/ask-notes-sources.jpg)

### Quick API Demo (`curl`)
```bash
# Check health
curl http://localhost:8000/api/health

# Ask a question against your notes and get source sentence references
curl -X POST http://localhost:8000/api/ask \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Machine learning learns patterns from data. Overfitting occurs when a model memorizes noise. Regularization prevents overfitting by penalizing large weights.",
    "question": "How do we prevent overfitting?",
    "top_k": 2
  }'
```

---

## Installation (Local)

### Prerequisites
- Python 3.10+

### Steps
```bash
git clone https://github.com/sromit99/studypulse-ai.git
cd studypulse-ai

python -m venv venv
# Linux / macOS / Termux:
source venv/bin/activate
# Windows:
# venv\Scripts\activate

pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open **http://localhost:8000** for the Web UI, or **http://localhost:8000/docs** for interactive Swagger API docs.

---

## Running Tests

Automated tests run on every push/PR via **GitHub Actions** ([.github/workflows/ci.yml](.github/workflows/ci.yml)).

Run locally:
```bash
python3 -m unittest discover -s tests -v
```

---

## Deployment

Both the **FastAPI backend** and **static frontend** are served together from a single ASGI process (`app/main.py`).

### Option 1: Deploy with Docker
```bash
docker build -t studypulse-ai .
docker run -p 8000:8000 studypulse-ai
```

### Option 2: Deploy on Render (Blueprint)
This repository includes [render.yaml](render.yaml):
1. Push/fork this repo on GitHub.
2. In **Render Dashboard**, click **New → Blueprint** and select `studypulse-ai`.
3. Render automatically installs `requirements.txt`, starts `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, and monitors `/api/health`.
