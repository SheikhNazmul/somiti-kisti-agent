// Public landing page shown to logged-out visitors at the site root.
// Hash-routed app: in-page links scroll with JS so location.hash never changes.
import { icon } from '../ui.js';

const FEATURES = [
  { ic: 'wallet', tint: 'green', title: 'কিস্তি আদায়', text: 'এলাকা ধরে সদস্যের তালিকা, কে দিয়েছে কে বাকি — খেলাপি এক নজরে।' },
  { ic: 'circle', tint: 'orange', title: 'Islamic ঘূর্ণায়মান সঞ্চয়', text: 'প্রতি রাউন্ডে সবাই জমা দেন, লটারিতে একজন পুরো টাকা পান।' },
  { ic: 'phone', tint: 'green', title: 'bKash / Nagad রেকর্ড', text: 'মোবাইলে টাকা এলে TrxID ও নম্বরসহ হিসাব থাকে — cash-ও।' },
  { ic: 'chat', tint: 'ink', title: 'AI সহকারী', text: 'বাংলা বা Banglish-এ প্রশ্ন করুন — সদস্যের হিসাব, খেলাপি, নিয়মের উত্তর।' },
  { ic: 'trophy', tint: 'orange', title: 'Payout-এর ইতিহাস', text: 'কে জিতলেন, কত পেলেন, কীভাবে ও কে দিলেন — সবাই দেখতে পাবেন।' },
  { ic: 'check', tint: 'green', title: 'নিরাপদ ভূমিকা', text: 'Owner, Admin, Manager, Collector — যার যতটুকু ক্ষমতা, ঠিক ততটুকুই।' },
];

const STEPS = [
  { title: 'সদস্য ও এলাকা সাজান', text: 'এলাকা তৈরি করুন, সদস্য যোগ করুন, collector-দের এলাকা ভাগ করে দিন।' },
  { title: 'প্রতিদিন আদায় লিখুন', text: 'কিস্তি বা সঞ্চয়ের জমা — cash, bKash বা Nagad — এক মিনিটে entry।' },
  { title: 'AI-কে জিজ্ঞেস করুন', text: 'কার কত বকেয়া, কে খেলাপি, নিয়ম কী — বাংলায় প্রশ্ন, সঙ্গে সঙ্গে উত্তর।' },
];

const ROLES = [
  { title: 'Owner', text: 'সমিতির মালিক — সবকিছুর নিয়ন্ত্রণ, admin বানাতে পারেন একমাত্র তিনিই।' },
  { title: 'Admin', text: 'নিয়ম ঠিক করেন, সদস্য অনুমোদন দেন, লটারি ও payout চালান।' },
  { title: 'Manager', text: 'নিজের এলাকার (সর্বোচ্চ ৫) supervisor — আদায় দেখেন, payout-ও দিতে পারেন।' },
  { title: 'Collector', text: 'মাঠে আদায় করেন (সর্বোচ্চ ২ এলাকা) — জমা লেখেন, ইতিহাস দেখেন।' },
];

function brand() {
  return `<div class="brand land-brand">
    <div class="brand-mark" aria-hidden="true"><span></span></div>
    <div><div class="brand-name land-wordmark">Kisti Apa</div><div class="brand-sub">কিস্তি ও ঘূর্ণায়মান সঞ্চয়</div></div>
  </div>`;
}

