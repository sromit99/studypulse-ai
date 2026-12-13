const $ = id => document.getElementById(id);
const HISTORY_KEY = 'studypulse_history_v1';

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
  setTimeout(() => el.classList.add('hidden'), 2400);
}

$('notesInput').addEventListener('input', () => {
  const words = $('notesInput').value.trim().split(/\s+/).filter(Boolean).length;
  $('wordCounter').textContent = `${words} word${words === 1 ? '' : 's'}`;
});

$('uploadFileBtn').addEventListener('click', () => $('fileUploadInput').click());
$('fileUploadInput').addEventListener('change', e => {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    currentTitle = file.name;
    $('notesInput').value = String(reader.result || '');
    $('notesInput').dispatchEvent(new Event('input'));
    showToast(`Loaded ${file.name}`);
  };
  reader.readAsText(file);
  e.target.value = '';
});

document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
    tab.classList.add('active');
    $(tab.dataset.tab).classList.add('active');
    if (tab.dataset.tab === 'historyTab') loadHistory();
  });
});

document.querySelectorAll('[data-sample]').forEach(btn => {
  btn.addEventListener('click', () => {
    const item = window.StudyPulseNLP.SAMPLE_NOTES[btn.dataset.sample];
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

$('analyzeBtn').addEventListener('click', () => {
  const text = $('notesInput').value.trim();
  if (text.length < 20) {
    showToast('Please enter at least 20 characters of notes.');
    return;
  }

  const summaryRes = window.StudyPulseNLP.textrankSummarize(
    text,
    Number($('summaryCount').value) || 4
  );
  const fc = window.StudyPulseNLP.generateFlashcards(
    text,
    Number($('flashcardCount').value) || 6
  );
  const qz = window.StudyPulseNLP.generateQuiz(
    text,
    Number($('quizCount').value) || 5
  );

  const payload = { ...summaryRes, flashcards: fc, quiz: qz };
  renderSummary(payload);
  renderFlashcards(fc);
  renderQuiz(qz);
  saveLocalHistory(currentTitle || text.split('\n')[0].slice(0, 50), text, payload);
  showToast('Notes analyzed & saved!');
});

function renderSummary(data) {
  $('statComp').textContent = `${data.stats.compression_percent}%`;
  $('statTime').textContent = `${data.stats.reading_time_min} min`;
  $('statSents').textContent = `${data.stats.summary_sentences} / ${data.stats.original_sentences}`;

  const items = data.summary_sources || [];
  $('summaryList').innerHTML = items.length
    ? items
        .map(s => `<li>${escapeHtml(s.text)} <span class="source-pill">Sentence #${Number(s.sentence_index)}</span></li>`)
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
  const tagText = `${escapeHtml(c.tag)} • ${cardFlipped ? 'Answer' : 'Question'} • Sentence #${Number(c.source_sentence)}`;
  $('flashcardStage').innerHTML = `
    <div class="flashcard" id="activeCard">
      <span class="card-tag">${tagText}</span>
      <div class="card-face">${escapeHtml(cardFlipped ? c.back : c.front)}</div>
      <span class="card-hint">Tap card to flip</span>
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
            .map((opt, oi) => `<button class="opt-btn" onclick="answerQuiz(${qi}, ${oi}, this)">${escapeHtml(opt)}</button>`)
            .join('')}
        </div>
        <p class="quiz-exp hidden" id="qexp-${qi}">💡 ${escapeHtml(q.explanation)} <span class="source-pill">Sentence #${Number(q.source_sentence)}</span></p>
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
  card.querySelectorAll('.opt-btn')[q.correct_index].classList.add('correct');
  if (oi === q.correct_index) quizScore++;
  else btn.classList.add('wrong');
  $('quizScore').textContent = `Score: ${quizScore} / ${quizData.length}`;
  $(`qexp-${qi}`).classList.remove('hidden');
};

$('resetQuizBtn').addEventListener('click', () => renderQuiz(quizData));

$('askForm').addEventListener('submit', e => {
  e.preventDefault();
  const text = $('notesInput').value.trim();
  const question = $('askInput').value.trim();
  if (text.length < 20) return showToast('Please paste your study notes first.');

  const answers = window.StudyPulseNLP.answerQuestion(text, question, 3);
  $('askResults').innerHTML = answers.length
    ? answers
        .map(
          a => `
          <div class="answer-card">
            <div class="answer-meta">
              <span class="conf-badge">Similarity: ${Number(a.confidence)}%</span>
              <span class="source-pill">${escapeHtml(a.source_ref)}</span>
            </div>
            <p>${escapeHtml(a.passage)}</p>
            ${
              a.matched_terms.length
                ? `<div class="matched-terms">Matched: ${a.matched_terms.map(t => `<span class="term-chip">${escapeHtml(t)}</span>`).join('')}</div>`
                : ''
            }
          </div>
        `
        )
        .join('')
    : '<p class="empty-msg">No matching passages found in your notes.</p>';
});

function getHistoryList() {
  try {
    return JSON.parse(localStorage.getItem(HISTORY_KEY) || '[]');
  } catch {
    return [];
  }
}

function saveLocalHistory(title, fullText, result) {
  const list = getHistoryList();
  list.unshift({
    id: Date.now(),
    title: title || 'Study Session',
    created_at: new Date().toISOString(),
    word_count: fullText.split(/\s+/).filter(Boolean).length,
    full_text: fullText,
    result,
  });
  localStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(0, 20)));
}

function loadHistory() {
  const sessions = getHistoryList();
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
}

window.loadSession = id => {
  const session = getHistoryList().find(s => s.id === id);
  if (!session) return;
  currentTitle = session.title;
  $('notesInput').value = session.full_text;
  $('notesInput').dispatchEvent(new Event('input'));
  renderSummary(session.result);
  renderFlashcards(session.result.flashcards);
  renderQuiz(session.result.quiz);
  document.querySelector('[data-tab="summaryTab"]').click();
  showToast(`Loaded: ${session.title}`);
};

window.removeSession = id => {
  const next = getHistoryList().filter(s => s.id !== id);
  localStorage.setItem(HISTORY_KEY, JSON.stringify(next));
  loadHistory();
};
