// The member's own passbook: what a signed-in member sees — only his
// own hishab, served by GET /portal/me. Read-only, plus a change-
// password form. No staff data ever reaches this page.
import { api } from '../api.js';
import {
  esc, icon, money, num, fmtDate, todayISO, toNumber, accountBadge, loanStatusBadge,
  gataStatusBadge, label, skeletonRows, emptyState, errorState, toast, errorText,
} from '../ui.js';

const METHOD = { cash: 'Cash (নগদ)', bkash: 'bKash (বিকাশ)', nagad: 'Nagad (নগদ)' };

export async function renderMyPassbook(root, { onLogout }) {
  root.innerHTML = `
    <div class="member-top no-print">
      <div class="brand">
        <div class="brand-mark" aria-hidden="true"><span></span></div>
        <div><div class="brand-name">Kisti Apa</div><div class="brand-sub">সদস্য পোর্টাল</div></div>
      </div>
      <button class="btn btn-ghost btn-sm" id="m-logout">${icon('logout', 16)} লগআউট</button>
    </div>
    <main class="main" style="max-width:980px;margin:0 auto;width:100%">${skeletonRows(5)}</main>`;
  root.querySelector('#m-logout').addEventListener('click', onLogout);
  const view = root.querySelector('main');

  let data;
  try {
    data = await api.portal.me();
  } catch (err) {
    if (err.status === 401) return; // memberUnauthorized handler routes to login
    view.innerHTML = errorState(err);
    return;
  }
  const m = data.member;
  const b = data.balance;

  view.innerHTML = `
    <section class="card pb-sheet">
      <div class="pb-head">
        <div>
          <div class="eyebrow">${icon('book', 16)} আমার পাসবুক</div>
          <h1 style="font-size:26px">${esc(m.full_name)}</h1>
          <p class="sub">হিসাবের বিবরণী · ${esc(fmtDate(todayISO()))} পর্যন্ত</p>
        </div>
        <button class="btn btn-black no-print" id="m-print">${icon('book', 16)} প্রিন্ট / PDF</button>
      </div>
      <dl class="kv" style="margin-top:6px">
        <dt>ফোন</dt><dd>${esc(m.phone)}</dd>
        <dt>এলাকা</dt><dd>${esc(data.area_name || '—')}</dd>
        <dt>ধরন</dt><dd>${accountBadge(m.account_type)}</dd>
        <dt>যোগদান</dt><dd>${esc(fmtDate(m.joined_on))}</dd>
        <dt>সদস্য নং</dt><dd>#${esc(m.id)}</dd>
      </dl>

      <h3 class="pb-sec">ঋণের হিসাব</h3>
      <div class="pb-stats">
        <div><span>মোট পরিশোধযোগ্য</span><b>${money(b.loan_total)}</b></div>
        <div><span>মোট জমা</span><b>${money(b.total_paid)}</b></div>
        <div><span>বাকি</span><b>${money(b.remaining)}</b></div>
        <div><span>জরিমানা (মোট)</span><b>${money(b.late_fee_total)}</b></div>
      </div>
      ${data.loans.length ? `<div class="table-wrap"><table class="table">
        <thead><tr><th>ঋণ</th><th class="num">মূল</th><th class="num">চার্জ</th><th class="num">মোট পরিশোধ</th><th class="num">প্রতি কিস্তি</th><th>কিস্তি</th><th>শুরু</th><th>অবস্থা</th></tr></thead>
        <tbody>${data.loans.map((l) => `<tr>
          <td>#${esc(l.id)}</td>
          <td class="num">${money(l.principal)}</td>
          <td class="num">${num(l.service_charge_pct)}%</td>
          <td class="num"><b>${money(l.total_payable)}</b></td>
          <td class="num">${money(l.installment_amount)}</td>
          <td>${num(l.num_installments)}টি</td>
          <td class="nowrap">${esc(fmtDate(l.start_date))}</td>
          <td>${loanStatusBadge(l.status)}</td>
        </tr>`).join('')}</tbody></table></div>` : emptyState('আপনার কোনো ঋণ নেই।', 'wallet')}
      ${data.due_installments.length ? `
        <p class="small muted" style="margin:12px 0 8px">বকেয়া কিস্তি ${num(data.due_installments.length)}টি · মোট বাকি <b style="color:var(--ink)">${money(data.due_installments.reduce((s, i) => s + (toNumber(i.amount_due) - toNumber(i.amount_paid)), 0))}</b></p>
        <div class="table-wrap"><table class="table">
          <thead><tr><th>ঋণ</th><th>কিস্তি</th><th>তারিখ</th><th class="num">কিস্তি</th><th class="num">জমা</th><th class="num">বাকি</th></tr></thead>
          <tbody>${data.due_installments.map((i) => `<tr>
            <td>#${esc(i.loan_id)}</td>
            <td>${num(i.number)}</td>
            <td class="nowrap">${esc(fmtDate(i.due_date))}</td>
            <td class="num">${money(i.amount_due)}</td>
            <td class="num">${money(i.amount_paid)}</td>
            <td class="num"><b>${money(toNumber(i.amount_due) - toNumber(i.amount_paid))}</b></td>
          </tr>`).join('')}</tbody></table></div>` : '<p class="small muted" style="margin-top:12px">আজ পর্যন্ত কোনো বকেয়া কিস্তি নেই।</p>'}

      <h3 class="pb-sec">Islamic ঘূর্ণায়মান সঞ্চয়</h3>
      ${data.groups.length ? `<div class="table-wrap"><table class="table">
        <thead><tr><th>গ্রুপ</th><th class="num">প্রতি রাউন্ডে</th><th>রাউন্ড</th><th>অবস্থা</th><th>এই রাউন্ডে</th></tr></thead>
        <tbody>${data.groups.map((g) => `<tr>
          <td>${esc(g.name)}</td>
          <td class="num">${money(g.amount)}</td>
          <td>${num(g.current_round)}/${num(g.total_rounds)}</td>
          <td>${gataStatusBadge(g.status)}</td>
          <td>${g.status === 'running' ? (g.paid_this_round ? '<span class="badge b-green">দিয়েছেন</span>' : '<span class="badge b-orange">বাকি</span>') : '—'}</td>
        </tr>`).join('')}</tbody></table></div>` : emptyState('আপনি কোনো সঞ্চয় গ্রুপে নেই।', 'circle')}
      ${data.winnings.length ? `<p class="small muted" style="margin:12px 0 8px">আপনি পেয়েছেন ${num(data.winnings.length)} বার:</p>
        <div class="table-wrap"><table class="table">
          <thead><tr><th>গ্রুপ</th><th>রাউন্ড</th><th class="num">টাকা</th><th>মাধ্যম</th><th>তারিখ</th></tr></thead>
          <tbody>${data.winnings.map((w) => `<tr>
            <td>${esc(w.group_name)}</td>
            <td>${num(w.round_number)}</td>
            <td class="num"><b>${money(w.amount)}</b></td>
            <td>${w.payment_method ? esc(METHOD[w.payment_method] || w.payment_method) : 'record নেই'}</td>
            <td class="nowrap">${w.paid_on ? esc(fmtDate(w.paid_on)) : '—'}</td>
          </tr>`).join('')}</tbody></table></div>` : ''}
    </section>

    <section class="card no-print" style="margin-top:18px">
      <div class="card-head"><div><h3>পাসওয়ার্ড বদলান</h3><p>নিরাপত্তার জন্য মাঝে মাঝে পাসওয়ার্ড বদলে নিন</p></div></div>
      <form id="m-pw-form" novalidate style="max-width:420px">
        <div class="form-error hidden" id="m-pw-error" role="alert"></div>
        <label class="field"><span>বর্তমান পাসওয়ার্ড</span>
          <input class="input" type="password" name="old_password" autocomplete="current-password" required></label>
        <label class="field"><span>নতুন পাসওয়ার্ড (কমপক্ষে ৬ অক্ষর)</span>
          <input class="input" type="password" name="new_password" autocomplete="new-password" required minlength="6"></label>
        <button class="btn btn-black" type="submit" id="m-pw-btn">বদলে ফেলুন</button>
      </form>
    </section>`;

  view.querySelector('#m-print').addEventListener('click', () => window.print());
  view.querySelector('#m-pw-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const errEl = view.querySelector('#m-pw-error');
    errEl.classList.add('hidden');
    const btn = view.querySelector('#m-pw-btn');
    btn.disabled = true;
    try {
      await api.portal.changePassword({
        old_password: String(fd.get('old_password')),
        new_password: String(fd.get('new_password')),
      });
      toast('পাসওয়ার্ড বদলে গেছে');
      e.target.reset();
    } catch (err) {
      errEl.textContent = errorText(err);
      errEl.classList.remove('hidden');
    }
    btn.disabled = false;
  });
}
