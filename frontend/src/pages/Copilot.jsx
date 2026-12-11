import { useEffect, useRef, useState } from 'react';
import Icon from '../components/icons.jsx';
import { Button, Card, PageHeader, Pill } from '../components/ui.jsx';
import { useApp } from '../context/AppContext.jsx';
import { api } from '../services/api.js';
import { canListen, canSpeak, listen, speak, stopSpeaking } from '../lib/speech.js';

const EXAMPLES = ['Who did the most work?', 'What is overdue?', 'Usman ne kya kaam kiya?', 'Next deadline kab hai?', 'Is the team balanced?', 'Summarise this week for the supervisor'];

export default function Copilot({ project }) {
  const { t, ai, lang, toast } = useApp();
  const [voiceOn, setVoiceOn] = useState(false);   // read answers aloud
  const [hearing, setHearing] = useState(null);     // active speech recognition
  const [heard, setHeard] = useState('');
  const [msgs, setMsgs] = useState([{ role: 'model', text: `Hi! Ask me anything about “${project.title.split(' (')[0]}” - who is doing what, what is late, how balanced the team is. I answer only from your project’s own data.` }]);
  const [q, setQ] = useState('');
  const [busy, setBusy] = useState(false);
  const end = useRef(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }); }, [msgs.length]);
  const ask = async (question) => {
    const text = (question ?? q).trim();
    if (!text) return;
    setQ(''); setBusy(true);
    const history = msgs.slice(1).map(({ role, text: x }) => ({ role, text: x }));
    setMsgs((m) => [...m, { role: 'user', text }]);
    try {
      const r = await api.post(`/api/projects/${project.id}/copilot`, { question: text, history });
      setMsgs((m) => [...m, { role: 'model', text: r.answer, method: r.method, note: r.note }]);
      if (voiceOn) speak(r.answer, lang);
    } catch (x) { setMsgs((m) => [...m, { role: 'model', text: x.message, error: true }]); } finally { setBusy(false); }
  };
  useEffect(() => () => stopSpeaking(), []);
  const mic = async () => {
    if (hearing) {
      const r = await hearing.stop();
      setHearing(null); setHeard('');
      if (r.text) ask(r.text); else toast('No speech heard - try again', 'info');
      return;
    }
    if (!window.isSecureContext) { toast('The mic only works on https:// or on the laptop running CollabIQ.', 'error'); return; }
    stopSpeaking();
    try {
      setHearing(listen({ lang, onText: (f, i) => setHeard(`${f} ${i}`.trim()), onError: (e) => { toast(e, 'error'); setHearing(null); } }));
    } catch { toast('Speech recognition is not available in this browser - use Chrome or Edge.', 'error'); }
  };
  return (
    <>
      <PageHeader eyebrow="Generative AI · grounded in project data" title="Team Copilot" actions={canSpeak ? <Button variant="ghost" icon={voiceOn ? 'volume' : 'volumeOff'} onClick={() => { setVoiceOn(!voiceOn); if (voiceOn) stopSpeaking(); }}>{voiceOn ? 'Answers read aloud' : 'Read answers aloud'}</Button> : null} subtitle={ai?.gemini ? 'Gemini writes the answer from facts the app computed (contribution, tasks, milestones, chat).' : 'Built-in answers for common questions. Add a Gemini key for free-form questions in English or Roman Urdu.'} />
      <Card className="flex flex-col" style={{ height: 'calc(100vh - 230px)', minHeight: 460 }}>
        <div className="flex-1 overflow-y-auto scroll-thin p-5 space-y-4">
          {msgs.map((m, i) => (
            <div key={i} className={`flex gap-3 ${m.role === 'user' ? 'flex-row-reverse' : ''}`}>
              {m.role === 'model' && <span className="w-8 h-8 rounded-xl grid place-items-center text-white shrink-0" style={{ background: 'var(--grad)' }}><Icon name="bot" size={16} /></span>}
              <div className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}>
                <div className={`bubble ${m.role === 'user' ? 'bubble-me' : 'bubble-them'}`} style={m.error ? { color: 'var(--danger)' } : undefined}>{m.text}</div>
                {m.method && <div className="mt-1"><Pill level="info">{m.method === 'gemini' ? 'Gemini' : 'Built-in'}</Pill>{m.note && <span className="text-[10.5px] text-faint ml-2">{m.note}</span>}</div>}
              </div>
            </div>
          ))}
          {busy && <div className="flex gap-2 items-center text-sm text-muted"><span className="w-4 h-4 rounded-full border-2 border-current border-t-transparent animate-spin" />Thinking…</div>}
          <div ref={end} />
        </div>
        <div className="px-4 pt-2 flex flex-wrap gap-2">{EXAMPLES.map((e) => <button key={e} className="chip chip-btn" onClick={() => ask(e)} disabled={busy}>{e}</button>)}</div>
        <form className="p-4 flex gap-2" onSubmit={(e) => { e.preventDefault(); ask(); }}>
          <input className="input !h-11" value={hearing ? heard : q} onChange={(e) => setQ(e.target.value)} readOnly={!!hearing} placeholder={hearing ? 'Listening… ask your question, then press Stop' : t('Ask about your project…')} maxLength={1000} aria-label="Question" />
          {canListen && <Button type="button" variant={hearing ? 'danger' : 'ghost'} className="!h-11" icon={hearing ? 'stop' : 'mic'} onClick={mic} title="Ask by voice">{hearing ? 'Stop' : ''}</Button>}
          <Button className="!h-11" icon="send" loading={busy} disabled={!!hearing}>Ask</Button>
        </form>
      </Card>
    </>
  );
}
