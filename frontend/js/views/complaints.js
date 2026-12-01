// Staff complaints page: members send complaints from their portal;
// admin and manager read them here and mark each one resolved once
// the office has acted on it (GET /complaints, POST /complaints/{id}/resolve).
import { api } from '../api.js';
import { can } from '../session.js';
import { esc, icon, fmtDate, skeletonRows, emptyState, errorState, toast } from '../ui.js';

export async function renderComplaints(view, _params, isCurrent) {
  view.innerHTML = `
    <div class="page-head">
      <div><h1>সদস্যদের অভিযোগ</h1><p>সদস্যরা তাদের পোর্টাল থেকে পাঠিয়েছেন — ব্যবস্থা নিয়ে সমাধান হয়েছে চাপ দিন</p></div>
    </div>
    <div id="complaint-list">${skeletonRows(4)}</div>`;
  const box = view.querySelector('#complaint-list');

  const load = async () => {
    let rows;
    try {
      rows = await api.complaints.list();
    } catch (err) {
      if (isCurrent()) box.innerHTML = errorState(err);
      return;
    }
    if (!isCurrent()) return;
    if (!rows.length) { box.innerHTML = emptyState('কোনো অভিযোগ আসেনি।', 'check'); return; }
    box.innerHTML = rows.map((c) => `
      <section class="card" style="margin-bottom:12px">
        <div style="display:flex;justify-content:space-between;gap:10px;align-items:flex-start;flex-wrap:wrap">
          <div>
            <b>${esc(c.member_name || 'সদস্য')}</b>
            <span class="small muted"> · ${esc(c.member_phone || '')} · ${esc(fmtDate((c.created_at || '').slice(0, 10)))}</span>
          </div>
          ${c.status === 'resolved'
            ? '<span class="badge b-green">সমাধান হয়েছে</span>'
            : `<span class="badge b-orange">অপেক্ষমাণ</span>`}
        </div>
        <p style="margin:10px 0 0;line-height:1.7">${esc(c.message)}</p>
        ${c.status !== 'resolved' ? `<div style="margin-top:12px"><button class="btn btn-black btn-sm" data-resolve="${esc(c.id)}">${icon('check', 16)} সমাধান হয়েছে</button></div>` : ''}
      </section>`).join('');
    box.querySelectorAll('[data-resolve]').forEach((btn) => {
      btn.addEventListener('click', async () => {
        btn.disabled = true;
        try {
          await api.complaints.resolve(btn.dataset.resolve);
          toast('অভিযোগ সমাধান হিসেবে চিহ্নিত হয়েছে');
          load();
        } catch (err) {
          toast('হয়নি — আবার চেষ্টা করুন');
          btn.disabled = false;
        }
      });
    });
  };
  load();
}
