import { api } from '../api.js';
import { esc, icon, fmtDate, skeletonRows, emptyState, errorState } from '../ui.js';

/* Audit log (admin only): who did what, in the office's own words —
   one row per money- or state-changing action. */
const ACTION_LABELS = {
  'installment.pay': 'কিস্তি আদায়',
  'gata.payment': 'সঞ্চয় জমা',
  'gata.payout': 'সঞ্চয় পে-আউট',
  'loan.create': 'ঋণ তৈরি',
  'loan.status': 'ঋণের অবস্থা বদল',
  'loan.delete': 'ঋণ মোছা',
  'member.create': 'সদস্য তৈরি',
  'member.approve': 'সদস্য অনুমোদন',
  'member.reject': 'সদস্য বাতিল',
  'member.update': 'সদস্য সম্পাদনা',
  'member.delete': 'সদস্য মোছা',
  'user.create': 'ব্যবহারকারী তৈরি',
  'user.update': 'ব্যবহারকারী সম্পাদনা',
  'user.reset_password': 'পাসওয়ার্ড রিসেট',
  'settings.update': 'নিয়ম সেটিংস বদল',
  'complaint.resolve': 'অভিযোগ সমাধান',
};

function detailsText(d) {
  if (!d) return '';
  return Object.entries(d)
    .filter(([, v]) => v !== null && v !== undefined && v !== '')
    .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : v}`)
    .join(' · ');
}

export async function renderAudit(view) {
  view.innerHTML = `
    <div class="page-head">
      <div><h1>অডিট লগ</h1><p class="muted">কে কখন কী বদলেছে — টাকার হিসাবের প্রমাণ।</p></div>
    </div>
    <div class="card"><div id="audit-list">${skeletonRows(6)}</div></div>`;
  const box = view.querySelector('#audit-list');
  try {
    const rows = await api.audit.list();
    if (!rows.length) {
      box.innerHTML = emptyState('কোনো রেকর্ড নেই', 'কোনো কাজ হলেই এখানে জমা হবে।');
      return;
    }
    box.innerHTML = rows.map((r) => `
      <div class="row-item">
        <div class="row-main">
          <div class="row-title">${esc(ACTION_LABELS[r.action] || r.action)} <span class="muted">· ${esc(r.entity_type)} #${esc(r.entity_id ?? '')}</span></div>
          <div class="row-sub">${esc(r.actor_email || 'system')}${detailsText(r.details) ? ` · ${esc(detailsText(r.details))}` : ''}</div>
        </div>
        <div class="row-side"><span class="muted">${esc(fmtDate(String(r.created_at).slice(0, 10)))} ${esc(String(r.created_at).slice(11, 16))}</span></div>
      </div>`).join('');
  } catch (err) {
    box.innerHTML = errorState(err);
  }
}
