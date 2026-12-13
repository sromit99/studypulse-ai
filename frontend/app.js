const $ = id => document.getElementById(id);

let flashcards = [];
let cardIndex = 0;
let cardFlipped = false;
let quizData = [];
let quizScore = 0;
let currentTitle = '';

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function showToast(msg) {
  const el = $('toast');
  el.textContent = msg;
  el.classList.remove('hidden');
  setTimeout(() => el.classList.add('hidden'), 2600);
}

// Word counter
$('notesInput').addEventListener('input', () => {
  const words = $('notesInput').value.trim().split(/\s+/).filter(Boolean).length;
  $('wordCounter').textContent = `${words} word${words === 1 ? '' : 's'}`;
});

// File upload (PDF, DOCX, TXT, MD)
$('uploadFileBtn').addEventListener('click', () => $('fileUploadInput').click());
$('fileUploadInput').addEventListener('change', async e => {
  const file = e.target.files[0];
  if (!file) return;

  const form = new FormData();
  form.append('file', file);
  $('uploadFileBtn').disabled = true;
  $('uploadFileBtn').textContent = 'Extracting...';

  try {
    const res = await fetch('/api/upload', { method: 'POST', body: form });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || 'Upload failed');

    currentTitle = file.name;
    $('notesInput').value = data.text;
    $('notesInput').dispatchEvent(new Event('input'));
    showToast(`Extracted ${data.word_count} words from ${file.name}`);
  } catch (err) {
    showToast(err.message);
  } finally {
    $('uploadFileBtn').disabled = false;
    $('uploadFileBtn').textContent = 'Upload PDF / DOCX / TXT';
    e.target.value = '';
  }
});

// Tabs
document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    tab.classList.add('active');
    $(tab.dataset.tab).classList.add('active');
    if (tab.dataset.tab === 'historyTab') {
      loadHistory();
    }
  });
});

// Sample notes loader
document.querySelectorAll('[data-sample]').forEach(btn => {
  btn.addEventListener('click', async () => {
    const res = await fetch('/api/sample-notes');
    const samples = await res.json();
    const item = samples[btn.dataset.sample];
    if (item) {
      currentTitle = item.title;
      $('notesInput').value = item.content;
      $('notesInput').dispatchEvent(new Event('input'));
      showToast(`Loaded: ${item.title}`);
    }
  });
});

$('clearBtn').addEventListener('click', () => {
  currentTitle = '';
  $('notesInput').value = '';
  $('notesInput').dispatchEvent(new Event('input'));
});

// Analyze Notes
$('analyzeBtn').addEventListener('click', async () => {
  const text = $('notesInput').value.trim();
  if (text.length < 20) {
    showToast('Please enter at least 20 characters of notes.');
    return;
  }

  $('analyzeBtn').disabled = true;
  $('analyzeBtn').textContent = 'Analyzing...';

  try {
    const res = await fetch('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text,
        title: currentTitle || null,
        summary_sentences: Number($('summaryCount').value) || 4,
        flashcard_count: Number($('flashcardCount').value) || 6,
        quiz_count: Number($('quizCount').value) || 5,
        save_history: true,
      }),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Analysis failed');
    }

    const data = await res.json();
    renderSummary(data);
    renderFlashcards(data.flashcards);
    renderQuiz(data.quiz);
    showToast('Notes analyzed & saved to history!');
  } catch (err) {
    showToast(err.message);
  } finally {
    $('analyzeBtn').disabled = false;
    $('analyzeBtn').textContent = 'Analyze Notes →';
  }
});

function renderSummary(data) {
  $('statComp').textContent = `${data.stats.compression_percent}%`;
  $('statTime').textContent = `${data.stats.reading_time_min} min`;
  $('statSents').textContent = `${data.stats.summary_sentences} / ${data.stats.original_sentences}`;

  const items = data.summary_sources && data.summary_sources.length
    ? data.summary_sources
    : data.summary.map((text, i) => ({ sentence_index: i + 1, text }));

  $('summaryList').innerHTML = items.length
    ? items
        .map(
          s =>
            `<li>${escapeHtml(s.text)} <span class="source-pill">Sentence #${Number(s.sentence_index)}</span></li>`
        )
        .join('')
    : '<li class="empty-msg">No summary sentences extracted.</li>';

  $('keywordsWrap').innerHTML = data.keywords
    .map(k => `<span class="kw-badge">${escapeHtml(k.term)}<small>${Number(k.score)}</small></span>`)
    .join('');
}

function renderFlashcards(cards) {
  flashcards = cards || [];
  cardIndex = 0;
  cardFlipped = false;

  if (!flashcards.length) {
    $('flashcardStage').innerHTML = '<p class="empty-msg">Not enough content for flashcards.</p>';
    $('flashcardControls').classList.add('hidden');
    return;
  }

  $('flashcardControls').classList.remove('hidden');
  drawCard();
}

function drawCard() {
  const c = flashcards[cardIndex];
  $('cardProgress').textContent = `${cardIndex + 1} / ${flashcards.length}`;
  const tagText = `${escapeHtml(c.tag)} • ${cardFlipped ? 'Answer' : 'Question'}${c.source_sentence ? ` • Sentence #${Number(c.source_sentence)}` : ''}`;
  $('flashcardStage').innerHTML = `
    <div class="flashcard" id="activeCard">
      <span class="card-tag">${tagText}</span>
      <div class="card-face">${escapeHtml(cardFlipped ? c.back : c.front)}</div>
      <span class="card-hint">Click card to flip</span>
    </div>
  `;
  $('activeCard').addEventListener('click', () => {
    cardFlipped = !cardFlipped;
    drawCard();
  });
}

