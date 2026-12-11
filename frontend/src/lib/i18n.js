// Roman Urdu support: t() for explicit labels + an automatic translator for the whole page.
// When the language is "ur", every piece of interface text (headings, buttons, hints, placeholders,
// notifications, AI-generated sentences) is translated by dictionary + pattern rules (see ur.js).
// Anything not known (names, task titles, chat messages, documents) is left exactly as written.
import { DICT, RULES } from './ur.js';

const cache = new Map();
const splitKeep = (s, re) => s.split(re);

function tryExact(core) {
  if (Object.prototype.hasOwnProperty.call(DICT, core)) return DICT[core];
  for (const [re, rep] of RULES) {
    const m = core.match(re);
    if (m) return typeof rep === 'function' ? rep(...m) : core.replace(re, rep);
  }
  return null;
}

function translateCore(core) {
  let r = tryExact(core);
  if (r != null) return r;
  // sentence by sentence
  const sentences = core.split(/(?<=[.!?])\s+(?=[A-Z“"(])/);
  if (sentences.length > 1) {
    let any = false;
    const out = sentences.map((s) => { const x = translateCore(s); if (x !== s) any = true; return x; });
    if (any) return out.join(' ');
  }
  // "a; b; c" clauses and "a · b · c" segments
  for (const sep of ['; ', ' · ']) {
    if (core.includes(sep)) {
      let any = false;
      const out = core.split(sep).map((s) => { const x = translateCore(s); if (x !== s) any = true; return x; });
      if (any) return out.join(sep);
    }
  }
  // trailing full stop
  if (core.endsWith('.')) { const x = tryExact(core.slice(0, -1)); if (x != null) return x + '.'; }
  // "Label: value"
  const c = core.indexOf(': ');
  if (c > 0 && c < 40) { const head = tryExact(core.slice(0, c + 1)); if (head != null) return head + ' ' + core.slice(c + 2); }
  return core;
}

export function tr(s) {
  if (!s) return s;
  const m = /^(\s*)([\s\S]*?)(\s*)$/.exec(s);
  const core = m[2].replace(/\s+/g, ' ');
  if (!core || !/[A-Za-z]{2}/.test(core)) return s;
  let r = cache.get(core);
  if (r === undefined) { r = translateCore(core); if (cache.size < 5000) cache.set(core, r); }
  return r === core ? s : m[1] + r + m[3];
}

export const makeT = (lang) => (s) => (lang === 'ur' ? tr(s) : s);

// ---------- DOM translator ----------
const ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];
const textState = new WeakMap();   // Text node -> {src, out}
const attrState = new WeakMap();   // Element -> {attr: {src, out}}
let lang = 'en', observer = null, busy = false;

const skip = (el) => !el || /^(SCRIPT|STYLE|TEXTAREA|CODE|PRE)$/i.test(el.tagName) || el.closest?.('[data-notr],[contenteditable="true"],textarea,code');

function doText(n) {
  const st = textState.get(n);
  if (lang !== 'ur') { if (st && n.nodeValue === st.out) n.nodeValue = st.src; textState.delete(n); return; }
  if (st && n.nodeValue === st.out) return;                       // already translated
  const src = n.nodeValue, out = tr(src);
  if (out !== src) { textState.set(n, { src, out }); n.nodeValue = out; } else textState.delete(n);
}
function doAttrs(el) {
  let rec = attrState.get(el);
  for (const a of ATTRS) {
    if (!el.hasAttribute(a)) continue;
    const cur = el.getAttribute(a), st = rec && rec[a];
    if (lang !== 'ur') { if (st && cur === st.out) el.setAttribute(a, st.src); if (st) delete rec[a]; continue; }
    if (st && cur === st.out) continue;
    const out = tr(cur);
    if (out !== cur) { rec = rec || {}; rec[a] = { src: cur, out }; attrState.set(el, rec); el.setAttribute(a, out); }
    else if (st) delete rec[a];
  }
}
function scan(root) {
  if (!root) return;
  if (root.nodeType === 3) { if (!skip(root.parentElement)) doText(root); return; }
  if (root.nodeType !== 1 || skip(root)) return;
  doAttrs(root);
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  let n;
  while ((n = w.nextNode())) {
    if (n.nodeType === 3) { if (!skip(n.parentElement)) doText(n); } else if (!skip(n)) doAttrs(n);
  }
}
function run(fn) { busy = true; try { fn(); } finally { busy = false; } }

export function setDomLang(next) {
  lang = next;
  if (typeof document === 'undefined') return;
  document.documentElement.setAttribute('lang', next === 'ur' ? 'ur-Latn' : 'en');
  if (!observer) {
    observer = new MutationObserver((muts) => {
      if (busy) return;
      run(() => {
        for (const m of muts) {
          if (m.type === 'characterData') { if (!skip(m.target.parentElement)) doText(m.target); }
          else if (m.type === 'attributes') { if (!skip(m.target)) doAttrs(m.target); }
          else m.addedNodes.forEach((n) => scan(n));
        }
      });
    });
    observer.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  }
  run(() => scan(document.body));
}
