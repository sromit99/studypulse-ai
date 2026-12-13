const STOPWORDS = new Set([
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
]);

const SAMPLE_NOTES = {
  ml_basics: {
    title: "Machine Learning Fundamentals (CSE AI/ML)",
    content:
      "Machine learning is a subfield of artificial intelligence that enables systems to learn patterns from data without explicit programming. " +
      "Supervised learning uses labeled datasets to train models for classification and regression tasks. " +
      "Linear regression predicts continuous target values by fitting a hyperplane that minimizes mean squared error. " +
      "Logistic regression is a classification algorithm that uses the sigmoid function to output probabilities between zero and one. " +
      "Unsupervised learning discovers hidden structures in unlabeled data using clustering and dimensionality reduction. " +
      "K-means clustering partitions data points into k distinct clusters by minimizing within-cluster variance. " +
      "Principal Component Analysis reduces feature dimensionality while preserving maximum variance in the dataset. " +
      "Overfitting occurs when a model memorizes training noise and performs poorly on unseen test data. " +
      "Regularization techniques such as L1 Lasso and L2 Ridge penalize large weights to prevent overfitting. " +
      "Cross-validation splits the dataset into multiple folds to reliably evaluate model generalization.",
  },
  dsa_graphs: {
    title: "Graph Algorithms & Data Structures",
    content:
      "A graph is a non-linear data structure consisting of vertices connected by edges. " +
      "Breadth-first search explores a graph level by level using a queue and finds the shortest path in unweighted graphs. " +
      "Depth-first search traverses as far as possible along each branch using a stack or recursion before backtracking. " +
      "Dijkstra's algorithm computes single-source shortest paths in weighted graphs with non-negative edge weights using a priority queue. " +
      "A minimum spanning tree connects all vertices of a weighted undirected graph with the minimum possible total edge weight. " +
      "Kruskal's algorithm builds a minimum spanning tree greedily by sorting edges and using a disjoint-set union structure. " +
      "Topological sorting orders vertices in a directed acyclic graph such that every directed edge goes from earlier to later.",
  },
  os_concepts: {
    title: "Operating Systems Core Concepts",
    content:
      "An operating system is system software that manages computer hardware, memory, and process scheduling. " +
      "A process is an executing program with its own isolated virtual address space, whereas a thread is a lightweight unit of execution sharing process memory. " +
      "CPU scheduling algorithms such as Round Robin and Shortest Job First determine which ready process executes next. " +
      "Deadlock occurs when a set of processes are blocked because each process holds a resource and waits for another resource held by a different process. " +
      "Virtual memory separates logical memory used by programs from physical RAM using paging and page tables. " +
      "Thrashing happens when a system spends more time swapping pages between RAM and disk than executing instructions.",
  },
};

function splitSentences(text) {
  const cleaned = text.trim().replace(/\s+/g, " ");
  if (!cleaned) return [];
  return cleaned
    .split(/(?<=[.!?])\s+|\n+/)
    .map(s => s.replace(/^[\s\-•*\t]+|[\s\-•*\t]+$/g, ""))
    .filter(s => s.split(/\s+/).length >= 4);
}

function tokenize(text, removeStopwords = true) {
  const matches = text.toLowerCase().match(/[a-z][a-z0-9_-]{1,}/g) || [];
  if (!removeStopwords) return matches;
  return matches.filter(t => !STOPWORDS.has(t) && t.length > 2);
}

function computeTfidfVectors(docs) {
  const n = docs.length;
  if (!n) return [];
  const df = new Map();
  for (const tokens of docs) {
    for (const t of new Set(tokens)) {
      df.set(t, (df.get(t) || 0) + 1);
    }
  }
  const idf = new Map();
  for (const [term, freq] of df.entries()) {
    idf.set(term, Math.log((1 + n) / (1 + freq)) + 1.0);
  }
  return docs.map(tokens => {
    const vec = new Map();
    if (!tokens.length) return vec;
    const tf = new Map();
    for (const t of tokens) tf.set(t, (tf.get(t) || 0) + 1);
    let normSq = 0;
    for (const [t, count] of tf.entries()) {
      const w = (count / tokens.length) * idf.get(t);
      vec.set(t, w);
      normSq += w * w;
    }
    const norm = Math.sqrt(normSq);
    if (norm > 0) {
      for (const [t, w] of vec.entries()) vec.set(t, w / norm);
    }
    return vec;
  });
}

