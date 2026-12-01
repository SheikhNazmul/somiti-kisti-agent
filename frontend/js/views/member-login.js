// Member login: a somiti member signs in with his phone number and a
// password he set himself. First time? He proves who he is with his
// phone number + NID last 4 and chooses a password (tab 2).
import { api, memberTokenStore } from '../api.js';
import { esc, icon, errorText } from '../ui.js';

export function renderMemberLogin(root, { onLoggedIn }) {
  root.innerHTML = `
    <div class="login-page">
      <div class="login-card" style="grid-template-columns:1fr;max-width:520px">
        <section class="login-form-side" style="gap:18px">
          <div class="brand">
            <div class="brand-mark" aria-hidden="true"><span></span></div>
            <div><div class="brand-name">Kisti Apa</div><div class="brand-sub">সদস্য পোর্টাল</div></div>
          </div>
          <div>
            <h2 style="font-size:26px">সদস্য লগইন</h2>
            <p class="muted" style="margin-top:6px">আপনার ফোন নম্বর আর পাসওয়ার্ড দিয়ে নিজের হিসাব দেখুন।</p>
          </div>
          <div class="seg" id="m-tabs" role="tablist">
            <button data-tab="login" class="on">লগইন</button>
            <button data-tab="set">প্রথমবার? পাসওয়ার্ড সেট করুন</button>
          </div>

          <form id="m-login-form" novalidate>
            <div class="form-error hidden" id="m-login-error" role="alert"></div>
            <label class="field"><span>ফোন নম্বর</span>
              <input class="input" type="tel" name="phone" autocomplete="username" required placeholder="01XXXXXXXXX"></label>
            <label class="field"><span>পাসওয়ার্ড</span>
              <input class="input" type="password" name="password" autocomplete="current-password" required placeholder="••••••••"></label>
            <button class="btn btn-black btn-lg btn-block" type="submit" id="m-login-btn">লগইন করুন ${icon('arrow', 18)}</button>
          </form>

          <form id="m-set-form" class="hidden" novalidate>
            <div class="form-error hidden" id="m-set-error" role="alert"></div>
            <p class="small muted">সদস্য হওয়ার সময় যে ফোন নম্বর দিয়েছিলেন সেটা আর আপনার NID কার্ডের শেষ ৪ সংখ্যা দিন — তারপর নিজের পছন্দের পাসওয়ার্ড বসান।</p>
            <label class="field"><span>ফোন নম্বর</span>
              <input class="input" type="tel" name="phone" required placeholder="01XXXXXXXXX"></label>
            <label class="field"><span>NID-এর শেষ ৪ সংখ্যা</span>
              <input class="input" type="text" name="nid_last4" required maxlength="4" inputmode="numeric" placeholder="যেমন: 1234"></label>
            <label class="field"><span>নতুন পাসওয়ার্ড (কমপক্ষে ৬ অক্ষর)</span>
              <input class="input" type="password" name="new_password" autocomplete="new-password" required minlength="6"></label>
            <label class="field"><span>পাসওয়ার্ড আবার লিখুন</span>
              <input class="input" type="password" name="confirm" autocomplete="new-password" required minlength="6"></label>
            <button class="btn btn-green btn-lg btn-block" type="submit" id="m-set-btn">পাসওয়ার্ড সেট করুন</button>
          </form>

          <p class="tiny muted">পাসওয়ার্ড ভুলে গেলে সমিতির অফিসে যোগাযোগ করুন।</p>
          <div style="display:flex;gap:16px;flex-wrap:wrap">
            <a class="tiny land-back" href="#/">← Kisti Apa পরিচিতি</a>
            <a class="tiny land-back" href="#/login">স্টাফ লগইন →</a>
          </div>
        </section>
      </div>
    </div>`;

  const $ = (s) => root.querySelector(`#${s}`);
  const tabs = root.querySelectorAll('#m-tabs [data-tab]');
  const showTab = (which) => {
    tabs.forEach((b) => b.classList.toggle('on', b.dataset.tab === which));
    $('m-login-form').classList.toggle('hidden', which !== 'login');
    $('m-set-form').classList.toggle('hidden', which !== 'set');
  };
  tabs.forEach((b) => b.addEventListener('click', () => showTab(b.dataset.tab)));

  const fail = (el, err) => {
    el.textContent = errorText(err);
    el.classList.remove('hidden');
  };

  $('m-login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const btn = $('m-login-btn');
    btn.disabled = true;
    btn.textContent = 'অপেক্ষা করুন…';
    $('m-login-error').classList.add('hidden');
    try {
      const res = await api.portal.login(String(fd.get('phone')).trim(), String(fd.get('password')));
      if (!res || !res.access_token) throw new Error('no token');
      memberTokenStore.set(res.access_token);
      onLoggedIn();
    } catch (err) {
      fail($('m-login-error'), err);
      btn.disabled = false;
      btn.innerHTML = `লগইন করুন ${icon('arrow', 18)}`;
    }
  });

  $('m-set-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const errEl = $('m-set-error');
    errEl.classList.add('hidden');
    if (String(fd.get('new_password')) !== String(fd.get('confirm'))) {
      errEl.textContent = 'দুই জায়গায় একই পাসওয়ার্ড লিখুন।';
      errEl.classList.remove('hidden');
      return;
    }
    const btn = $('m-set-btn');
    btn.disabled = true;
    btn.textContent = 'অপেক্ষা করুন…';
    try {
      await api.portal.setPassword({
        phone: String(fd.get('phone')).trim(),
        nid_last4: String(fd.get('nid_last4')).trim(),
        new_password: String(fd.get('new_password')),
      });
      showTab('login');
      const loginErr = $('m-login-error');
      loginErr.textContent = 'পাসওয়ার্ড সেট হয়েছে! এখন ফোন নম্বর আর নতুন পাসওয়ার্ড দিয়ে লগইন করুন।';
      loginErr.classList.remove('hidden');
      loginErr.style.background = 'var(--green-50)';
      loginErr.style.color = 'var(--green-700)';
    } catch (err) {
      fail(errEl, err);
      btn.disabled = false;
      btn.textContent = 'পাসওয়ার্ড সেট করুন';
    }
  });
}
