// Entry point: session bootstrap, app shell and hash router.
import { onUnauthorized, onMemberUnauthorized, tokenStore, memberTokenStore } from './api.js';
import { session, can } from './session.js';
import { invalidate } from './data.js';
import { esc, icon, initials, label, errorText } from './ui.js';
import { renderLogin } from './views/login.js';
import { renderMemberLogin } from './views/member-login.js';
import { renderMyPassbook } from './views/my-passbook.js';
import { renderLanding } from './views/landing.js';
import { renderDashboard } from './views/dashboard.js';
import { changePasswordDialog } from './actions.js';
import { renderMembers } from './views/members.js';
import { renderMemberDetail } from './views/member-detail.js';
import { renderLoans } from './views/loans.js';
import { renderGata, renderGataDetail } from './views/gata.js';
import { renderChat } from './views/chat.js';
import { renderUsers } from './views/users.js';
import { renderSettings } from './views/settings.js';
import { renderPassbook } from './views/passbook.js';
import { renderReports } from './views/reports.js';
import { renderComplaints } from './views/complaints.js';
import { renderAiSuggestion } from './views/ai-suggestion.js';
import { renderAudit } from './views/audit.js';

const app = document.getElementById('app');

const NAV = [
  { hash: '#/dashboard', text: 'ড্যাশবোর্ড', short: 'হোম', ic: 'home' },
  { hash: '#/members', text: 'সদস্য', short: 'সদস্য', ic: 'users' },
  { hash: '#/loans', text: 'ঋণ ও বকেয়া', short: 'কিস্তি', ic: 'wallet' },
  { hash: '#/gata', text: 'Islamic ঘূর্ণায়মান সঞ্চয়', short: 'সঞ্চয়', ic: 'circle' },
  { hash: '#/chat', text: 'AI সহকারী', short: 'AI', ic: 'chat' },
  { hash: '#/reports', text: 'রিপোর্ট', short: 'রিপোর্ট', ic: 'book' },
  { hash: '#/complaints', text: 'অভিযোগ', short: 'অভিযোগ', ic: 'alert', mgrOnly: true },
  { hash: '#/users', text: 'ব্যবহারকারী', short: 'ইউজার', ic: 'userPlus', adminOnly: true },
  { hash: '#/settings', text: 'নিয়ম সেটিংস', short: 'নিয়ম', ic: 'sliders', adminOnly: true },
];