function cosineSim(v1, v2) {
  let sum = 0;
  for (const [k, w] of v1.entries()) {
    if (v2.has(k)) sum += w * v2.get(k);
  }
  return sum;
}

function extractKeywords(text, topK = 10) {
  const sentences = splitSentences(text);
  if (!sentences.length) return [];
  const vecs = computeTfidfVectors(sentences.map(s => tokenize(s)));
  const scores = new Map();
  for (const vec of vecs) {
    for (const [t, w] of vec.entries()) {
      scores.set(t, (scores.get(t) || 0) + w);
    }
  }
  const allTokens = tokenize(text, true);
  const bgCounts = new Map();
  for (let i = 0; i < allTokens.length - 1; i++) {
    const bg = `${allTokens[i]} ${allTokens[i + 1]}`;
    bgCounts.set(bg, (bgCounts.get(bg) || 0) + 1);
  }
  for (const [bg, count] of bgCounts.entries()) {
    if (count >= 2) scores.set(bg, (scores.get(bg) || 0) + count * 0.6);
  }
  return [...scores.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, topK)
    .map(([term, score]) => ({ term, score: Number(score.toFixed(3)) }));
}

function textrankSummarize(text, numSentences = 4) {
  const sentences = splitSentences(text);
  const totalWords = text.trim().split(/\s+/).filter(Boolean).length;
  if (!sentences.length) {
    return {
      summary: [],
      summary_sources: [],
      keywords: [],
      stats: {
        original_sentences: 0,
        summary_sentences: 0,
        original_words: totalWords,
        summary_words: 0,
        compression_percent: 0,
        reading_time_min: 0,
      },
    };
  }

  const k = Math.max(1, Math.min(numSentences, sentences.length));
  const vecs = computeTfidfVectors(sentences.map(s => tokenize(s)));
  const n = sentences.length;
  const sim = Array.from({ length: n }, () => new Array(n).fill(0));
  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      const s = cosineSim(vecs[i], vecs[j]);
      sim[i][j] = s;
      sim[j][i] = s;
    }
  }

  let scores = new Array(n).fill(1 / n);
  const d = 0.85;
  for (let iter = 0; iter < 25; iter++) {
    const next = new Array(n).fill(0);
    for (let i = 0; i < n; i++) {
      let rankSum = 0;
      for (let j = 0; j < n; j++) {
        if (i === j || sim[j][i] === 0) continue;
        const outSum = sim[j].reduce((a, b) => a + b, 0);
        if (outSum > 0) rankSum += (sim[j][i] / outSum) * scores[j];
      }
      next[i] = (1 - d) / n + d * rankSum;
    }
    scores = next;
  }

  const topIdx = [...Array(n).keys()]
    .sort((a, b) => scores[b] - scores[a])
    .slice(0, k)
    .sort((a, b) => a - b);

  const summary = topIdx.map(i => sentences[i]);
  const summary_sources = topIdx.map(i => ({
    sentence_index: i + 1,
    text: sentences[i],
    score: Number(scores[i].toFixed(4)),
  }));
  const summaryWords = summary.reduce((sum, s) => sum + s.split(/\s+/).length, 0);
  const comp = Math.max(0, Number(((1 - summaryWords / Math.max(totalWords, 1)) * 100).toFixed(1)));

  return {
    summary,
    summary_sources,
    keywords: extractKeywords(text, 10),
    stats: {
      original_sentences: n,
      summary_sentences: summary.length,
      original_words: totalWords,
      summary_words: summaryWords,
      compression_percent: comp,
      reading_time_min: Math.max(1, Math.round(totalWords / 200)),
    },
  };
}

