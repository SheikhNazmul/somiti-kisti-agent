// Settings: the somiti's loan rules (grace, term, service charges,
// late fee) plus the admin's own rules and information. Only an admin
// can change them; every new loan is created under the saved rules,
// and the AI assistant answers managers and collectors from the
// admin's notes. The numbers and words themselves are the admin's —
// this page only collects them.
import { api } from '../api.js';
import { can } from '../session.js';
import {
  esc, icon, errorText, errorState, skeletonRows, toast, options,
  confirmDialog, emptyState,
} from '../ui.js';

const FEE_TYPES = [
  { value: 'none', text: 'নেই' },
  { value: 'flat', text: 'এককালীন নির্দিষ্ট টাকা' },
  { value: 'percent', text: 'কিস্তির অঙ্কের শতাংশ (%)' },
];

export async function renderSettings(view, _params, isCurrent) {
  if (!can.manageSettings()) {
    view.innerHTML = `
      <div class="page-head"><div><h1>নিয়ম সেটিংস</h1></div></div>
      <section class="card">${errorState(new Error('শুধু অ্যাডমিন এই পেজটি দেখতে পারেন।'))}</section>`;
    return;
  }

  view.innerHTML = `
    <div class="page-head">
      <div>
        <h1>নিয়ম সেটিংস</h1>
        <p class="sub">ঋণের নিয়মগুলো এখানে বসান — এরপর থেকে যত নতুন ঋণ তৈরি হবে, সব এই নিয়মেই হবে। আগের ঋণগুলো বদলাবে না।</p>
      </div>
    </div>
    <section class="card"><div id="s-body">${skeletonRows(4)}</div></section>
    <section class="card" style="margin-top:16px"><div id="n-body">${skeletonRows(3)}</div></section>
    <section class="card" style="margin-top:16px"><div id="d-body">${skeletonRows(2)}</div></section>`;

  const body = view.querySelector('#s-body');
  let settings;
  try {
    settings = await api.settings.get();
  } catch (e) {
    if (isCurrent()) body.innerHTML = errorState(e);
    return;
  }
  if (!isCurrent()) return;

  body.innerHTML = `
    <form id="s-form" class="form-grid">
      <label class="field"><span>কিস্তির ধরন</span>
        <input class="input" value="সাপ্তাহিক" disabled>
      </label>
      <label class="field"><span>প্রথম কিস্তির আগে ছাড় (grace, দিন)</span>
        <input class="input" type="number" id="s-grace" min="0" max="60" step="1" value="${esc(settings.grace_days)}">
      </label>
      <label class="field"><span>সর্বোচ্চ মেয়াদ (কিস্তির সংখ্যা)</span>
        <input class="input" type="number" id="s-term" min="1" max="104" step="1" value="${esc(settings.max_term_installments)}">
      </label>
      <label class="field"><span>ডিফল্ট সার্ভিস চার্জ (%)</span>
        <input class="input" type="number" id="s-defpct" min="0" max="50" step="0.01" value="${esc(settings.default_service_charge_pct)}">
      </label>
      <label class="field"><span>সর্বোচ্চ সার্ভিস চার্জ (%)</span>
        <input class="input" type="number" id="s-maxpct" min="0" max="50" step="0.01" value="${esc(settings.max_service_charge_pct)}">
      </label>
      <label class="field"><span>দেরি ফি (late fee)</span>
        <select class="select" id="s-feetype">${options(FEE_TYPES, settings.late_fee_type)}</select>
      </label>
      <label class="field"><span>ফি-এর পরিমাণ (টাকা অথবা %)</span>
        <input class="input" type="number" id="s-feeval" min="0" step="0.01" value="${esc(settings.late_fee_value)}">
      </label>
      <label class="field"><span>Due date-এর কত দিন পর থেকে ফি</span>
        <input class="input" type="number" id="s-feeafter" min="0" max="90" step="1" value="${esc(settings.late_fee_after_days)}">
      </label>
      <div class="form-actions">
        <button type="submit" class="btn btn-black" id="s-save">${icon('check', 18)} সংরক্ষণ করুন</button>
      </div>
    </form>
    <p class="small muted" style="margin-top:12px">
      ক্ষুদ্রঋণের (MRA) কাঠামো অনুযায়ী grace কমপক্ষে ১৫ দিন ও এক বছরের ঋণে ৪৬টি সাপ্তাহিক কিস্তি ধরা হয়।
      Late fee-এর কোনো নির্দিষ্ট হার MRA বেঁধে দেয়নি — সমিতি চাইলে এখানে নিজের হার বসাতে পারে; ডিফল্ট অবস্থায় late fee নেই।
      Late fee চালু থাকলে বকেয়া কিস্তির তালিকায় ও সদস্যের balance-এ ফি আলাদা করে দেখা যাবে।
    </p>`;

  const form = view.querySelector('#s-form');
  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const btn = view.querySelector('#s-save');
    btn.disabled = true;
    const payload = {
      grace_days: Number(view.querySelector('#s-grace').value),
      max_term_installments: Number(view.querySelector('#s-term').value),
      default_service_charge_pct: Number(view.querySelector('#s-defpct').value),
      max_service_charge_pct: Number(view.querySelector('#s-maxpct').value),
      late_fee_type: view.querySelector('#s-feetype').value,
      late_fee_value: Number(view.querySelector('#s-feeval').value),
      late_fee_after_days: Number(view.querySelector('#s-feeafter').value),
    };
    try {
      await api.settings.update(payload);
      toast('নিয়ম সংরক্ষণ হয়েছে। নতুন ঋণ এখন থেকে এই নিয়মে তৈরি হবে।');
    } catch (e) {
      toast(errorText(e), 'err');
    } finally {
      btn.disabled = false;
    }
  });

  // ---- The admin's own rules and information (feeds the AI) ----
  const nBody = view.querySelector('#n-body');
  let editingId = null;

  function renderNotes(notes) {
    nBody.innerHTML = `
      <h2 style="margin-bottom:4px">নিজের নিয়ম ও তথ্য</h2>
      <p class="small muted" style="margin-bottom:12px">
        এখানে নিজের ভাষায় যেকোনো নিয়ম বা তথ্য যোগ করুন — যেমন ছুটির নিয়ম, নতুন সদস্যের শর্ত, বিশেষ ঘোষণা।
        সক্রিয় লেখাগুলো AI সহকারীর নিয়মের বইয়ে ঢুকে যায়: ম্যানেজার বা কালেক্টর chat-এ জিজ্ঞেস করলেই AI এখান থেকে উত্তর দেবে।
      </p>
      <form id="n-form" class="form-grid">
        <label class="field full"><span>শিরোনাম</span>
          <input class="input" id="n-title" maxlength="200" placeholder="যেমন: ঈদের ছুটির নিয়ম">
        </label>
        <label class="field full"><span>বিস্তারিত</span>
          <textarea class="input" id="n-content" rows="3" maxlength="5000" placeholder="নিয়ম বা তথ্যটা পরিষ্কার করে লিখুন…"></textarea>
        </label>
        <div class="form-actions">
          <button type="submit" class="btn btn-black" id="n-save">${icon('plus', 18)} যোগ করুন</button>
          <button type="button" class="btn btn-ghost" id="n-cancel" style="display:none">বাতিল</button>
        </div>
      </form>
      <div id="n-list" style="margin-top:14px">
        ${notes.length ? `<div class="list">${notes.map((n) => `
          <div class="row">
            <div class="grow">
              <div class="title">${esc(n.title)} ${n.is_active ? '<span class="badge b-green">সক্রিয়</span>' : '<span class="badge b-grey">নিষ্ক্রিয়</span>'}</div>
              <div class="meta"><span style="white-space:pre-wrap">${esc(n.content)}</span></div>
            </div>
            <div class="actions">
              <button class="btn btn-sm btn-ghost" data-nedit="${n.id}">সম্পাদনা</button>
              <button class="btn btn-sm btn-ghost" data-ntoggle="${n.id}">${n.is_active ? 'নিষ্ক্রিয় করুন' : 'সক্রিয় করুন'}</button>
              <button class="btn btn-sm btn-ghost" data-ndel="${n.id}">মুছুন</button>
            </div>
          </div>`).join('')}</div>` : emptyState('এখনো কোনো নিজের নিয়ম যোগ করা হয়নি।', 'book')}
      </div>`;

    const nForm = nBody.querySelector('#n-form');
    const titleEl = nBody.querySelector('#n-title');
    const contentEl = nBody.querySelector('#n-content');
    const saveBtn = nBody.querySelector('#n-save');
    const cancelBtn = nBody.querySelector('#n-cancel');

    nForm.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const payload = { title: titleEl.value.trim(), content: contentEl.value.trim() };
      if (payload.title.length < 3 || payload.content.length < 5) {
        toast('শিরোনাম ও বিস্তারিত ঠিকমতো লিখুন।', 'err');
        return;
      }
      saveBtn.disabled = true;
      try {
        if (editingId) {
          await api.settings.updateNote(editingId, payload);
          toast('নিয়মটি বদলানো হয়েছে — AI এখন নতুন লেখা থেকে উত্তর দেবে।');
        } else {
          await api.settings.createNote(payload);
          toast('নিয়ম যোগ হয়েছে — AI এখন এটা থেকে উত্তর দিতে পারবে।');
        }
        editingId = null;
        loadNotes();
      } catch (e) {
        toast(errorText(e), 'err');
      } finally {
        saveBtn.disabled = false;
      }
    });

    cancelBtn.addEventListener('click', () => { editingId = null; loadNotes(); });

    nBody.querySelectorAll('[data-nedit]').forEach((b) => b.addEventListener('click', () => {
      const n = notes.find((x) => x.id === Number(b.dataset.nedit));
      if (!n) return;
      editingId = n.id;
      titleEl.value = n.title;
      contentEl.value = n.content;
      saveBtn.innerHTML = `${icon('check', 18)} সংরক্ষণ করুন`;
      cancelBtn.style.display = '';
      titleEl.focus();
    }));

    nBody.querySelectorAll('[data-ntoggle]').forEach((b) => b.addEventListener('click', async () => {
      const n = notes.find((x) => x.id === Number(b.dataset.ntoggle));
      if (!n) return;
      try {
        await api.settings.updateNote(n.id, { is_active: !n.is_active });
        toast(n.is_active ? 'নিষ্ক্রিয় করা হয়েছে — AI আর এটা থেকে উত্তর দেবে না।' : 'সক্রিয় করা হয়েছে — AI এখন এটা থেকে উত্তর দেবে।');
        loadNotes();
      } catch (e) { toast(errorText(e), 'err'); }
    }));

    nBody.querySelectorAll('[data-ndel]').forEach((b) => b.addEventListener('click', async () => {
      const n = notes.find((x) => x.id === Number(b.dataset.ndel));
      if (!n) return;
      const ok = await confirmDialog({
        title: 'মুছে ফেলবেন?',
        message: `"${esc(n.title)}" মুছে যাবে এবং AI আর এটা থেকে উত্তর দেবে না।`,
        confirmText: 'মুছুন',
        danger: true,
      });
      if (!ok) return;
      try {
        await api.settings.deleteNote(n.id);
        toast('মুছে ফেলা হয়েছে।');
        if (editingId === n.id) editingId = null;
        loadNotes();
      } catch (e) { toast(errorText(e), 'err'); }
    }));
  }

  async function loadNotes() {
    try {
      const notes = await api.settings.notes();
      if (isCurrent()) renderNotes(notes);
    } catch (e) {
      if (isCurrent()) nBody.innerHTML = errorState(e);
    }
  }

  loadNotes();

  // ---- PDF documents that feed the AI (e.g. NGO rule books) ----
  const dBody = view.querySelector('#d-body');

  function renderDocs(docs) {
    dBody.innerHTML = `
      <h2 style="margin-bottom:4px">PDF নিয়মের document</h2>
      <p class="small muted" style="margin-bottom:12px">PDF দিলে তার লেখা ছোট ছোট অংশে ভাগ হয়ে AI-এর নিয়মের বইয়ে যোগ হয় — তারপর manager/collector chat-এ জিজ্ঞেস করলে AI ওই document থেকেই উত্তর দেবে। যেমন: NGO/MRA নিয়মের PDF। শুধু লেখা-ওয়ালা PDF পড়া যায়; স্ক্যান করা ছবির PDF পড়া যায় না। সর্বোচ্চ 10 MB।</p>
      <label class="field" style="margin-bottom:12px"><span>PDF ফাইল বাছুন</span>
        <input class="input" type="file" id="d-file" accept=".pdf,application/pdf">
      </label>
      <button class="btn btn-green" id="d-upload">${icon('plus', 16)} PDF যোগ করুন</button>
      <span class="small muted" id="d-status" style="margin-left:10px"></span>
      ${docs.length ? `<div class="list" style="margin-top:14px">${docs.map((d) => `
        <div class="row">
          <div class="grow">
            <div class="title">${esc(d.filename)}</div>
            <div class="meta"><span>${num(d.chunk_count)}টি অংশ AI-এর বইয়ে আছে</span><span>যোগ হয়েছে ${esc(fmtDate(d.created_at))}</span></div>
          </div>
          <div class="actions">
            <button class="btn btn-sm btn-ghost" data-ddel="${d.id}" style="color:var(--red)">মুছুন</button>
          </div>
        </div>`).join('')}</div>` : `<p class="small muted" style="margin-top:12px">এখনো কোনো PDF যোগ করা হয়নি।</p>`}`;
    dBody.querySelector('#d-upload').addEventListener('click', async () => {
      const input = dBody.querySelector('#d-file');
      const status = dBody.querySelector('#d-status');
      if (!input.files || !input.files.length) {
        toast('আগে একটা PDF ফাইল বাছুন।', 'warn');
        return;
      }
      const btn = dBody.querySelector('#d-upload');
      btn.disabled = true;
      status.textContent = 'PDF পড়া হচ্ছে ও AI-এর বইয়ে যোগ হচ্ছে… একটু সময় লাগতে পারে।';
      try {
        const doc = await api.knowledge.uploadDocument(input.files[0]);
        toast(`"${doc.filename}" যোগ হয়েছে — ${num(doc.chunk_count)}টি অংশ এখন AI পড়তে পারবে।`);
        loadDocs();
      } catch (e) {
        toast(errorText(e), 'err', 6000);
        btn.disabled = false;
        status.textContent = '';
      }
    });
    dBody.querySelectorAll('[data-ddel]').forEach((b) => b.addEventListener('click', async () => {
      const d = docs.find((x) => x.id === Number(b.dataset.ddel));
      const ok = await confirmDialog({
        title: 'PDF মুছবেন?',
        message: `"${esc(d.filename)}" মুছে যাবে এবং AI আর এটা থেকে উত্তর দেবে না।`,
        confirmText: 'মুছুন',
        danger: true,
      });
      if (!ok) return;
      try {
        await api.knowledge.deleteDocument(d.id);
        toast('PDF মুছে ফেলা হয়েছে।');
        loadDocs();
      } catch (e) { toast(errorText(e), 'err'); }
    }));
  }

  async function loadDocs() {
    try {
      const docs = await api.knowledge.documents();
      if (isCurrent()) renderDocs(docs);
    } catch (e) {
      if (isCurrent()) dBody.innerHTML = errorState(e);
    }
  }

  loadDocs();
}
