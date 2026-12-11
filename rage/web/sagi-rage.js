/* sagi-rage.js: the RAGEbar (GATERAGE/ragesAGIbar immersive 1.4.1) wired to sAGI's own RAGE search.
 *
 * The field asks /ragesearch on sAGI's own address (rage/service.py, mounted by body/rage_bar.py): its corpora
 * (health, lineage), its legs (words, meaning, Elasticsearch when SAGI_ES_URL is set) and agent mode come from
 * /ragesearch/health. It is SEALED: the browser asks nothing of any host but this page's own origin. No remote
 * script is imported (faicey, faice, three.js, voaicey are off), no DeltaVerse count or check, no LUVping, no
 * persona fetched from GitHub, no atlas, no WordPress, and no browser dictation (Chrome would send the audio to
 * Google). What the server does with a question is up to sAGI's settings: the meaning leg asks the embedder at
 * SAGI_EMBED_URL (local Ollama by default), the Elasticsearch leg asks SAGI_ES_URL when set, and agent mode
 * asks sAGI's current chat model (a cloud model if one is chosen). Result links open other sites only when
 * clicked. "/" or the RAGE button opens it; Esc closes it. The field (~70 KB) loads the first time. */
(function () {
  'use strict';
  var BASE = '/rage-ui/';
  window.RAGEBAR = window.RAGEBAR || {
    search: '/ragesearch',
    sealed: true,
    wordpress: false,
    atlas: false,
    deltaverse: false,
    corpus: 'all',
    corpusLabels: { health: 'health (drAIML)', lineage: 'lineage (Savante, Jaimla)' },
    stay: true,
    backdrop: 'clear'
  };
  var state = 0, waiting = '';
  function open(seed) {
    waiting = seed || '';
    if (state === 2 && window.RagebarImmersive) { window.RagebarImmersive.open(waiting); return; }
    if (state === 1) return;
    state = 1;
    var l = document.createElement('link'); l.rel = 'stylesheet'; l.href = BASE + 'ragebar-immersive.css'; document.head.appendChild(l);
    var s = document.createElement('script'); s.src = BASE + 'ragebar-immersive.js';
    s.onload = function () { state = 2; if (window.RagebarImmersive) window.RagebarImmersive.open(waiting); };
    s.onerror = function () { state = 0; };
    document.body.appendChild(s);
  }
  window.SAGIRage = { open: open };
  document.addEventListener('keydown', function (e) {
    if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return;
    var t = e.target, tag = (t && t.tagName) || '';
    if (tag === 'INPUT' || tag === 'TEXTAREA' || (t && t.isContentEditable)) return;   // "/" in the chat stays a "/"
    e.preventDefault(); open('');
  });
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest && e.target.closest('[data-ragebar-open]');
    if (a && state !== 2) { e.preventDefault(); open(''); }
  }, true);
})();
