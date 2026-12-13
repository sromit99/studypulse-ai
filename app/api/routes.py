from typing import Optional
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.db.storage import delete_session, get_session, list_sessions, save_session
from app.nlp.engine import (
    answer_question,
    generate_flashcards,
    generate_quiz,
    textrank_summarize,
)
from app.utils.file_parser import FileParseError, MAX_UPLOAD_BYTES, extract_text_from_bytes

router = APIRouter()

SAMPLE_NOTES = {
    "ml_basics": {
        "title": "Machine Learning Fundamentals (CSE AI/ML)",
        "content": (
            "Machine learning is a subfield of artificial intelligence that enables systems to learn patterns from data without explicit programming. "
            "Supervised learning uses labeled datasets to train models for classification and regression tasks. "
            "Linear regression predicts continuous target values by fitting a hyperplane that minimizes mean squared error. "
            "Logistic regression is a classification algorithm that uses the sigmoid function to output probabilities between zero and one. "
            "Unsupervised learning discovers hidden structures in unlabeled data using clustering and dimensionality reduction. "
            "K-means clustering partitions data points into k distinct clusters by minimizing within-cluster variance. "
            "Principal Component Analysis reduces feature dimensionality while preserving maximum variance in the dataset. "
            "Overfitting occurs when a model memorizes training noise and performs poorly on unseen test data. "
            "Regularization techniques such as L1 Lasso and L2 Ridge penalize large weights to prevent overfitting. "
            "Cross-validation splits the dataset into multiple folds to reliably evaluate model generalization."
        ),
    },
    "dsa_graphs": {
        "title": "Graph Algorithms & Data Structures",
        "content": (
            "A graph is a non-linear data structure consisting of vertices connected by edges. "
            "Breadth-first search explores a graph level by level using a queue and finds the shortest path in unweighted graphs. "
            "Depth-first search traverses as far as possible along each branch using a stack or recursion before backtracking. "
            "Dijkstra's algorithm computes single-source shortest paths in weighted graphs with non-negative edge weights using a priority queue. "
            "A minimum spanning tree connects all vertices of a weighted undirected graph with the minimum possible total edge weight. "
            "Kruskal's algorithm builds a minimum spanning tree greedily by sorting edges and using a disjoint-set union structure. "
            "Topological sorting orders vertices in a directed acyclic graph such that every directed edge goes from earlier to later."
        ),
    },
    "os_concepts": {
        "title": "Operating Systems Core Concepts",
        "content": (
            "An operating system is system software that manages computer hardware, memory, and process scheduling. "
            "A process is an executing program with its own isolated virtual address space, whereas a thread is a lightweight unit of execution sharing process memory. "
            "CPU scheduling algorithms such as Round Robin and Shortest Job First determine which ready process executes next. "
            "Deadlock occurs when a set of processes are blocked because each process holds a resource and waits for another resource held by a different process. "
            "Virtual memory separates logical memory used by programs from physical RAM using paging and page tables. "
            "Thrashing happens when a system spends more time swapping pages between RAM and disk than executing instructions."
        ),
    },
}


class AnalyzeRequest(BaseModel):
    text: str = Field(..., min_length=20, description="Study notes text")
    summary_sentences: int = Field(5, ge=1, le=15)
    flashcard_count: int = Field(6, ge=1, le=20)
    quiz_count: int = Field(5, ge=1, le=15)
    title: Optional[str] = Field(None, max_length=120)
    save_history: bool = True


class AskRequest(BaseModel):
    text: str = Field(..., min_length=20)
    question: str = Field(..., min_length=2)
    top_k: int = Field(3, ge=1, le=10)


@router.get("/health")
async def health():
    return {"status": "ok", "service": "StudyPulse AI"}


@router.get("/sample-notes")
async def get_sample_notes():
    return SAMPLE_NOTES


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds maximum allowed size of 5 MB")
    try:
        extracted = extract_text_from_bytes(file.filename or "", content)
    except FileParseError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "filename": file.filename,
        "word_count": len(extracted.split()),
        "text": extracted,
    }


@router.post("/analyze")
async def analyze_notes(req: AnalyzeRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Notes text cannot be empty")
    summary_res = textrank_summarize(req.text, num_sentences=req.summary_sentences)
    flashcards = generate_flashcards(req.text, count=req.flashcard_count)
    quiz = generate_quiz(req.text, count=req.quiz_count)
    payload = {
        "summary": summary_res["summary"],
        "summary_sources": summary_res["summary_sources"],
        "keywords": summary_res["keywords"],
        "stats": summary_res["stats"],
        "flashcards": flashcards,
        "quiz": quiz,
    }
    if req.save_history:
        session_id = save_session(req.title or "", req.text, payload)
        payload["session_id"] = session_id
    return payload


@router.get("/history")
async def get_history():
    return {"sessions": list_sessions()}


@router.get("/history/{session_id}")
async def get_history_item(session_id: int):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Study session not found")
    return session


@router.delete("/history/{session_id}")
async def delete_history_item(session_id: int):
    if not delete_session(session_id):
        raise HTTPException(status_code=404, detail="Study session not found")
    return {"status": "deleted", "id": session_id}


@router.post("/ask")
async def ask_notes(req: AskRequest):
    answers = answer_question(req.text, req.question, top_k=req.top_k)
    return {"question": req.question, "answers": answers}
