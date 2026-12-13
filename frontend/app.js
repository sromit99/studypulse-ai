const $ = id => document.getElementById(id);

let flashcards = [];
let cardIndex = 0;
let cardFlipped = false;
let quizData = [];
let quizScore = 0;
let answeredCount = 0;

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

// Tabs
document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    tab.classList.add('active');
    $(tab.dataset.tab).classList.add('active');
  });
});

// Sample notes loader
document.querySelectorAll('[data-sample]').forEach(btn => {
  btn.addEventListener('click', async () => {
    const res = await fetch('/api/sample-notes');
    const samples = await res.json();
    const item = samples[btn.dataset.sample];
    if (item) {
      $('notesInput').value = item.content;
      $('notesInput').dispatchEvent(new Event('input'));
      showToast(`Loaded: ${item.title}`);
    }
  });
});

$('clearBtn').addEventListener('click', () => {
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
        summary_sentences: Number($('summaryCount').value) || 4,
        flashcard_count: Number($('flashcardCount').value) || 6,
        quiz_count: Number($('quizCount').value) || 5,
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
    showToast('Notes analyzed!');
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
            `<li>${s.text} <span class="source-pill">Sentence #${s.sentence_index}</span></li>`
        )
        .join('')
    : '<li class="empty-msg">No summary sentences extracted.</li>';

  $('keywordsWrap').innerHTML = data.keywords
    .map(k => `<span class="kw-badge">${k.term}<small>${k.score}</small></span>`)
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
  $('flashcardStage').innerHTML = `
    <div class="flashcard" id="activeCard">
      <span class="card-tag">${c.tag} • ${cardFlipped ? 'Answer' : 'Question'} ${c.source_sentence ? `• Sentence #${c.source_sentence}` : ''}</span>
      <div class="card-face">${cardFlipped ? c.back : c.front}</div>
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
  answeredCount = 0;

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
        <div class="quiz-q">${qi + 1}. ${q.question}</div>
        <div class="quiz-options">
          ${q.options
            .map(
              (opt, oi) =>
                `<button class="opt-btn" onclick="answerQuiz(${qi}, ${oi}, this)">${opt}</button>`
            )
            .join('')}
        </div>
        <p class="quiz-exp hidden" id="qexp-${qi}">💡 ${q.explanation} <span class="source-pill">Sentence #${q.source_sentence || '?'}</span></p>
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

  answeredCount++;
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
              <span class="conf-badge">Similarity: ${a.confidence}%</span>
              <span class="source-pill">${a.source_ref || `Sentence #${a.source_sentence}`}</span>
            </div>
            <p>${a.passage}</p>
            ${
              a.matched_terms && a.matched_terms.length
                ? `<div class="matched-terms">Matched: ${a.matched_terms
                    .map(t => `<span class="term-chip">${t}</span>`)
                    .join('')}</div>`
                : ''
            }
          </div>
        `
        )
        .join('')
    : '<p class="empty-msg">No matching passages found in your notes.</p>';
});
