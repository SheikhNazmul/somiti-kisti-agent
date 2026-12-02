// Member passbook: one printable statement page for a single member —
// profile, loan hishab (balance), loans, bokeya kisti, and the member's
// Islamic ঘূর্ণায়মান সঞ্চয় groups + winnings. Built only from existing
// read endpoints; nothing here writes data.
import { api } from '../api.js';
import { getAreas, byId, getDueEnriched } from '../data.js';
import {
  esc, icon, money, num, fmtDate, todayISO, toNumber, accountBadge, loanStatusBadge,
  gataStatusBadge, label, skeletonRows, emptyState, errorState,
} from '../ui.js';

const METHOD = { cash: 'Cash (নগদ)', bkash: 'bKash (বিকাশ)', nagad: 'Nagad (নগদ)' };

export async function renderPassbook(view, params, isCurrent) {
  const id = Number(params[0]);
  view.innerHTML = `<a class="back-link no-print" href="#/members/${id}">${icon('back', 16)} সদস্যের বিবরণ</a>${skeletonRows(5)}`;

  let member; let areas; let balance; let loans;
  try {
    [member, areas, balance, loans] = await Promise.all([
      api.members.get(id),
      getAreas().catch(() => []),
      api.members.balance(id),
      api.loans.listAll({ member_id: id }).catch(() => []),
    ]);
  } catch (err) {
    if (!isCurrent()) return;
    view.innerHTML = `<a class="back-link no-print" href="#/members/${id}">${icon('back', 16)} সদস্যের বিবরণ</a>${errorState(err)}`;
    return;
  }
  if (!isCurrent()) return;
  const area = byId(areas).get(member.area_id);

  view.innerHTML = `
    <a class="back-link no-print" href="#/members/${id}">${icon('back', 16)} সদস্যের বিবরণ</a>
    <section class="card pb-sheet">
      <div class="pb-head">
        <div>
          <div class="eyebrow">${icon('book', 16)} Kisti Apa</div>
          <h1 style="font-size:26px">সদস্য পাসবুক</h1>
          <p class="sub">হিসাবের বিবরণী · ${esc(fmtDate(todayISO()))} পর্যন্ত</p>
        </div>
        <button class="btn btn-black no-print" id="pb-print">${icon('book', 16)} প্রিন্ট / PDF</button>
      </div>

      <dl class="kv" style="margin-top:6px">
        <dt>নাম</dt><dd><b>${esc(member.full_name)}</b></dd>
        <dt>ফোন</dt><dd>${esc(member.phone)}</dd>
        ${member.nid_last4 ? `<dt>NID (শেষ ৪)</dt><dd>${esc(member.nid_last4)}</dd>` : ''}
        <dt>এলাকা</dt><dd>${esc(area ? area.name : `#${member.area_id}`)}${area ? ` · আদায়ের দিন: ${esc(label('day', area.collection_day))}` : ''}</dd>
        <dt>ধরন</dt><dd>${accountBadge(member.account_type)}</dd>
        <dt>যোগদান</dt><dd>${esc(fmtDate(member.joined_on))}</dd>
        <dt>সদস্য নং</dt><dd>#${esc(member.id)}</dd>
      </dl>

      <h3 class="pb-sec">ঋণের হিসাব</h3>
      <div class="pb-stats">
        <div><span>মোট পরিশোধযোগ্য</span><b>${money(balance.loan_total)}</b></div>
        <div><span>মোট জমা</span><b>${money(balance.total_paid)}</b></div>
        <div><span>বাকি</span><b>${money(balance.remaining)}</b></div>
        <div><span>জরিমানা (মোট)</span><b>${money(balance.late_fee_total)}</b></div>
      </div>
      <div id="pb-loans">${skeletonRows(2)}</div>
      <div id="pb-due">${skeletonRows(2)}</div>

      <h3 class="pb-sec">জমার ইতিহাস</h3>
      <div id="pb-payments">${skeletonRows(2)}</div>

      <h3 class="pb-sec">Islamic ঘূর্ণায়মান সঞ্চয়</h3>
      <div id="pb-gata">${skeletonRows(2)}</div>

      <p class="small muted" style="margin-top:18px">এই পাসবুকটি Kisti Apa সিস্টেম থেকে তৈরি। জমার পদ্ধতিসহ প্রতিটি কিস্তির বিবরণ সদস্যের বিবরণ পেজে পাওয়া যাবে।</p>
    </section>`;

  const $ = (s) => view.querySelector(`#${s}`);
  $('pb-print').addEventListener('click', () => window.print());

  // Loans table
  const loansEl = $('pb-loans');
  if (!loans.length) {
    loansEl.innerHTML = emptyState('এই সদস্যের কোনো ঋণ নেই।', 'wallet');
  } else {
    loansEl.innerHTML = `<div class="table-wrap"><table class="table">
      <thead><tr><th>ঋণ</th><th class="num">মূল</th><th class="num">চার্জ</th><th class="num">মোট পরিশোধ</th><th class="num">প্রতি কিস্তি</th><th>কিস্তি</th><th>শুরু</th><th>অবস্থা</th></tr></thead>
      <tbody>${loans.map((l) => `<tr>
        <td>#${esc(l.id)}</td>
        <td class="num">${money(l.principal)}</td>
        <td class="num">${num(l.service_charge_pct)}%</td>
        <td class="num"><b>${money(l.total_payable)}</b></td>
        <td class="num">${money(l.installment_amount)}</td>
        <td>${num(l.num_installments)}টি</td>
        <td class="nowrap">${esc(fmtDate(l.start_date))}</td>
        <td>${loanStatusBadge(l.status)}</td>
      </tr>`).join('')}</tbody></table></div>`;
  }

  // Bokeya kisti (unpaid, due up to today) for this member's loans
  try {
    const enriched = await getDueEnriched({ date: todayISO() });
    if (!isCurrent()) return;
    const mine = (enriched || []).filter((r) => r.member && r.member.id === id);
    const dueEl = $('pb-due');
    if (!mine.length) {
      dueEl.innerHTML = `<p class="small muted" style="margin-top:12px">আজ পর্যন্ত কোনো বকেয়া কিস্তি নেই।</p>`;
    } else {
      const total = mine.reduce((s, r) => s + (toNumber(r.inst.amount_due) - toNumber(r.inst.amount_paid)), 0);
      dueEl.innerHTML = `
        <p class="small muted" style="margin:12px 0 8px">বকেয়া কিস্তি ${num(mine.length)}টি · মোট বাকি <b style="color:var(--ink)">${money(total)}</b></p>
        <div class="table-wrap"><table class="table">
          <thead><tr><th>ঋণ</th><th>কিস্তি</th><th>তারিখ</th><th class="num">কিস্তি</th><th class="num">জমা</th><th class="num">বাকি</th></tr></thead>
          <tbody>${mine.map((r) => `<tr>
            <td>#${esc(r.inst.loan_id)}</td>
            <td>${num(r.inst.number)}</td>
            <td class="nowrap">${esc(fmtDate(r.inst.due_date))}</td>
            <td class="num">${money(r.inst.amount_due)}</td>
            <td class="num">${money(r.inst.amount_paid)}</td>
            <td class="num"><b>${money(toNumber(r.inst.amount_due) - toNumber(r.inst.amount_paid))}</b></td>
          </tr>`).join('')}</tbody></table></div>`;
    }
  } catch {
    if (isCurrent()) $('pb-due').innerHTML = `<p class="small muted" style="margin-top:12px">বকেয়া তালিকা লোড হয়নি।</p>`;
  }

  // Joma-r itihash: every payment this member made, from the ledger
  try {
    const payments = await api.installments.memberPayments(id);
    if (!isCurrent()) return;
    const el = $('pb-payments');
    if (!payments.length) {
      el.innerHTML = `<p class="small muted" style="margin-top:12px">এখনো কোনো জমা পড়েনি।</p>`;
    } else {
      el.innerHTML = `<div class="table-wrap"><table class="table">
        <thead><tr><th>তারিখ</th><th>কিস্তি</th><th class="num">জমা</th><th>পদ্ধতি</th><th>নিয়েছেন</th></tr></thead>
        <tbody>${payments.map((r) => `<tr>
          <td class="nowrap">${esc(fmtDate(r.paid_on))}</td>
          <td>${num(r.installment_number)}</td>
          <td class="num"><b>${money(r.amount)}</b></td>
          <td>${esc(METHOD[r.payment_method] || r.payment_method)}${r.transaction_id ? ` · ${esc(r.transaction_id)}` : ''}</td>
          <td>${esc(r.collected_by_name || '—')}</td>
        </tr>`).join('')}</tbody></table></div>`;
    }
  } catch {
    if (isCurrent()) $('pb-payments').innerHTML = `<p class="small muted" style="margin-top:12px">জমার ইতিহাস লোড হয়নি।</p>`;
  }

  // Sanchay: which groups this member belongs to + what they won
  try {
    const groups = await api.gata.listAll();
    const [statuses, payoutsList] = await Promise.all([
      Promise.all(groups.map((g) => api.gata.status(g.id).catch(() => null))),
      Promise.all(groups.map((g) => api.gata.payouts(g.id).catch(() => []))),
    ]);
    if (!isCurrent()) return;
    const mineGroups = [];
    const winnings = [];
    groups.forEach((g, i) => {
      const s = statuses[i];
      if (s && [...s.paid_member_ids, ...s.unpaid_member_ids].includes(id)) {
        mineGroups.push({ g, s, paidNow: s.paid_member_ids.includes(id) });
      }
      (payoutsList[i] || []).forEach((r) => {
        if (r.winner_member_id === id) winnings.push({ g, r });
      });
    });
    const el = $('pb-gata');
    if (!mineGroups.length && !winnings.length) {
      el.innerHTML = emptyState('এই সদস্য কোনো সঞ্চয় গ্রুপে নেই।', 'circle');
      return;
    }
    el.innerHTML = `
      ${mineGroups.length ? `<div class="table-wrap"><table class="table">
        <thead><tr><th>গ্রুপ</th><th class="num">প্রতি রাউন্ডে</th><th>রাউন্ড</th><th>অবস্থা</th><th>এই রাউন্ডে</th></tr></thead>
        <tbody>${mineGroups.map(({ g, s, paidNow }) => `<tr>
          <td><a href="#/gata/${g.id}">${esc(g.name)}</a></td>
          <td class="num">${money(g.amount)}</td>
          <td>${num(s.current_round)}/${num(s.total_rounds)}</td>
          <td>${gataStatusBadge(g.status)}</td>
          <td>${g.status === 'running' ? (paidNow ? '<span class="badge b-green">দিয়েছেন</span>' : '<span class="badge b-orange">বাকি</span>') : '—'}</td>
        </tr>`).join('')}</tbody></table></div>` : ''}
      ${winnings.length ? `<p class="small muted" style="margin:12px 0 8px">পেয়েছেন ${num(winnings.length)} বার:</p>
        <div class="table-wrap"><table class="table">
          <thead><tr><th>গ্রুপ</th><th>রাউন্ড</th><th class="num">টাকা</th><th>মাধ্যম</th><th>তারিখ</th></tr></thead>
          <tbody>${winnings.map(({ g, r }) => `<tr>
            <td>${esc(g.name)}</td>
            <td>${num(r.round_number)}</td>
            <td class="num"><b>${money(r.amount)}</b></td>
            <td>${r.payment_method ? esc(METHOD[r.payment_method] || r.payment_method) : 'record নেই'}</td>
            <td class="nowrap">${r.paid_on ? esc(fmtDate(r.paid_on)) : '—'}</td>
          </tr>`).join('')}</tbody></table></div>` : ''}`;
  } catch {
    if (isCurrent()) $('pb-gata').innerHTML = emptyState('সঞ্চয়ের তথ্য লোড হয়নি।', 'info');
  }
}
