// Web Speech API helpers (Chrome / Edge). Everything degrades to typing when unsupported.
const SR = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null;
export const canListen = !!SR;
export const canSpeak = typeof window !== 'undefined' && 'speechSynthesis' in window;

// 'ur' = Urdu/English mix spoken by Pakistani students: en-IN returns Latin script (Roman Urdu),
// which the examiner can mark; ur-PK would return Urdu script.
export const recLang = (lang) => (lang === 'ur' ? 'en-IN' : 'en-US');

export function speak(text, lang) {
  if (!canSpeak) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text.replace(/`/g, ''));
  u.lang = lang === 'ur' ? 'en-IN' : 'en-US';
  u.rate = 0.98;
  window.speechSynthesis.speak(u);
}
export const stopSpeaking = () => canSpeak && window.speechSynthesis.cancel();

/**
 * Start listening. Calls onText(fullTranscript, interim) as speech arrives.
 * Returns { stop() } ; stop() resolves with { text, duration_s, pauses, latency_s }.
 * `askedAt` = when the question was shown (for answer latency).
 */
export function listen({ lang, askedAt, onText, onError }) {
  const rec = new SR();
  rec.lang = recLang(lang);
  rec.continuous = true;
  rec.interimResults = true;
  let finalText = '';
  let first = null;
  let lastResult = null;
  let pauses = 0;
  let stopped = false;
  const started = Date.now();
  rec.onresult = (e) => {
    const now = Date.now();
    if (first == null) first = now;
    if (lastResult && now - lastResult > 2500) pauses += 1; // long silence inside the answer
    lastResult = now;
    let interim = '';
    for (let i = e.resultIndex; i < e.results.length; i += 1) {
      const r = e.results[i];
      if (r.isFinal) finalText += `${r[0].transcript.trim()} `;
      else interim += r[0].transcript;
    }
    onText(finalText.trim(), interim.trim());
  };
  rec.onerror = (e) => { if (e.error !== 'no-speech' && e.error !== 'aborted') onError?.(e.error === 'not-allowed' ? 'Microphone permission was blocked. Allow the mic in the address bar, or type your answer.' : `Speech recognition error: ${e.error}`); };
  rec.onend = () => { if (!stopped) { try { rec.start(); } catch { /* already running */ } } }; // Chrome stops after silence: keep going
  rec.start();
  return {
    stop: () => new Promise((resolve) => {
      stopped = true;
      rec.onend = () => resolve({ text: finalText.trim(), duration_s: first ? (Date.now() - first) / 1000 : (Date.now() - started) / 1000, pauses, latency_s: first && askedAt ? (first - askedAt) / 1000 : null });
      try { rec.stop(); } catch { resolve({ text: finalText.trim(), duration_s: 0, pauses, latency_s: null }); }
    }),
  };
}