$('prevCardBtn').addEventListener('click', () => {
  if (!flashcards.length) return;
  cardIndex = (cardIndex - 1 + flashcards.length) % flashcards.length;
  cardFlipped = false;
  drawCard();
});

$('nextCardBtn').addEventListener('click', () => {
  if (!flashcards.length) return;
  cardIndex = (cardIndex + 1) % flashcards.length;
  cardFlipped = false;
  drawCard();
});

function renderQuiz(quiz) {
  quizData = quiz || [];
  quizScore = 0;

  if (!quizData.length) {
    $('quizHeader').classList.add('hidden');
    $('quizList').innerHTML = '<p class="empty-msg">Not enough distinct terms for an MCQ quiz.</p>';
    return;
  }

  $('quizHeader').classList.remove('hidden');
  $('quizScore').textContent = `Score: 0 / ${quizData.length}`;
  $('quizList').innerHTML = quizData
    .map(
      (q, qi) => `
      <div class="quiz-card" id="qcard-${qi}">
        <div class="quiz-q">${qi + 1}. ${escapeHtml(q.question)}</div>
        <div class="quiz-options">
          ${q.options
            .map(
              (opt, oi) =>
                `<button class="opt-btn" onclick="answerQuiz(${qi}, ${oi}, this)">${escapeHtml(opt)}</button>`
            )
            .join('')}
        </div>
        <p class="quiz-exp hidden" id="qexp-${qi}">💡 ${escapeHtml(q.explanation)} <span class="source-pill">Sentence #${Number(q.source_sentence || 0)}</span></p>
      </div>
    `
    )
    .join('');
}

window.answerQuiz = (qi, oi, btn) => {
  const card = $(`qcard-${qi}`);
  if (card.dataset.done) return;
  card.dataset.done = '1';

  const q = quizData[qi];
  const buttons = card.querySelectorAll('.opt-btn');
  buttons[q.correct_index].classList.add('correct');

  if (oi === q.correct_index) {
    quizScore++;
  } else {
    btn.classList.add('wrong');
  }

  $('quizScore').textContent = `Score: ${quizScore} / ${quizData.length}`;
  $(`qexp-${qi}`).classList.remove('hidden');
};

$('resetQuizBtn').addEventListener('click', () => renderQuiz(quizData));

// Ask Your Notes
$('askForm').addEventListener('submit', async e => {
  e.preventDefault();
  const text = $('notesInput').value.trim();
  const question = $('askInput').value.trim();
  if (text.length < 20) {
    showToast('Please paste your study notes first.');
    return;
  }

  const res = await fetch('/api/ask', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, question, top_k: 3 }),
  });
  const data = await res.json();

  $('askResults').innerHTML = data.answers.length
    ? data.answers
        .map(
          a => `
          <div class="answer-card">
            <div class="answer-meta">
              <span class="conf-badge">Similarity: ${Number(a.confidence)}%</span>
              <span class="source-pill">${escapeHtml(a.source_ref || `Sentence #${Number(a.source_sentence)}`)}</span>
            </div>
            <p>${escapeHtml(a.passage)}</p>
            ${
              a.matched_terms && a.matched_terms.length
                ? `<div class="matched-terms">Matched: ${a.matched_terms
                    .map(t => `<span class="term-chip">${escapeHtml(t)}</span>`)
                    .join('')}</div>`
                : ''
            }
          </div>
        `
        )
        .join('')
    : '<p class="empty-msg">No matching passages found in your notes.</p>';
});

// SQLite Study History
async function loadHistory() {
  try {
    const res = await fetch('/api/history');
    const data = await res.json();
    const sessions = data.sessions || [];
    if (!sessions.length) {
      $('historyList').innerHTML = '<p class="empty-msg">No saved study sessions yet.</p>';
      return;
    }
    $('historyList').innerHTML = sessions
      .map(
        s => `
        <div class="history-card">
          <div class="history-meta">
            <h4>${escapeHtml(s.title)}</h4>
            <p>${Number(s.word_count)} words • ${escapeHtml(new Date(s.created_at).toLocaleString())}</p>
          </div>
          <div class="history-actions">
            <button class="btn-outline" onclick="loadSession(${Number(s.id)})">Load</button>
            <button class="btn-ghost" onclick="removeSession(${Number(s.id)})">Delete</button>
          </div>
        </div>
      `
      )
      .join('');
  } catch (err) {
    showToast('Failed to load history');
  }
}

window.loadSession = async id => {
  const res = await fetch(`/api/history/${id}`);
  if (!res.ok) return showToast('Session not found');
  const session = await res.json();
  currentTitle = session.title;
  $('notesInput').value = session.full_text;
  $('notesInput').dispatchEvent(new Event('input'));
  renderSummary(session.result);
  renderFlashcards(session.result.flashcards);
  renderQuiz(session.result.quiz);
  document.querySelector('[data-tab="summaryTab"]').click();
  showToast(`Loaded session: ${session.title}`);
};

window.removeSession = async id => {
  const res = await fetch(`/api/history/${id}`, { method: 'DELETE' });
  if (res.ok) {
    showToast('Session deleted');
    loadHistory();
  }
};
