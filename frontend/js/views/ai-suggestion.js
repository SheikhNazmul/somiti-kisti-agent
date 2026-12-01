// The member's AI suggestion page: he asks a question and the AI
// answers from his own passbook numbers plus the somiti rule book
// (POST /portal/ai-suggestion). He can only ever ask about himself.
import { api, memberTokenStore } from '../api.js';
import { esc, icon, skeletonRows, toast, errorText } from '../ui.js';

const SAMPLES = [
  'আমার বকেয়া কিস্তি কত? কীভাবে শোধ করব?',
  'সঞ্চয়ে নিয়মিত থাকলে আমার লাভ কী?',
  'কিস্তি দেরিতে দিলে কী হয়?',
];

export function renderAiSuggestion(root, { onLogout }) {
  root.innerHTML = `
    <div class="member-top no-print">
      <div class="brand">
        <div class="brand-mark" aria-hidden="true"><span></span></div>
        <div><div class="brand-name">Kisti Apa</div><div class="brand-sub">সদস্য পোর্টাল</div></div>
      </div>
      <button class="btn btn-ghost btn-sm" id="ai-logout">${icon('logout', 16)} লগআউট</button>
    </div>
    <main class="main" style="max-width:820px;margin:0 auto;width:100%">
      <section class="card">
        <div class="pb-head">
          <div>
            <div class="eyebrow">${icon('spark', 16)} AI পরামর্শ</div>
            <h1 style="font-size:24px">আপনার হিসাব নিয়ে জিজ্ঞেস করুন</h1>
            <p class="sub">AI আপনার নিজের কিস্তি, বকেয়া আর সঞ্চয়ের হিসাব দেখে পরামর্শ দেবে</p>
          </div>
          <a class="btn btn-ghost btn-sm" href="#/my">${icon('back', 16)} পাসবুক</a>
        </div>
        <div style="display:flex;flex-wrap:wrap;gap:8px;margin:14px 0">
          ${SAMPLES.map((q) => `<button class="btn btn-ghost btn-sm ai-chip" type="button">${esc(q)}</button>`).join('')}
        </div>
        <form id="ai-form" novalidate>
          <div class="form-error hidden" id="ai-error" role="alert"></div>
          <label class="field"><span>আপনার প্রশ্ন</span>
            <textarea class="input" name="question" rows="3" required minlength="3" maxlength="500" placeholder="এখানে লিখুন…"></textarea></label>
          <button class="btn btn-black" type="submit" id="ai-btn">${icon('send', 16)} পরামর্শ নিন</button>
        </form>
        <div id="ai-answer" style="margin-top:16px"></div>
      </section>
    </main>`;
  root.querySelector('#ai-logout').addEventListener('click', onLogout);
  const view = root.querySelector('main');
  const answerBox = view.querySelector('#ai-answer');
  const input = view.querySelector('textarea[name="question"]');

  const ask = async (question) => {
    const errEl = view.querySelector('#ai-error');
    errEl.classList.add('hidden');
    const btn = view.querySelector('#ai-btn');
    btn.disabled = true;
    answerBox.innerHTML = skeletonRows(2);
    try {
      const res = await api.portal.aiSuggestion(question);
      answerBox.innerHTML = `
        <div style="border:1px solid var(--line);border-radius:12px;padding:14px">
          <div class="eyebrow" style="margin-bottom:8px">${icon('spark', 16)} AI-এর পরামর্শ</div>
          <div style="white-space:pre-wrap;line-height:1.7">${esc(res.reply)}</div>
        </div>`;
    } catch (err) {
      answerBox.innerHTML = '';
      errEl.textContent = errorText(err);
      errEl.classList.remove('hidden');
    }
    btn.disabled = false;
  };

  view.querySelectorAll('.ai-chip').forEach((chip) => {
    chip.addEventListener('click', () => { input.value = chip.textContent.trim(); input.focus(); });
  });
  view.querySelector('#ai-form').addEventListener('submit', (e) => {
    e.preventDefault();
    const q = input.value.trim();
    if (q.length >= 3) ask(q);
  });
  if (!memberTokenStore.get()) return;
}
