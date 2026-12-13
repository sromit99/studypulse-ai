"""
Pure-Python NLP Engine for StudyPulse AI.
Implements TF-IDF vectorization, Cosine Similarity, TextRank extractive
summarization, flashcard generation, MCQ quiz generation, and semantic Q&A.
"""

from __future__ import annotations

import math
import random
import re
from collections import Counter
from typing import Dict, List, Tuple

STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "all", "am", "an",
    "and", "any", "are", "as", "at", "be", "because", "been", "before",
    "being", "below", "between", "both", "but", "by", "can", "could", "did",
    "do", "does", "doing", "down", "during", "each", "few", "for", "from",
    "further", "had", "has", "have", "having", "he", "her", "here", "hers",
    "herself", "him", "himself", "his", "how", "i", "if", "in", "into", "is",
    "it", "its", "itself", "just", "me", "more", "most", "my", "myself",
    "no", "nor", "not", "now", "of", "off", "on", "once", "only", "or",
    "other", "our", "ours", "ourselves", "out", "over", "own", "same",
    "she", "should", "so", "some", "such", "than", "that", "the", "their",
    "theirs", "them", "themselves", "then", "there", "these", "they",
    "this", "those", "through", "to", "too", "under", "until", "up", "very",
    "was", "we", "were", "what", "when", "where", "which", "while", "who",
    "whom", "why", "will", "with", "you", "your", "yours", "yourself",
    "yourselves", "also", "used", "using", "use", "one", "two", "many",
    "much", "may", "might", "must", "well", "within", "without",
}

DEFINITION_PATTERNS = [
    re.compile(r"^(.{3,60}?)\s+(?:is|are|refers to|means|represents|denotes)\s+(.{12,})$", re.IGNORECASE),
    re.compile(r"^(.{3,50}?)\s*:\s*(.{12,})$"),
]


def split_sentences(text: str) -> List[str]:
    """Split raw study notes into clean, non-trivial sentences."""
    cleaned = re.sub(r"\s+", " ", text.strip())
    if not cleaned:
        return []
    raw = re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    sentences = []
    for s in raw:
        s = s.strip(" -•*\t")
        if len(s.split()) >= 4:
            sentences.append(s)
    return sentences


def tokenize(text: str, remove_stopwords: bool = True) -> List[str]:
    """Extract lowercase alphanumeric tokens."""
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{1,}", text.lower())
    if remove_stopwords:
        return [t for t in tokens if t not in STOPWORDS and len(t) > 2]
    return tokens


def compute_tfidf_vectors(docs: List[List[str]]) -> Tuple[List[Dict[str, float]], Dict[str, float]]:
    """Compute TF-IDF sparse vectors for a list of tokenized documents."""
    n_docs = len(docs)
    if n_docs == 0:
        return [], {}

    df: Counter = Counter()
    for tokens in docs:
        for term in set(tokens):
            df[term] += 1

    idf = {
        term: math.log((1 + n_docs) / (1 + freq)) + 1.0
        for term, freq in df.items()
    }

    vectors: List[Dict[str, float]] = []
    for tokens in docs:
        if not tokens:
            vectors.append({})
            continue
        tf = Counter(tokens)
        total = len(tokens)
        vec = {term: (count / total) * idf[term] for term, count in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values()))
        if norm > 0:
            vec = {k: v / norm for k, v in vec.items()}
        vectors.append(vec)

    return vectors, idf


def cosine_similarity(v1: Dict[str, float], v2: Dict[str, float]) -> float:
    """Compute cosine similarity between two L2-normalized sparse vectors."""
    if not v1 or not v2:
        return 0.0
    if len(v1) > len(v2):
        v1, v2 = v2, v1
    return sum(val * v2.get(term, 0.0) for term, val in v1.items())


