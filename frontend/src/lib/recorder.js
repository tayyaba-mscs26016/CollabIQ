// Voice-note recorder: records the mic, then converts the clip to 16 kHz mono WAV
// (small, and accepted by Gemini and every browser's <audio> player).
export const canRecord = typeof navigator !== 'undefined' && !!navigator.mediaDevices?.getUserMedia && typeof window.MediaRecorder !== 'undefined';
export const secureOk = typeof window !== 'undefined' && window.isSecureContext;

export const MAX_SECONDS = 120;

export async function startRecording() {
  if (!secureOk) throw { message: 'The microphone only works on https:// or on the laptop running CollabIQ. Use the https link shown in Team → Share.' };
  if (!canRecord) throw { message: 'This browser cannot record audio. Use Chrome or Edge.' };
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  } catch (e) {
    throw { message: e?.name === 'NotAllowedError' ? 'Microphone permission was blocked. Allow the mic in the address bar and try again.' : 'No microphone found.' };
  }
  const rec = new MediaRecorder(stream);
  const parts = [];
  rec.ondataavailable = (e) => { if (e.data.size) parts.push(e.data); };
  const started = Date.now();
  rec.start(250);
  const ctx = new (window.AudioContext || window.webkitAudioContext)();
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 512;
  ctx.createMediaStreamSource(stream).connect(analyser);
  const buf = new Uint8Array(analyser.fftSize);
  const cleanup = () => { stream.getTracks().forEach((t) => t.stop()); };
  return {
    level() {
      analyser.getByteTimeDomainData(buf);
      let m = 0;
      for (let i = 0; i < buf.length; i += 1) m = Math.max(m, Math.abs(buf[i] - 128));
      return m / 128;
    },
    elapsed: () => (Date.now() - started) / 1000,
    stop: () => new Promise((resolve, reject) => {
      rec.onstop = async () => {
        cleanup();
        try {
          const blob = new Blob(parts, { type: rec.mimeType || 'audio/webm' });
          const wav = await toWav16k(blob, ctx);
          resolve({ wav, duration_s: (Date.now() - started) / 1000 });
        } catch {
          reject({ message: 'The recording could not be processed. Please try again.' });
        } finally { ctx.close(); }
      };
      try { rec.stop(); } catch { cleanup(); reject({ message: 'Recording stopped unexpectedly.' }); }
    }),
    cancel() {
      rec.onstop = null;
      try { rec.stop(); } catch { /* already stopped */ }
      cleanup();
      ctx.close();
    },
  };
}

async function toWav16k(blob, ctx) {
  const audio = await ctx.decodeAudioData(await blob.arrayBuffer());
  const rate = 16000;
  const off = new OfflineAudioContext(1, Math.max(1, Math.ceil(audio.duration * rate)), rate);
  const src = off.createBufferSource();
  src.buffer = audio;
  src.connect(off.destination);
  src.start();
  const data = (await off.startRendering()).getChannelData(0);
  const out = new ArrayBuffer(44 + data.length * 2);
  const v = new DataView(out);
  const w = (o, s) => { for (let i = 0; i < s.length; i += 1) v.setUint8(o + i, s.charCodeAt(i)); };
  w(0, 'RIFF'); v.setUint32(4, 36 + data.length * 2, true); w(8, 'WAVE'); w(12, 'fmt ');
  v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, data.length * 2, true);
  for (let i = 0; i < data.length; i += 1) {
    const x = Math.max(-1, Math.min(1, data[i]));
    v.setInt16(44 + i * 2, x < 0 ? x * 0x8000 : x * 0x7fff, true);
  }
  return new Blob([out], { type: 'audio/wav' });
}

export const fmtSecs = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