const ROUTES = [
  { re: /^#\/dashboard$/, view: renderDashboard },
  { re: /^#\/members$/, view: renderMembers },
  { re: /^#\/members\/(\d+)$/, view: renderMemberDetail },
  { re: /^#\/members\/(\d+)\/passbook$/, view: renderPassbook },
  { re: /^#\/reports$/, view: renderReports },
  { re: /^#\/complaints$/, view: renderComplaints },
  { re: /^#\/loans$/, view: renderLoans },
  { re: /^#\/gata$/, view: renderGata },
  { re: /^#\/gata\/(\d+)$/, view: renderGataDetail },
  { re: /^#\/chat$/, view: renderChat },
  { re: /^#\/users$/, view: renderUsers },
  { re: /^#\/settings$/, view: renderSettings },
  { re: /^#\/audit$/, view: renderAudit },
];

let renderSeq = 0;
let shellMounted = false;

function brandHTML() {
  return `<div class="brand">
    <div class="brand-mark" aria-hidden="true"><span></span></div>
    <div><div class="brand-name">Kisti Apa</div><div class="brand-sub">কিস্তি ও ঘূর্ণায়মান সঞ্চয়</div></div>
  </div>`;
}

function mountShell() {
  const u = session.user;
  app.innerHTML = `
    <div class="shell">
      <aside class="sidebar">
        ${brandHTML()}
        <nav class="nav" aria-label="প্রধান মেনু">
          ${NAV.filter((n) => (!n.adminOnly || can.manageUsers()) && (!n.mgrOnly || can.viewComplaints())).map((n) => `<a href="${n.hash}" data-nav="${n.hash}">${icon(n.ic)}<span>${n.text}</span></a>`).join('')}
        </nav>
        <div class="side-foot">
          <div class="user-card">
            <div class="avatar green">${esc(initials(u.full_name))}</div>
            <div class="who">
              <div class="name">${esc(u.full_name)}</div>
              <span class="badge b-green">${esc(label('role', u.role))}</span>
            </div>
          </div>
          <button class="btn btn-ghost btn-block" data-chpw>${icon('lock', 18)} পাসওয়ার্ড বদলান</button>
          <button class="btn btn-ghost btn-block" data-logout>${icon('logout', 18)} লগআউট</button>
        </div>
      </aside>
      <div class="main-col">
        <header class="topbar">
          ${brandHTML()}
          <div style="display:flex;gap:8px;align-items:center">
            <span class="badge b-green">${esc(label('role', u.role))}</span>
            <button class="icon-btn" data-logout aria-label="লগআউট">${icon('logout', 18)}</button>
          </div>
        </header>
        <main class="main" id="view" tabindex="-1"></main>
      </div>
      <nav class="bottom-nav" aria-label="মোবাইল মেনু">
        ${NAV.filter((n) => (!n.adminOnly || can.manageUsers()) && (!n.mgrOnly || can.viewComplaints())).map((n) => `<a href="${n.hash}" data-nav="${n.hash}">${icon(n.ic, 20)}<span>${n.short}</span></a>`).join('')}
        <a href="#/logout" data-logout>${icon('logout', 20)}<span>বের হন</span></a>
      </nav>
    </div>`;
  app.querySelectorAll('[data-logout]').forEach((b) => b.addEventListener('click', (e) => {
    e.preventDefault();
    logout();
  }));
  app.querySelectorAll('[data-chpw]').forEach((b) => b.addEventListener('click', (e) => {
    e.preventDefault();
    changePasswordDialog(() => logout());
  }));
  shellMounted = true;
}

function setActiveNav(hash) {
  const base = '#/' + (hash.split('/')[1] || '');
  app.querySelectorAll('[data-nav]').forEach((a) => a.classList.toggle('active', a.dataset.nav === base));
}

function logout() {
  session.logout();
  invalidate();
  shellMounted = false;
  if (location.hash !== '#/login') location.hash = '#/login';
  else route();
}

async function route() {
  const seq = ++renderSeq;
  let hash = location.hash || '';

  if (!tokenStore.get()) {
    shellMounted = false;
    // Member portal: a member token opens only his own passbook.
    if (memberTokenStore.get()) {
      const memberLogout = () => {
        memberTokenStore.clear();
        location.hash = '#/member-login';
      };
      if (hash === '#/my/ai') {
        renderAiSuggestion(app, { onLogout: memberLogout });
        return;
      }
      if (hash !== '#/my') history.replaceState(null, '', '#/my');
      renderMyPassbook(app, { onLogout: memberLogout });
      return;
    }
    if (hash === '#/member-login' || hash === '#/my' || hash === '#/my/ai') {
      if (hash !== '#/member-login') history.replaceState(null, '', '#/member-login');
      renderMemberLogin(app, {
        onLoggedIn: () => { location.hash = '#/my'; },
      });
      return;
    }
    if (hash === '' || hash === '#' || hash === '#/') {
      renderLanding(app);
      return;
    }
    if (hash !== '#/login') { history.replaceState(null, '', '#/login'); }
    renderLogin(app, {
      onLoggedIn: () => {
        const next = sessionStorage.getItem('isc_next');
        sessionStorage.removeItem('isc_next');
        location.hash = next && next !== '#/login' ? next : '#/dashboard';
      },
    });
    return;
  }

  if (!session.user) {
    app.innerHTML = `<div class="boot"><div class="brand-mark big"><span></span></div><p class="boot-text">আপনার তথ্য লোড হচ্ছে…</p></div>`;
    try {
      await session.loadMe();
    } catch (err) {
      if (err.status === 401) return; // handled by onUnauthorized
      app.innerHTML = `<div class="boot"><div class="brand-mark big"><span></span></div>
        <p class="boot-text">${esc(errorText(err))}</p>
        <button class="btn btn-black" id="boot-retry">${icon('refresh', 18)} আবার চেষ্টা</button></div>`;
      document.getElementById('boot-retry').addEventListener('click', route);
      return;
    }
    if (seq !== renderSeq) return;
  }

  if (hash === '' || hash === '#' || hash === '#/' || hash === '#/login') {
    history.replaceState(null, '', '#/dashboard');
    hash = '#/dashboard';
  }

  if (!shellMounted || !document.getElementById('view')) mountShell();
  setActiveNav(hash);

  const view = document.getElementById('view');
  const match = ROUTES.map((r) => ({ r, m: hash.match(r.re) })).find((x) => x.m);
  if (!match) {
    history.replaceState(null, '', '#/dashboard');
    setActiveNav('#/dashboard');
    renderDashboard(view, [], () => seq === renderSeq);
    return;
  }
  window.scrollTo(0, 0);
  const isCurrent = () => seq === renderSeq;
  try {
    await match.r.view(view, match.m.slice(1), isCurrent);
  } catch (err) {
    if (!isCurrent() || err.status === 401) return;
    view.innerHTML = `<div class="error-box">${esc(errorText(err))}</div>`;
  }
}

onMemberUnauthorized(() => {
  memberTokenStore.clear();
  if (location.hash !== '#/member-login') location.hash = '#/member-login';
  else route();
});

onUnauthorized(() => {
  const h = location.hash;
  if (h && h !== '#/login') sessionStorage.setItem('isc_next', h);
  session.logout();
  invalidate();
  shellMounted = false;
  if (location.hash !== '#/login') location.hash = '#/login';
  else route();
});

window.addEventListener('hashchange', route);
route();
