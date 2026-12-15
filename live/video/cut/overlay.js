// injected into both recordings: caption bar + title cards
window.__ov = (() => {
  const st = document.createElement('style');
  st.textContent = `#q2-strip{display:none!important}.q2sp-cap{display:none!important}
  #vcap{position:fixed;left:50%;bottom:34px;transform:translateX(-50%);z-index:99999;max-width:1080px;padding:14px 24px;border-radius:14px;background:rgba(20,20,19,.88);color:#fff;font:600 26px/1.3 ui-sans-serif,system-ui,-apple-system,sans-serif;text-align:center;box-shadow:0 8px 30px rgba(0,0,0,.25);transition:opacity .35s;opacity:0;pointer-events:none}
  #vcap.on{opacity:1}
  #vcard{position:fixed;inset:0;z-index:100000;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;background:#faf9f5;color:#1f1e1d;transition:opacity .5s;opacity:0;pointer-events:none;text-align:center;padding:0 120px}
  #vcard.on{opacity:1}#vcard h1{font:600 54px/1.15 ui-serif,Georgia,serif;margin:0;max-width:1100px}#vcard p{font:400 26px/1.4 ui-sans-serif,system-ui,sans-serif;color:#6b6a66;margin:0;max-width:1000px}
  #vcard .k{font:600 18px ui-sans-serif,system-ui;color:#c96442;letter-spacing:.08em;text-transform:uppercase}`;
  document.head.appendChild(st);
  const c = document.createElement('div'); c.id = 'vcap'; document.body.appendChild(c);
  const k = document.createElement('div'); k.id = 'vcard'; document.body.appendChild(k);
  return {
    cap(t) { if (!t) { c.classList.remove('on'); return; } c.textContent = t; c.classList.add('on'); },
    card(kick, h, p) { if (!h) { k.classList.remove('on'); return; } k.innerHTML = `${kick ? `<div class="k">${kick}</div>` : ''}<h1>${h}</h1>${p ? `<p>${p}</p>` : ''}`; k.classList.add('on'); },
  };
})();
