// Users: account management with the owner + area hierarchy — the owner
// (Sheikh's own account) alone creates or changes admin accounts; admins
// create managers (one per area) and collectors for an area.
import { api } from '../api.js';
import { session, can } from '../session.js';
import {
  esc, icon, label, errorText, errorState, emptyState, skeletonRows,
  openModal, confirmDialog, toast, initials, options,
} from '../ui.js';

const ROLE_VALUES = ['admin', 'manager', 'collector'];
const roleOpts = (selected) =>
  options(ROLE_VALUES.map((r) => ({ value: r, text: label('role', r) })), selected);
const areaChecks = (areas, selectedIds) => {
  const sel = new Set((selectedIds || []).map(String));
  return areas.map((a) => `
    <label class="check"><input type="checkbox" name="area_ids" value="${a.id}"${sel.has(String(a.id)) ? ' checked' : ''}> ${esc(a.name)}</label>`).join('');
};
const AREA_CAPS = { manager: 5, collector: 2 };
function readAreaIds(fd, role) {
  const ids = fd.getAll('area_ids').map(Number);
  if (role === 'admin') return [];
  if (!ids.length) throw new Error('ম্যানেজার/কালেক্টরের জন্য অন্তত একটি এলাকা বাছতে হবে');
  if (ids.length > AREA_CAPS[role]) {
    throw new Error(role === 'manager'
      ? 'ম্যানেজার সর্বোচ্চ ৫টি এলাকা পেতে পারে'
      : 'কালেক্টর সর্বোচ্চ ২টি এলাকা পেতে পারে');
  }
  return ids;
}

function roleBadge(role) {
  const cls = role === 'admin' ? 'b-green' : role === 'manager' ? 'b-blue' : 'b-grey';
  return `<span class="badge ${cls}">${esc(label('role', role))}</span>`;
}