def extract_keywords(text: str, top_k: int = 10) -> List[Dict[str, object]]:
    """Extract top keywords & keyphrases ranked by TF-IDF + frequency."""
    sentences = split_sentences(text)
    if not sentences:
        return []

    tokenized_sents = [tokenize(s) for s in sentences]
    vectors, idf = compute_tfidf_vectors(tokenized_sents)

    scores: Counter = Counter()
    for vec in vectors:
        for term, weight in vec.items():
            scores[term] += weight

    # Boost bigrams that appear multiple times
    all_tokens = tokenize(text, remove_stopwords=True)
    bigrams = [f"{all_tokens[i]} {all_tokens[i+1]}" for i in range(len(all_tokens) - 1)]
    bigram_counts = Counter(bigrams)
    for bg, count in bigram_counts.items():
        if count >= 2:
            scores[bg] += count * 0.6

    ranked = scores.most_common(top_k)
    return [
        {"term": term, "score": round(score, 3)}
        for term, score in ranked
    ]


def textrank_summarize(text: str, num_sentences: int = 5) -> Dict[str, object]:
    """
    Summarize study notes using TextRank (PageRank over sentence cosine-similarity graph).
    Returns ordered summary sentences plus compression statistics.
    """
    sentences = split_sentences(text)
    total_words = len(text.split())

    if not sentences:
        return {
            "summary": [],
            "keywords": [],
            "stats": {
                "original_sentences": 0,
                "summary_sentences": 0,
                "original_words": total_words,
                "summary_words": 0,
                "compression_percent": 0,
                "reading_time_min": 0,
            },
        }

    k = max(1, min(num_sentences, len(sentences)))
    tokenized = [tokenize(s) for s in sentences]
    vectors, _ = compute_tfidf_vectors(tokenized)
    n = len(sentences)

    # Build similarity matrix
    sim_matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            sim = cosine_similarity(vectors[i], vectors[j])
            sim_matrix[i][j] = sim
            sim_matrix[j][i] = sim

    # Power iteration for TextRank
    damping = 0.85
    scores = [1.0 / n] * n
    for _ in range(25):
        new_scores = [0.0] * n
        for i in range(n):
            rank_sum = 0.0
            for j in range(n):
                if i == j or sim_matrix[j][i] == 0:
                    continue
                out_sum = sum(sim_matrix[j])
                if out_sum > 0:
                    rank_sum += (sim_matrix[j][i] / out_sum) * scores[j]
            new_scores[i] = (1.0 - damping) / n + damping * rank_sum
        scores = new_scores

    # Pick top-k indices, preserve original reading order
    top_indices = sorted(
        sorted(range(n), key=lambda idx: scores[idx], reverse=True)[:k]
    )
    summary_sents = [sentences[i] for i in top_indices]
    summary_sources = [
        {"sentence_index": i + 1, "text": sentences[i], "score": round(scores[i], 4)}
        for i in top_indices
    ]
    summary_words = sum(len(s.split()) for s in summary_sents)
    compression = round((1 - summary_words / max(total_words, 1)) * 100, 1)

    return {
        "summary": summary_sents,
        "summary_sources": summary_sources,
        "keywords": extract_keywords(text, top_k=10),
        "stats": {
            "original_sentences": n,
            "summary_sentences": len(summary_sents),
            "original_words": total_words,
            "summary_words": summary_words,
            "compression_percent": max(0.0, compression),
            "reading_time_min": max(1, round(total_words / 200)),
        },
    }


def _pick_target_term(sentence: str, top_terms: List[str]) -> str | None:
    """Select the best candidate keyword inside a sentence for cloze/quiz generation."""
    words_in_sent = set(tokenize(sentence, remove_stopwords=True))
    for term in top_terms:
        if " " not in term and term in words_in_sent:
            return term
    # Fallback to longest non-stopword token
    candidates = sorted(words_in_sent, key=len, reverse=True)
    return candidates[0] if candidates else None