export function renderLanding(root) {
  root.innerHTML = `
    <div class="land">
      <header class="land-header land-wrap">
        ${brand()}
        <nav class="land-nav" aria-label="পরিচিতি">
          <button type="button" data-scroll="features">সুবিধা</button>
          <button type="button" data-scroll="how">কীভাবে চলে</button>
          <button type="button" data-scroll="roles">কে ব্যবহার করে</button>
        </nav>
        <a class="btn btn-black land-header-cta" href="#/login">লগইন করুন</a>
      </header>

      <main>
        <section class="land-hero land-wrap">
          <div class="land-hero-copy">
            <span class="land-badge">বাংলাদেশের সমিতির জন্য তৈরি</span>
            <h1 class="land-h1">সমিতির হিসাব,<br>এক জায়গায় সহজে।</h1>
            <p class="land-lead">সাপ্তাহিক কিস্তি আদায়, Islamic ঘূর্ণায়মান সঞ্চয়ের লটারি ও payout, bKash/Nagad-এর হিসাব — আর বাংলায় প্রশ্ন করলেই উত্তর দেয় AI সহকারী Kisti Apa।</p>
            <div class="land-actions">
              <a class="btn btn-green btn-lg" href="#/login">লগইন করুন →</a>
              <button type="button" class="btn btn-ghost btn-lg" data-scroll="how">কীভাবে চলে দেখুন</button>
            </div>
            <p class="land-note">কিস্তি · ঘূর্ণায়মান সঞ্চয় · AI সহকারী — সব এক app-এ</p>
          </div>

          <div class="land-hero-art">
            <div class="land-card land-chat">
              <div class="land-chat-head">
                <span class="land-dot" aria-hidden="true"></span>
                <b>Kisti Apa · AI সহকারী</b>
                <span class="land-live">Live</span>
              </div>
              <div class="land-bubbles">
                <p class="land-bubble land-bubble-me">Md Sohel Rana kon collector er under?</p>
                <p class="land-bubble land-bubble-ai">Md Sohel Rana Kamrangirchar এলাকার সদস্য। এই এলাকার দায়িত্বপ্রাপ্ত collector হচ্ছেন evan।</p>
              </div>
              <p class="land-caption">আসল data থেকে উত্তর — বানানো নয়</p>
            </div>

            <div class="land-card land-payout">
              <div class="land-payout-top">
                <span class="land-payout-week">${icon('trophy', 18)} Week 2 · বিজয়ী</span>
                <span class="land-payout-amt">৳10,000</span>
              </div>
              <p class="land-payout-meta">Morjina Khatun · bKash · দিয়েছেন: Rasel (Manager)</p>
            </div>
          </div>
        </section>

        <section class="land-section land-wrap" id="features">
          <div class="land-section-head">
            <h2 class="land-h2">কী কী করা যায়</h2>
            <p class="land-sub">একটা সমিতির প্রতিদিনের কাজের সবকিছু — আদায় থেকে হিসাব পর্যন্ত।</p>
          </div>
          <div class="land-grid land-grid-3">
            ${FEATURES.map((f) => `
              <article class="land-card land-feature">
                <div class="land-ico land-ico-${f.tint}">${icon(f.ic, 22)}</div>
                <h3 class="land-h3">${f.title}</h3>
                <p>${f.text}</p>
              </article>`).join('')}
          </div>
        </section>

        <section class="land-section land-wrap" id="how">
          <div class="land-section-head">
            <h2 class="land-h2">কীভাবে চলে</h2>
          </div>
          <ol class="land-grid land-grid-3 land-steps">
            ${STEPS.map((s, i) => `
              <li class="land-card land-step">
                <span class="land-num" aria-hidden="true">${i + 1}</span>
                <h3 class="land-h3">${s.title}</h3>
                <p>${s.text}</p>
              </li>`).join('')}
          </ol>
        </section>

        <section class="land-section land-wrap" id="roles">
          <div class="land-section-head">
            <h2 class="land-h2">কে ব্যবহার করে</h2>
          </div>
          <div class="land-grid land-grid-4">
            ${ROLES.map((r) => `
              <article class="land-role">
                <h3 class="land-h3">${r.title}</h3>
                <p>${r.text}</p>
              </article>`).join('')}
          </div>
        </section>

        <section class="land-wrap">
          <div class="land-cta">
            <h2 class="land-cta-title">আপনার সমিতির হিসাব আজই গুছিয়ে নিন</h2>
            <p>Kisti Apa দিয়ে কিস্তি, সঞ্চয় আর AI সহকারী — এক app-এ।</p>
            <a class="btn btn-white btn-lg" href="#/login">লগইন করুন →</a>
          </div>
        </section>
      </main>

      <footer class="land-footer">
        <div class="land-wrap land-footer-row">
          <span>Kisti Apa — কিস্তি ও ঘূর্ণায়মান সঞ্চয়</span>
          <span class="land-footer-muted">সমিতির জন্য তৈরি · বাংলাদেশ</span>
        </div>
      </footer>
    </div>`;

  // In-page scrolling without touching location.hash (it drives the router).
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  root.querySelectorAll('[data-scroll]').forEach((a) => a.addEventListener('click', (e) => {
    e.preventDefault();
    const target = document.getElementById(a.dataset.scroll);
    if (target) target.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
  }));

  window.scrollTo(0, 0);
}