export async function renderUsers(view, _params, isCurrent) {
  if (!can.manageUsers()) {
    view.innerHTML = `
      <div class="page-head"><div><h1>ব্যবহারকারী</h1></div></div>
      <section class="card">${errorState(new Error('শুধু অ্যাডমিন এই পেজটি দেখতে পারেন।'))}</section>`;
    return;
  }

  view.innerHTML = `
    <div class="page-head">
      <div>
        <h1>ব্যবহারকারী</h1>
        <p class="sub">কারা কোন role-এ সিস্টেমে ঢুকতে পারবে — নতুন account তৈরি, role বদল, password reset আর সক্রিয়/নিষ্ক্রিয় করা। ম্যানেজার ও কালেক্টর একটি এলাকার জন্য তৈরি হয়; admin account শুধু owner-ই বানাতে ও বদলাতে পারেন।</p>
      </div>
      <div class="head-actions">
        <button class="btn btn-black" id="u-add">${icon('userPlus', 18)} নতুন ব্যবহারকারী</button>
      </div>
    </div>
    <section class="card"><div id="u-list">${skeletonRows(4)}</div></section>`;

  const listEl = view.querySelector('#u-list');
  const meId = session.user ? session.user.id : null;
  let areas = [];
  try { areas = await api.areas.list(); } catch { areas = []; }
  const areaName = (id) => {
    const a = areas.find((x) => x.id === id);
    return a ? a.name : '';
  };
  const userAreaNames = (u) => {
    const ids = u.area_ids && u.area_ids.length
      ? u.area_ids
      : (u.area_id ? [u.area_id] : []);
    return ids.map(areaName).filter(Boolean);
  };

  async function reload() {
    try {
      const users = await api.users.list();
      if (!isCurrent()) return;
      if (!users.length) {
        listEl.innerHTML = emptyState('কোনো ব্যবহারকারী নেই।', 'users');
        return;
      }
      listEl.innerHTML = `<div class="list">${users.map((u) => `
        <div class="row">
          <div class="avatar ${u.is_active ? 'green' : ''}" style="${u.is_active ? '' : 'background:#C9C3BA'}">${esc(initials(u.full_name))}</div>
          <div class="grow">
            <div class="title">${esc(u.full_name)} ${u.is_active ? '' : '<span class="badge b-grey">নিষ্ক্রিয়</span>'} ${u.id === meId ? '<span class="badge b-green">আপনি</span>' : ''}</div>
            <div class="meta"><span>${esc(u.email)}</span>${userAreaNames(u).length ? `<span>এলাকা: ${esc(userAreaNames(u).join(', '))}</span>` : ''}</div>
          </div>
          ${roleBadge(u.role)}
          <div class="actions">
            <button class="btn btn-sm btn-ghost" data-role="${u.id}">Role</button>
            <button class="btn btn-sm btn-ghost" data-pass="${u.id}">Password</button>
            ${u.id !== meId
              ? `<button class="btn btn-sm ${u.is_active ? 'btn-ghost' : 'btn-green'}" data-toggle="${u.id}">${u.is_active ? 'নিষ্ক্রিয় করুন' : 'সক্রিয় করুন'}</button>`
              : ''}
          </div>
        </div>`).join('')}</div>`;
      bind(users);
    } catch (err) {
      if (!isCurrent()) return;
      listEl.innerHTML = errorState(err, 'u-retry');
      const retry = view.querySelector('#u-retry');
      if (retry) retry.addEventListener('click', reload);
    }
  }

  function bind(users) {
    const byIdMap = new Map(users.map((u) => [u.id, u]));

    listEl.querySelectorAll('[data-role]').forEach((b) => b.addEventListener('click', async () => {
      const u = byIdMap.get(b.dataset.role);
      const m = openModal({
        title: 'Role বদলান',
        sub: `${u.full_name} (${u.email})`,
        body: `<div class="form-grid">
          <label class="field full"><span>নতুন role</span>
            <select class="select" name="role" required>${roleOpts(u.role)}</select></label>
          <label class="field full"><span>এলাকা (ম্যানেজার/কালেক্টরের জন্য)</span>
            <span class="checks">${areaChecks(areas, u.area_ids && u.area_ids.length ? u.area_ids : (u.area_id ? [u.area_id] : []))}</span>
            <small>ম্যানেজার সর্বোচ্চ ৫টি, কালেক্টর সর্বোচ্চ ২টি এলাকা — প্রতি এলাকায় ম্যানেজার একজনই।</small></label>
        </div>`,
        submitText: 'সংরক্ষণ করুন',
        onSubmit: async (fd) => {
          const role = String(fd.get('role'));
          const payload = { role, area_ids: readAreaIds(fd, role) };
          const res = await api.users.update(u.id, payload);
          toast(`${u.full_name}-এর role এখন ${label('role', res.role)}`);
          return res;
        },
      });
      const res = await m.done;
      if (res && isCurrent()) reload();
    }));

    listEl.querySelectorAll('[data-pass]').forEach((b) => b.addEventListener('click', async () => {
      const u = byIdMap.get(b.dataset.pass);
      const m = openModal({
        title: 'Password reset',
        sub: `${u.full_name} (${u.email}) — নতুন passwordটি তাকে জানিয়ে দিন।`,
        body: `<div class="form-grid">
          <label class="field full"><span>নতুন password</span>
            <input class="input" type="text" name="new_password" required minlength="8" autocomplete="off" placeholder="কমপক্ষে ৮ অক্ষর"></label>
        </div>`,
        submitText: 'Reset করুন',
        onSubmit: async (fd) => {
          const res = await api.users.resetPassword(u.id, String(fd.get('new_password')));
          toast(`${u.full_name}-এর password বদলানো হয়েছে`);
          return res;
        },
      });
      await m.done;
    }));

    listEl.querySelectorAll('[data-toggle]').forEach((b) => b.addEventListener('click', async () => {
      const u = byIdMap.get(b.dataset.toggle);
      if (u.is_active) {
        const ok = await confirmDialog({
          title: 'নিষ্ক্রিয় করবেন?',
          message: `"${esc(u.full_name)}" আর login করতে পারবেন না। পরে আবার সক্রিয় করা যাবে।`,
          confirmText: 'নিষ্ক্রিয় করুন',
          danger: true,
        });
        if (!ok) return;
      }
      try {
        const res = await api.users.update(u.id, { is_active: !u.is_active });
        toast(res.is_active ? `${u.full_name} আবার সক্রিয়` : `${u.full_name} নিষ্ক্রিয় করা হয়েছে`);
        if (isCurrent()) reload();
      } catch (err) { toast(errorText(err), 'err', 5000); }
    }));
  }

  view.querySelector('#u-add').addEventListener('click', async () => {
    const m = openModal({
      title: 'নতুন ব্যবহারকারী',
      sub: 'তিনি এই email আর password দিয়ে login করবেন।',
      body: `<div class="form-grid">
        <label class="field full"><span>পূর্ণ নাম</span>
          <input class="input" name="full_name" required minlength="3" maxlength="120" placeholder="যেমন: মোঃ কামাল হোসেন"></label>
        <label class="field"><span>ইমেইল</span>
          <input class="input" type="email" name="email" required placeholder="name@example.com"></label>
        <label class="field"><span>Password</span>
          <input class="input" type="text" name="password" required minlength="8" autocomplete="off" placeholder="কমপক্ষে ৮ অক্ষর"></label>
        <label class="field"><span>Role</span>
          <select class="select" name="role" required>${roleOpts('collector')}</select>
          <small>অ্যাডমিন সব পারেন (শুধু owner বানাতে পারেন), ম্যানেজার নিজ এলাকার দেখা + আদায়, কালেক্টর শুধু আদায়।</small></label>
        <label class="field"><span>এলাকা</span>
          <span class="checks">${areaChecks(areas, [])}</span>
          <small>ম্যানেজার/কালেক্টরের জন্য এলাকা বাধ্যতামূলক — ম্যানেজার সর্বোচ্চ ৫টি, কালেক্টর সর্বোচ্চ ২টি; প্রতি এলাকায় ম্যানেজার একজনই।</small></label>
      </div>`,
      submitText: 'Account তৈরি করুন',
      onSubmit: async (fd) => {
        const role = String(fd.get('role'));
        const res = await api.users.create({
          full_name: String(fd.get('full_name')).trim(),
          email: String(fd.get('email')).trim(),
          password: String(fd.get('password')),
          role,
          area_ids: readAreaIds(fd, role),
        });
        toast(`${res.full_name}-এর account তৈরি হয়েছে (${label('role', res.role)})`);
        return res;
      },
    });
    const res = await m.done;
    if (res && isCurrent()) reload();
  });

  reload();
}