function pickTargetTerm(sentence, topTerms) {
  const words = new Set(tokenize(sentence, true));
  for (const t of topTerms) {
    if (!t.includes(" ") && words.has(t)) return t;
  }
  return [...words].sort((a, b) => b.length - a.length)[0] || null;
}

function generateFlashcards(text, count = 6) {
  const sentences = splitSentences(text);
  const keywords = extractKeywords(text, 20).map(k => k.term);
  const cards = [];
  const used = new Set();
  const defRe = /^(.{3,60}?)\s+(?:is|are|refers to|means|represents|denotes)\s+(.{12,})$/i;

  sentences.forEach((sent, idx) => {
    if (cards.length >= count) return;
    const m = sent.match(defRe);
    if (m && m[1].trim().split(/\s+/).length <= 6) {
      cards.push({
        front: `What is ${m[1].trim()}?`,
        back: sent,
        tag: "Definition",
        source_sentence: idx + 1,
      });
      used.add(sent);
    }
  });

  sentences.forEach((sent, idx) => {
    if (cards.length >= count || used.has(sent)) return;
    const target = pickTargetTerm(sent, keywords);
    if (!target) return;
    const re = new RegExp(`\\b${target.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`, "i");
    const masked = sent.replace(re, "______");
    if (masked !== sent) {
      cards.push({
        front: `Fill in the blank:\n${masked}`,
        back: target.charAt(0).toUpperCase() + target.slice(1),
        tag: "Key Concept",
        source_sentence: idx + 1,
      });
      used.add(sent);
    }
  });

  return cards;
}

function generateQuiz(text, count = 5) {
  const sentences = splitSentences(text);
  const keywords = extractKeywords(text, 25)
    .map(k => k.term)
    .filter(t => !t.includes(" "));
  const questions = [];

  sentences.forEach((sent, idx) => {
    if (questions.length >= count) return;
    const target = pickTargetTerm(sent, keywords);
    if (!target) return;
    const pool = keywords.filter(w => w.toLowerCase() !== target.toLowerCase());
    if (pool.length < 3) return;

    const distractors = pool.slice(0, 3);
    const options = [target, ...distractors];
    for (let i = options.length - 1; i > 0; i--) {
      const j = (idx + i * 7) % (i + 1);
      [options[i], options[j]] = [options[j], options[i]];
    }
    const correct_index = options.indexOf(target);
    const re = new RegExp(`\\b${target.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`, "i");
    const prompt = sent.replace(re, "______");
    if (prompt === sent) return;

    questions.push({
      question: `Complete the statement: ${prompt}`,
      options: options.map(o => o.charAt(0).toUpperCase() + o.slice(1)),
      correct_index,
      explanation: sent,
      source_sentence: idx + 1,
    });
  });

  return questions;
}

function answerQuestion(text, query, topK = 3) {
  const sentences = splitSentences(text);
  if (!sentences.length || !query.trim()) return [];
  const qTokens = tokenize(query, true);
  const docs = sentences.map(s => tokenize(s, true)).concat([qTokens]);
  const vecs = computeTfidfVectors(docs);
  const qVec = vecs[vecs.length - 1];
  const qSet = new Set(qTokens);

  const scored = [];
  for (let i = 0; i < sentences.length; i++) {
    const sim = cosineSim(qVec, vecs[i]);
    if (sim > 0) {
      const matched_terms = [...qSet].filter(t => vecs[i].has(t)).sort();
      scored.push({
        passage: sentences[i],
        confidence: Number((sim * 100).toFixed(1)),
        source_sentence: i + 1,
        source_ref: `Source: Sentence #${i + 1} of ${sentences.length}`,
        matched_terms,
      });
    }
  }
  return scored.sort((a, b) => b.confidence - a.confidence).slice(0, topK);
}

window.StudyPulseNLP = {
  SAMPLE_NOTES,
  textrankSummarize,
  generateFlashcards,
  generateQuiz,
  answerQuestion,
};