def generate_flashcards(text: str, count: int = 8) -> List[Dict[str, str]]:
    """
    Generate study flashcards from definitions and key TF-IDF sentences.
    """
    sentences = split_sentences(text)
    if not sentences:
        return []

    keywords = [kw["term"] for kw in extract_keywords(text, top_k=20)]
    cards: List[Dict[str, str]] = []
    used_sentences = set()

    # Pass 1: Definition-style sentences
    for idx, sent in enumerate(sentences):
        if len(cards) >= count:
            break
        for pattern in DEFINITION_PATTERNS:
            m = pattern.match(sent)
            if m:
                concept = m.group(1).strip()
                if len(concept.split()) <= 6:
                    cards.append({
                        "front": f"What is {concept}?",
                        "back": sent,
                        "tag": "Definition",
                        "source_sentence": idx + 1,
                    })
                    used_sentences.add(sent)
                    break

    # Pass 2: Cloze-style cards from remaining informative sentences
    for idx, sent in enumerate(sentences):
        if len(cards) >= count:
            break
        if sent in used_sentences:
            continue
        target = _pick_target_term(sent, keywords)
        if not target:
            continue
        masked = re.sub(rf"\b{re.escape(target)}\b", "______", sent, count=1, flags=re.IGNORECASE)
        if masked != sent:
            cards.append({
                "front": f"Fill in the blank:\n{masked}",
                "back": target.capitalize(),
                "tag": "Key Concept",
                "source_sentence": idx + 1,
            })
            used_sentences.add(sent)

    return cards


def generate_quiz(text: str, count: int = 5) -> List[Dict[str, object]]:
    """
    Generate multiple-choice questions (MCQs) with smart distractors from the notes.
    """
    sentences = split_sentences(text)
    if not sentences:
        return []

    keywords = [kw["term"] for kw in extract_keywords(text, top_k=25) if " " not in kw["term"]]
    if len(keywords) < 4:
        extra = list(dict.fromkeys(tokenize(text, remove_stopwords=True)))
        for w in extra:
            if w not in keywords:
                keywords.append(w)

    rng = random.Random(42)
    questions: List[Dict[str, object]] = []

    for idx, sent in enumerate(sentences):
        if len(questions) >= count:
            break
        target = _pick_target_term(sent, keywords)
        if not target:
            continue

        distractor_pool = [w for w in keywords if w.lower() != target.lower()]
        if len(distractor_pool) < 3:
            continue

        distractors = rng.sample(distractor_pool, 3)
        options = [target] + distractors
        rng.shuffle(options)
        correct_idx = options.index(target)

        prompt = re.sub(
            rf"\b{re.escape(target)}\b",
            "______",
            sent,
            count=1,
            flags=re.IGNORECASE,
        )
        if prompt == sent:
            continue

        questions.append({
            "question": f"Complete the statement: {prompt}",
            "options": [opt.capitalize() for opt in options],
            "correct_index": correct_idx,
            "explanation": sent,
            "source_sentence": idx + 1,
        })

    return questions


def answer_question(text: str, query: str, top_k: int = 3) -> List[Dict[str, object]]:
    """
    Answer a user question over the study notes using TF-IDF cosine similarity,
    returning source sentence references and matched keywords for transparency.
    """
    sentences = split_sentences(text)
    if not sentences or not query.strip():
        return []

    query_tokens = tokenize(query)
    tokenized_docs = [tokenize(s) for s in sentences] + [query_tokens]
    vectors, _ = compute_tfidf_vectors(tokenized_docs)
    query_vec = vectors[-1]
    sent_vecs = vectors[:-1]
    query_term_set = set(query_tokens)

    scored = []
    for idx, (sent, vec) in enumerate(zip(sentences, sent_vecs)):
        sim = cosine_similarity(query_vec, vec)
        if sim > 0.0:
            matched_terms = sorted(t for t in query_term_set if t in vec)
            scored.append({
                "passage": sent,
                "confidence": round(sim * 100, 1),
                "source_sentence": idx + 1,
                "source_ref": f"Source: Sentence #{idx + 1} of {len(sentences)}",
                "matched_terms": matched_terms,
            })

    scored.sort(key=lambda x: x["confidence"], reverse=True)
    return scored[:top_k]
