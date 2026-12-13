# StudyPulse AI — Local NLP Study Assistant

A full-stack AI/ML study productivity web application built with **FastAPI** and a **from-scratch pure-Python NLP engine** (no external LLM API keys required).

Paste lecture notes or textbook excerpts and instantly generate:
- **TextRank Extractive Summaries** with compression & reading-time metrics
- **TF-IDF Key Concepts** (unigrams + boosted bigrams)
- **Interactive Flashcards** (definition extraction + cloze deletion)
- **MCQ Quiz Mode** with smart distractors, instant scoring, and explanations
- **Semantic Q&A ("Ask Your Notes")** powered by TF-IDF vectorization and cosine similarity

## Architecture

```mermaid
flowchart LR
    U[Browser UI] -->|POST /api/analyze| API[FastAPI Backend]
    U -->|POST /api/ask| API
    API --> TOK[Tokenizer & Stopword Filter]
    TOK --> TFIDF[TF-IDF Vectorizer]
    TFIDF --> TR[TextRank Graph Summarizer]
    TFIDF --> FC[Flashcard & MCQ Generator]
    TFIDF --> QA[Cosine Similarity Q&A]
```

## NLP Algorithms Implemented

1. **TF-IDF Vectorization**: Computes smoothed inverse document frequency $\text{IDF}(t) = \ln\left(\frac{1 + N}{1 + \text{df}(t)}\right) + 1$ and L2-normalized sentence vectors.
2. **TextRank Summarization**: Constructs a sentence-similarity graph using cosine similarity and runs 25 iterations of damped PageRank ($d = 0.85$) to extract the most central sentences in original reading order.
3. **Flashcard & Quiz Generation**: Combines regex definition-pattern matching with TF-IDF cloze masking and distractor sampling.

## Quick Start

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open **http://localhost:8000** in your browser (Swagger API docs at **http://localhost:8000/docs**).

## Run Tests

```bash
python3 -m unittest discover -s tests -v
```
