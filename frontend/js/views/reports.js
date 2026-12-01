// Reports: summary cards + exportable tables (CSV download / print).
// Everything is composed in the browser from existing read endpoints —
// collections totals are the API's own (today / this week / all-time);
// the bokeya table covers installments unpaid up to the picked month's
// end, and the payout table covers payouts recorded in the picked month.
import { api } from '../api.js';
import { session, can } from '../session.js';
import { getAreas, getAllMembers, byId, getDueEnriched } from '../data.js';
import {
  esc, icon, money, num, fmtDate, todayISO, toNumber, label,
  skeletonRows, emptyState, errorState, toast, confirmDialog, errorText,
} from '../ui.js';

const METHOD = { cash: 'Cash', bkash: 'bKash', nagad: 'Nagad' };

function downloadCSV(filename, headers, rows) {
  const q = (v) => {
    const s = String(v ?? '');
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const text = `\ufeff${[headers, ...rows].map((r) => r.map(q).join(',')).join('\r\n')}`;
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
  toast('CSV ডাউনলোড হয়েছে');
}

function monthEndISO(ym) {
  const [y, m] = ym.split('-').map(Number);
  const d = new Date(Date.UTC(y, m, 0));
  return d.toISOString().slice(0, 10);
}

export async function renderReports(view, _params, isCurrent) {
  const nowYm = todayISO().slice(0, 7);
  const state = { month: nowYm };

  view.innerHTML = `
    <div class="page-head">
      <div>
        <div class="eyebrow">${icon('book', 16)} রিপোর্ট</div>
        <h1>রিপোর্ট ও এক্সপোর্ট</h1>
        <p class="sub">সারসংক্ষেপ, বকেয়া তালিকা আর পে-আউটের হিসাব — CSV ডাউনলোড বা প্রিন্ট করা যাবে।</p>
      </div>
      <div class="head-actions no-print">
        <label class="field" style="grid-auto-flow:column;align-items:center;gap:8px">
          <span>মাস</span><input class="input" type="month" id="rep-month" value="${state.month}" style="width:auto">
        </label>
        <button class="btn btn-black" id="rep-print">${icon('book', 16)} প্রিন্ট / PDF</button>
      </div>
    </div>
    <div id="rep-summary" class="grid g-3" style="margin-bottom:18px">${skeletonRows(3)}</div>
    <section class="card" style="margin-bottom:18px">
      <div class="card-head">
        <div><h3>আদায়ের হিসাব</h3><p id="rep-col-sub">কালেক্টর অনুযায়ী আজকের ও মোট আদায়</p></div>
        <button class="btn btn-ghost btn-sm no-print" id="rep-col-csv">${icon('list', 16)} CSV</button>
      </div>
      <div id="rep-collections">${skeletonRows(3)}</div>
    </section>
    <section class="card" style="margin-bottom:18px">
      <div class="card-head">
        <div><h3>বকেয়া তালিকা</h3><p id="rep-due-sub">নির্বাচিত মাস পর্যন্ত পরিশোধ হয়নি এমন কিস্তি</p></div>
        <div class="no-print" style="display:flex;gap:8px">
          ${can.sendReminders() ? `<button class="btn btn-black btn-sm" id="rep-sms">${icon('send', 16)} SMS রিমাইন্ডার</button>` : ''}
          <button class="btn btn-ghost btn-sm" id="rep-due-csv">${icon('list', 16)} CSV</button>
        </div>
      </div>
      <div id="rep-due">${skeletonRows(3)}</div>
    </section>
    <section class="card" style="margin-bottom:18px">
      <div class="card-head">
        <div><h3>সঞ্চয় পে-আউট</h3><p>নির্বাচিত মাসে দেওয়া পে-আউট</p></div>
        <button class="btn btn-ghost btn-sm no-print" id="rep-pay-csv">${icon('list', 16)} CSV</button>
      </div>
      <div id="rep-payouts">${skeletonRows(3)}</div>
    </section>
    <section class="card">
      <div class="card-head">
        <div><h3>সদস্য তালিকা</h3><p>সব সদস্য, এলাকা অনুযায়ী</p></div>
        <button class="btn btn-ghost btn-sm no-print" id="rep-mem-csv">${icon('list', 16)} CSV</button>
      </div>
      <div id="rep-members">${skeletonRows(3)}</div>
    </section>`;

  const $ = (s) => view.querySelector(`#${s}`);
  const csvData = { collections: null, due: null, payouts: null, members: null };
  $('rep-print').addEventListener('click', () => window.print());
  const wireCsv = (btn, key, filename, headers) => {
    $(btn).addEventListener('click', () => {
      if (!csvData[key]) { toast('আগে তথ্য লোড হোক', 'warn'); return; }
      downloadCSV(filename, headers, csvData[key]);
    });
  };
  wireCsv('rep-col-csv', 'collections', 'collections.csv', ['Collector', 'Area', 'Ajker aday (BDT)', 'Mot aday (BDT)']);
  wireCsv('rep-due-csv', 'due', 'bokeya.csv', ['Member', 'Phone', 'Area', 'Loan', 'Kisti no', 'Tarikh', 'Kisti (BDT)', 'Joma (BDT)', 'Baki (BDT)']);
  const smsBtn = $('rep-sms');
  if (smsBtn) {
    smsBtn.addEventListener('click', async () => {
      let status;
      try { status = await api.reminders.status(); } catch { status = null; }
      if (!status || !status.configured) {
        toast('SMS gateway configure করা নেই — আগে সার্ভারে SMS_API_KEY ও SMS_SENDER_ID বসাতে হবে', 'warn', 6000);
        return;
      }
      const yes = await confirmDialog({
        title: 'SMS রিমাইন্ডার পাঠাবেন?',
        body: 'আজ পর্যন্ত বকেয়া আছে এমন প্রতিটি সদস্যকে একটি করে SMS যাবে — কয়টি কিস্তি বকেয়া আর মোট কত টাকা, সেটা লিখে।',
        confirmText: 'পাঠিয়ে দিন',
      });
      if (!yes) return;
      smsBtn.disabled = true;
      try {
        const res = await api.reminders.sendDue();
        toast(`SMS পাঠানো হয়েছে: ${num(res.sent)} জন · ব্যর্থ: ${num(res.failed)} জন (বকেয়া সদস্য ${num(res.members_due)} জন)`, 'ok', 6000);
      } catch (err) {
        toast(errorText(err), 'warn', 6000);
      }
      smsBtn.disabled = false;
    });
  }
  wireCsv('rep-pay-csv', 'payouts', 'payouts.csv', ['Group', 'Round', 'Winner', 'Taka (BDT)', 'Madhyom', 'Diyechen', 'Tarikh']);
  wireCsv('rep-mem-csv', 'members', 'members.csv', ['Member no', 'Naam', 'Phone', 'Area', 'Dhoron', 'Obostha', 'Jogdan']);

  async function loadSummary() {
    try {
      const [members, loans, dueAll, coll] = await Promise.all([
        getAllMembers().catch(() => []),
        api.loans.listAll().catch(() => []),
        api.installments.due({ date: todayISO() }).catch(() => []),
        (can.viewCollectionArea() ? api.collections.area() : api.collections.mine()).catch(() => null),
      ]);
      if (!isCurrent()) return;
      const dueTotal = (dueAll || []).reduce((s, i) => s + (toNumber(i.amount_due) - toNumber(i.amount_paid)), 0);
      const activeLoans = (loans || []).filter((l) => l.status === 'active').length;
      const card = (t, v, sub) => `<section class="card"><div class="small muted">${esc(t)}</div><div class="g-amount" style="margin-top:6px">${v}</div><div class="small muted">${esc(sub)}</div></section>`;
      $('rep-summary').innerHTML = `
        ${card('মোট সদস্য', num((members || []).length), `সক্রিয় ${num((members || []).filter((m) => m.status === 'active').length)} জন`)}
        ${card('সক্রিয় ঋণ', num(activeLoans), `মোট ঋণ ${num((loans || []).length)}টি`)}
        ${card('বকেয়া কিস্তি', num((dueAll || []).length), `মোট বাকি ${money(dueTotal)}`)}
        ${coll && coll.grand_total !== undefined ? card('সর্বমোট আদায়', money(coll.grand_total), `আজ ${money(coll.grand_today)}`) : ''}
        ${coll && coll.collected_total !== undefined ? card('আমার সর্বমোট আদায়', money(coll.collected_total), `আজ ${money(coll.collected_today)}`) : ''}`;
    } catch (err) {
      if (isCurrent()) $('rep-summary').innerHTML = `<div style="grid-column:1/-1">${errorState(err)}</div>`;
    }
  }

  async function loadCollections() {
    const el = $('rep-collections');
    el.innerHTML = skeletonRows(3);
    try {
      if (can.viewCollectionArea()) {
        const data = await api.collections.area();
        if (!isCurrent()) return;
        const rows = data.collectors || [];
        csvData.collections = rows.map((c) => [c.full_name, c.area_name || '', toNumber(c.collected_today), toNumber(c.collected_total)]);
        el.innerHTML = rows.length ? `
          <p class="small muted" style="margin-bottom:10px">আজকের মোট <b style="color:var(--ink)">${money(data.grand_today)}</b> · সর্বমোট <b style="color:var(--ink)">${money(data.grand_total)}</b></p>
          <div class="list">${rows.map((c) => `
            <div class="row">
              <div class="grow"><div class="title">${esc(c.full_name)}</div>
              ${c.area_name ? `<div class="meta"><span>${esc(c.area_name)}</span></div>` : ''}</div>
              <div style="text-align:right"><div class="amount">${money(c.collected_today)}</div>
              <div class="meta"><span>আজ · মোট ${money(c.collected_total)}</span></div></div>
            </div>`).join('')}</div>` : emptyState('কোনো কালেক্টরের আদায় নেই।', 'cash');
      } else {
        const data = await api.collections.mine();
        if (!isCurrent()) return;
        $('rep-col-sub').textContent = 'আমার নিজের আদায়ের হিসাব';
        csvData.collections = [[session.user ? session.user.full_name : 'আমি', '', toNumber(data.collected_today), toNumber(data.collected_total)]];
        el.innerHTML = `<div class="list">
          <div class="row"><div class="grow"><div class="title">আজকের আদায়</div></div><div class="amount">${money(data.collected_today)}</div></div>
          ${data.collected_this_week !== undefined ? `<div class="row"><div class="grow"><div class="title">এই সপ্তাহে</div></div><div class="amount">${money(data.collected_this_week)}</div></div>` : ''}
          <div class="row"><div class="grow"><div class="title">সর্বমোট</div></div><div class="amount">${money(data.collected_total)}</div></div>
        </div>`;
      }
    } catch (err) {
      if (isCurrent()) el.innerHTML = errorState(err);
    }
  }

  async function loadDue() {
    const el = $('rep-due');
    el.innerHTML = skeletonRows(3);
    try {
      const end = monthEndISO(state.month);
      const enriched = await getDueEnriched({ date: end });
      if (!isCurrent()) return;
      const rows = enriched || [];
      csvData.due = rows.map((r) => [
        r.member ? r.member.full_name : '', r.member ? r.member.phone : '', r.area ? r.area.name : '',
        r.inst.loan_id, r.inst.number, r.inst.due_date,
        toNumber(r.inst.amount_due), toNumber(r.inst.amount_paid),
        toNumber(r.inst.amount_due) - toNumber(r.inst.amount_paid),
      ]);
      const total = rows.reduce((s, r) => s + (toNumber(r.inst.amount_due) - toNumber(r.inst.amount_paid)), 0);
      const inMonth = rows.filter((r) => String(r.inst.due_date).startsWith(state.month)).length;
      el.innerHTML = rows.length ? `
        <p class="small muted" style="margin-bottom:10px">${num(rows.length)}টি কিস্তি (এর মধ্যে এই মাসের ${num(inMonth)}টি) · মোট বাকি <b style="color:var(--ink)">${money(total)}</b></p>
        <div class="table-wrap"><table class="table">
          <thead><tr><th>সদস্য</th><th>এলাকা</th><th>ঋণ</th><th>কিস্তি</th><th>তারিখ</th><th class="num">বাকি</th></tr></thead>
          <tbody>${rows.map((r) => `<tr>
            <td>${r.member ? `<a href="#/members/${r.member.id}">${esc(r.member.full_name)}</a>` : `ঋণ #${esc(r.inst.loan_id)}`}</td>
            <td>${esc(r.area ? r.area.name : '—')}</td>
            <td>#${esc(r.inst.loan_id)}</td>
            <td>${num(r.inst.number)}</td>
            <td class="nowrap">${esc(fmtDate(r.inst.due_date))}</td>
            <td class="num"><b>${money(toNumber(r.inst.amount_due) - toNumber(r.inst.amount_paid))}</b></td>
          </tr>`).join('')}</tbody></table></div>` : emptyState('এই মাস পর্যন্ত কোনো বকেয়া নেই।', 'check');
    } catch (err) {
      if (isCurrent()) el.innerHTML = errorState(err);
    }
  }

  async function loadPayouts() {
    const el = $('rep-payouts');
    el.innerHTML = skeletonRows(3);
    try {
      const groups = await api.gata.listAll();
      const lists = await Promise.all(groups.map((g) => api.gata.payouts(g.id).catch(() => [])));
      if (!isCurrent()) return;
      const rows = [];
      groups.forEach((g, i) => (lists[i] || []).forEach((r) => {
        if (r.paid_on && String(r.paid_on).startsWith(state.month)) rows.push({ g, r });
      }));
      csvData.payouts = rows.map(({ g, r }) => [
        g.name, r.round_number, r.winner_name || r.winner_member_id, toNumber(r.amount),
        r.payment_method ? (METHOD[r.payment_method] || r.payment_method) : '', r.paid_by_name || '', r.paid_on || '',
      ]);
      const total = rows.reduce((s, x) => s + toNumber(x.r.amount), 0);
      el.innerHTML = rows.length ? `
        <p class="small muted" style="margin-bottom:10px">${num(rows.length)}টি পে-আউট · মোট <b style="color:var(--ink)">${money(total)}</b></p>
        <div class="table-wrap"><table class="table">
          <thead><tr><th>গ্রুপ</th><th>রাউন্ড</th><th>বিজয়ী</th><th class="num">টাকা</th><th>মাধ্যম</th><th>দিয়েছেন</th><th>তারিখ</th></tr></thead>
          <tbody>${rows.map(({ g, r }) => `<tr>
            <td>${esc(g.name)}</td>
            <td>${num(r.round_number)}</td>
            <td>${esc(r.winner_name || `#${r.winner_member_id}`)}</td>
            <td class="num"><b>${money(r.amount)}</b></td>
            <td>${r.payment_method ? esc(METHOD[r.payment_method] || r.payment_method) : 'record নেই'}</td>
            <td>${esc(r.paid_by_name || '—')}</td>
            <td class="nowrap">${esc(fmtDate(r.paid_on))}</td>
          </tr>`).join('')}</tbody></table></div>` : emptyState('এই মাসে কোনো পে-আউট হয়নি।', 'trophy');
    } catch (err) {
      if (isCurrent()) el.innerHTML = errorState(err);
    }
  }

  async function loadMembers() {
    const el = $('rep-members');
    try {
      const [members, areas] = await Promise.all([getAllMembers(), getAreas().catch(() => [])]);
      if (!isCurrent()) return;
      const areaMap = byId(areas);
      csvData.members = (members || []).map((m) => [
        m.id, m.full_name, m.phone, areaMap.get(m.area_id) ? areaMap.get(m.area_id).name : m.area_id,
        label('accountType', m.account_type), m.status || '', m.joined_on || '',
      ]);
      el.innerHTML = (members || []).length ? `<div class="table-wrap"><table class="table">
        <thead><tr><th>নং</th><th>নাম</th><th>ফোন</th><th>এলাকা</th><th>ধরন</th><th>অবস্থা</th></tr></thead>
        <tbody>${members.map((m) => `<tr>
          <td>#${esc(m.id)}</td>
          <td><a href="#/members/${m.id}">${esc(m.full_name)}</a></td>
          <td>${esc(m.phone)}</td>
          <td>${esc(areaMap.get(m.area_id) ? areaMap.get(m.area_id).name : `#${m.area_id}`)}</td>
          <td>${esc(label('accountType', m.account_type))}</td>
          <td>${esc(m.status === 'active' ? 'সক্রিয়' : m.status === 'pending' ? 'অপেক্ষায়' : m.status || '—')}</td>
        </tr>`).join('')}</tbody></table></div>` : emptyState('কোনো সদস্য নেই।', 'users');
    } catch (err) {
      if (isCurrent()) el.innerHTML = errorState(err);
    }
  }

  $('rep-month').addEventListener('change', (e) => {
    state.month = e.target.value || nowYm;
    loadDue();
    loadPayouts();
  });

  loadSummary();
  loadCollections();
  loadDue();
  loadPayouts();
  loadMembers();
}
