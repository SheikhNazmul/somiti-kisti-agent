// Settings: the somiti's loan rules (grace, term, service charges,
// late fee). Only an admin can change them; every new loan is created
// under the saved rules. The numbers themselves are the admin's —
// this page only collects them.
import { api } from '../api.js';
import { can } from '../session.js';
import {
  esc, icon, errorText, errorState, skeletonRows, toast, options,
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
    <section class="card"><div id="s-body">${skeletonRows(4)}</div></section>`;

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
}
