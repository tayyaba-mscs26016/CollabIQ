import { useEffect, useRef, useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, CardHeader, Empty, Pill, Skeleton, fmtDay, fmtTime } from '../components/ui.jsx';
import { useApp } from '../context/AppContext.jsx';
import { api, fetchBlob, fileToBase64 } from '../services/api.js';
import { MAX_SECONDS, fmtSecs, startRecording } from '../lib/recorder.js';
import { canListen, listen } from '../lib/speech.js';

const LABELS = { progress: ['Progress', 'good'], task: ['Task', 'info'], technical: ['Technical', 'info'], coordination: ['Planning', 'info'], question: ['Question', 'medium'], social: ['Social', 'var(--s-na)'] };

function Suggestion({ m, project, onDone }) {
  const { toast } = useApp();
  const s = m.suggestion;
  const [edit, setEdit] = useState({ title: s.title, assignee_id: s.assignee_id, due_date: s.due_date || '' });
  const [busy, setBusy] = useState(null);
  const act = async (action) => {
    setBusy(action);
    try {
      const body = action === 'accept' ? { action, title: edit.title, assignee_id: edit.assignee_id ? +edit.assignee_id : null, due_date: edit.due_date || null } : { action };
      await api.post(`/api/projects/${project.id}/messages/${m.id}/suggestion`, body);
      toast(action === 'accept' ? 'Task added to the board' : 'Suggestion dismissed', action === 'accept' ? 'success' : 'info');
      onDone();
    } catch (e) { toast(e.message, 'error'); } finally { setBusy(null); }
  };
  if (m.suggestion_status === 'accepted') return <div className="mt-1.5 text-[11px] flex items-center gap-1" style={{ color: 'var(--s-live)' }}><Icon name="check" size={12} />Added to task board</div>;
  if (m.suggestion_status !== 'pending') return null;
  return (
    <div className="mt-2 rounded-xl border p-3 text-xs w-full max-w-[560px]" style={{ borderColor: 'color-mix(in srgb, var(--c-violet) 40%, transparent)', background: 'color-mix(in srgb, var(--c-violet) 7%, transparent)' }}>
      <div className="flex items-center gap-1.5 font-semibold mb-2" style={{ color: 'var(--c-violet)' }}><Icon name="sparkles" size={13} />AI noticed a task · {Math.round(s.confidence * 100)}% sure</div>
      <div className="grid sm:grid-cols-[1fr_150px_140px] gap-2">
        <input className="input !h-8 !text-xs" value={edit.title} onChange={(e) => setEdit({ ...edit, title: e.target.value })} aria-label="Task title" />
        <select className="select !h-8 !text-xs" value={edit.assignee_id || ''} onChange={(e) => setEdit({ ...edit, assignee_id: e.target.value })} aria-label="Assignee">
          <option value="">Unassigned</option>
          {project.members.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}
        </select>
        <input type="date" className="input !h-8 !text-xs" value={edit.due_date} onChange={(e) => setEdit({ ...edit, due_date: e.target.value })} aria-label="Due date" />
      </div>
      <div className="flex items-center gap-2 mt-2">
        <span className="text-faint flex-1">{s.why}</span>
        <Button size="sm" variant="ghost" loading={busy === 'dismiss'} onClick={() => act('dismiss')}>Dismiss</Button>
        <Button size="sm" icon="plus" loading={busy === 'accept'} onClick={() => act('accept')}>Add task</Button>
      </div>
    </div>
  );
}

function VoicePlayer({ project, m }) {
  const [url, setUrl] = useState(null);
  const [playing, setPlaying] = useState(false);
  const [busy, setBusy] = useState(false);
  const audio = useRef(null);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  const toggle = async () => {
    if (playing) { audio.current?.pause(); return; }
    let u = url;
    if (!u) {
      setBusy(true);
      try { u = URL.createObjectURL(await fetchBlob(`/api/projects/${project.id}/messages/${m.id}/audio`)); setUrl(u); } catch { setBusy(false); return; }
      setBusy(false);
    }
    if (!audio.current) {
      audio.current = new Audio(u);
      audio.current.onplay = () => setPlaying(true);
      audio.current.onpause = () => setPlaying(false);
      audio.current.onended = () => setPlaying(false);
    }
    audio.current.play();
  };
  return (
    <button type="button" onClick={toggle} className="flex items-center gap-2 mb-1.5 text-xs font-semibold opacity-95" aria-label={playing ? 'Pause voice note' : 'Play voice note'}>
      <span className="w-7 h-7 rounded-full grid place-items-center" style={{ background: 'color-mix(in srgb, currentColor 18%, transparent)' }}>
        {busy ? <span className="w-3.5 h-3.5 rounded-full border-2 border-current border-t-transparent animate-spin" /> : <Icon name={playing ? 'pause' : 'play'} size={13} />}
      </span>
      <span className="flex items-end gap-[2px] h-4" aria-hidden>{[5, 9, 13, 8, 15, 10, 6, 12, 7, 11, 5, 9].map((h, i) => <span key={i} className={`w-[3px] rounded-full ${playing ? 'animate-pulse' : ''}`} style={{ height: h, background: 'currentColor', opacity: 0.7 }} />)}</span>
      <span className="tnum">{fmtSecs(m.duration_s || 0)}</span>
    </button>
  );
}

function Recorder({ project, onSent, onClose }) {
  const { toast, lang } = useApp();
  const [secs, setSecs] = useState(0);
  const [lvl, setLvl] = useState(0);
  const [live, setLive] = useState('');
  const [phase, setPhase] = useState('starting'); // starting | rec | sending
  const recRef = useRef(null);
  const sttRef = useRef(null);
  const textRef = useRef('');

  useEffect(() => {
    let iv;
    let alive = true;
    (async () => {
      try {
        const r = await startRecording();
        if (!alive) { r.cancel(); return; }
        recRef.current = r;
        if (canListen) {
          try { sttRef.current = listen({ lang, onText: (f, i) => { textRef.current = f; setLive(`${f} ${i}`.trim()); }, onError: () => {} }); } catch { /* live text is optional */ }
        }
        setPhase('rec');
        iv = setInterval(() => { setSecs(r.elapsed()); setLvl(r.level()); if (r.elapsed() >= MAX_SECONDS) document.getElementById('tv-voice-send')?.click(); }, 120);
      } catch (e) { toast(e.message, 'error'); onClose(); }
    })();
    return () => { alive = false; clearInterval(iv); };
  }, []); // eslint-disable-line

  const cancel = () => { recRef.current?.cancel(); sttRef.current?.stop(); onClose(); };
  const send = async () => {
    if (!recRef.current || phase !== 'rec') return;
    setPhase('sending');
    try {
      const [clip, stt] = await Promise.all([recRef.current.stop(), sttRef.current ? sttRef.current.stop() : Promise.resolve(null)]);
      if (clip.duration_s < 0.8) { toast('Too short - hold on and speak for a moment', 'info'); onClose(); return; }
      const m = await api.post(`/api/projects/${project.id}/messages/voice`, {
        audio_b64: await fileToBase64(clip.wav), mime: 'audio/wav', duration_s: Math.min(clip.duration_s, 180),
        browser_text: (stt?.text || textRef.current || '').slice(0, 4000), language: lang,
      });
      onSent(m);
    } catch (e) { toast(e.message, 'error'); onClose(); }
  };
  return (
    <div className="p-3 border-t border-c flex items-center gap-3" role="status">
      <button type="button" className="icon-btn" onClick={cancel} aria-label="Cancel recording" disabled={phase === 'sending'}><Icon name="trash" size={16} /></button>
      <span className="w-2.5 h-2.5 rounded-full animate-pulse shrink-0" style={{ background: 'var(--danger)' }} />
      <span className="tnum text-sm font-semibold w-11 shrink-0">{fmtSecs(secs)}</span>
      <span className="flex items-center gap-[3px] h-6 shrink-0" aria-hidden>{Array.from({ length: 14 }, (_, i) => <span key={i} className="w-[3px] rounded-full" style={{ height: 4 + Math.round(lvl * 20 * (0.5 + ((i * 7) % 5) / 8)), background: 'var(--c-cyan)' }} />)}</span>
      <span className="flex-1 min-w-0 text-sm text-muted truncate">{phase === 'sending' ? 'AI is writing down your voice note…' : live || (phase === 'starting' ? 'Starting the mic…' : 'Listening… speak in English or Urdu')}</span>
      <Button id="tv-voice-send" type="button" className="!h-11" icon="send" loading={phase === 'sending'} onClick={send}>Send</Button>
    </div>
  );
}

export default function Chat({ project }) {
  const { user, t, toast } = useApp();
  const [msgs, setMsgs] = useState(null);
  const [text, setText] = useState('');
  const [sending, setSending] = useState(false);
  const [err, setErr] = useState(null);
  const [recording, setRecording] = useState(false);
  const bottom = useRef(null);
  const last = useRef(0);
  const me = project.my_member_id;

  const load = async (full) => {
    try {
      const list = await api.get(`/api/projects/${project.id}/messages${full ? '' : `?after_id=${last.current}`}`);
      if (full) { setMsgs(list); } else if (list.length) { setMsgs((m) => [...(m || []), ...list.filter((x) => !(m || []).some((y) => y.id === x.id))]); }
      if (list.length) last.current = list[list.length - 1].id;
      setErr(null);
    } catch (e) { setErr(e.message); }
  };
  useEffect(() => { load(true); const iv = setInterval(() => load(false), 3000); return () => clearInterval(iv); }, [project.id]); // eslint-disable-line
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: 'smooth' }); }, [msgs?.length]);

  const send = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    setSending(true);
    try {
      const m = await api.post(`/api/projects/${project.id}/messages`, { text });
      setMsgs((x) => [...(x || []), m]); last.current = Math.max(last.current, m.id); setText('');
      if (m.suggestion_status === 'pending') toast('AI found a task in your message - check it below', 'info');
    } catch (x) { toast(x.message, 'error'); } finally { setSending(false); }
  };

  const work = (msgs || []).filter((m) => m.is_work).length;
  let lastDay = null;
  return (
    <div className="grid xl:grid-cols-[1fr_320px] gap-4" style={{ height: 'calc(100vh - 140px)', minHeight: 520 }}>
      <Card className="flex flex-col min-h-0">
        <div className="px-5 py-4 border-b border-c flex items-center gap-3">
          <div className="flex -space-x-2">{project.members.slice(0, 5).map((m) => <span key={m.id} className="ring-2 ring-[var(--surface-solid)] rounded-full"><Avatar name={m.name} size={28} /></span>)}</div>
          <div className="min-w-0"><div className="font-semibold text-sm">Team chat</div><div className="text-xs text-faint">Private to your team{project.teachers.length ? ' and supervisor' : ''} · no WhatsApp needed</div></div>
        </div>
        <div className="flex-1 overflow-y-auto scroll-thin px-5 py-4 space-y-3">
          {!msgs && !err && <><Skeleton className="h-12 w-2/3" /><Skeleton className="h-12 w-1/2 ml-auto" /><Skeleton className="h-12 w-3/5" /></>}
          {err && !msgs && <p className="text-sm" style={{ color: 'var(--danger)' }}>{err}</p>}
          {msgs?.length === 0 && <Empty icon="chat" title="Start the discussion" text="Decide who does what. Try: “Ali tum data cleaning kal tak kar do” - the AI turns it into a task." />}
          {msgs?.map((m) => {
            const mine = me ? m.member_id === me : m.author_name?.startsWith(user.full_name);
            const day = m.created_at.slice(0, 10);
            const sep = day !== lastDay; lastDay = day;
            const [lab, tone] = LABELS[m.label] || [];
            return (
              <div key={m.id}>
                {sep && <div className="flex items-center gap-3 my-3 text-[11px] text-faint"><span className="flex-1 h-px" style={{ background: 'var(--border)' }} />{fmtDay(day)}<span className="flex-1 h-px" style={{ background: 'var(--border)' }} /></div>}
                <div className={`flex gap-2.5 ${mine ? 'flex-row-reverse' : ''}`}>
                  {!mine && <Avatar name={m.author_name || '?'} size={30} />}
                  <div className={`flex flex-col ${mine ? 'items-end' : 'items-start'} min-w-0 flex-1`}>
                    <div className="text-[11px] text-faint mb-1 flex items-center gap-2">{!mine && <span className="font-semibold text-muted">{m.author_name}</span>}{fmtTime(m.created_at)}{lab && <Pill level={tone} title={m.cues?.length ? `Cues: ${m.cues.join(', ')}` : undefined}>{lab}</Pill>}</div>
                    <div className={`bubble ${mine ? 'bubble-me' : 'bubble-them'}`}>
                      {m.voice && <VoicePlayer project={project} m={m} />}
                      {m.voice ? <span className="block text-[13px] opacity-90" title={m.transcript_by === 'gemini' ? 'Written down by Gemini' : 'Written down by the browser'}>“{m.text}”</span> : m.text}
                    </div>
                    {m.suggestion && <Suggestion m={m} project={project} onDone={() => load(true)} />}
                  </div>
                </div>
              </div>
            );
          })}
          <div ref={bottom} />
        </div>
        {recording ? (
          <Recorder project={project} onClose={() => setRecording(false)} onSent={(m) => {
            setRecording(false); setMsgs((x) => [...(x || []), m]); last.current = Math.max(last.current, m.id);
            if (m.note) toast(m.note, 'info');
            else if (m.suggestion_status === 'pending') toast('AI found a task in your voice note - check it below', 'info');
          }} />
        ) : (
          <form onSubmit={send} className="p-3 border-t border-c flex gap-2">
            <input className="input !h-11" value={text} onChange={(e) => setText(e.target.value)} placeholder={t('Type a message…')} maxLength={2000} aria-label="Message" />
            {text.trim()
              ? <Button className="!h-11" icon="send" loading={sending}>{t('Send')}</Button>
              : <Button type="button" className="!h-11" icon="mic" onClick={() => setRecording(true)} title="Record a voice note">{t('Voice')}</Button>}
          </form>
        )}
      </Card>

      <div className="space-y-4 hidden xl:block overflow-y-auto scroll-thin">
        <Card>
          <CardHeader title="How the AI reads chat" icon="sparkles" />
          <div className="p-5 pt-3 text-sm space-y-3">
            <div>
              <div className="flex justify-between text-xs mb-1.5"><span className="text-muted">Work-related messages</span><span className="tnum font-semibold">{msgs?.length ? Math.round((work / msgs.length) * 100) : 0}%</span></div>
              <div className="h-1.5 rounded-full surface-2 overflow-hidden"><div className="h-full rounded-full" style={{ width: `${msgs?.length ? (work / msgs.length) * 100 : 0}%`, background: 'var(--series-1)' }} /></div>
            </div>
            <p className="text-muted text-xs leading-relaxed">Each message is classified (progress, task, technical, planning, question or social) using English + Roman Urdu cue words. Only work messages count towards contribution - chatting about cricket does not hurt anyone, it just isn’t counted.</p>
          </div>
        </Card>
        <Card>
          <CardHeader title="Turn talk into tasks" icon="kanban" />
          <div className="p-5 pt-3 space-y-2 text-xs">
            {['Ali tum login page friday tak bana do', 'main report ka intro likh lungi', 'Sara please test the API by 20-12'].map((ex) => (
              <button key={ex} onClick={() => setText(ex)} className="w-full text-left p-2.5 rounded-xl surface-2 border border-c hover:border-[var(--border-strong)]">“{ex}”</button>
            ))}
            <p className="text-faint leading-relaxed pt-1"><b className="text-muted">Voice notes work too:</b> press Voice, speak, press Send. The AI writes it down and finds tasks in it. Mention a teammate (or say “main … kar lunga/lungi”) plus a day like kal, parson, friday or a date - the AI suggests a task with the right person and deadline.</p>
          </div>
        </Card>
      </div>
    </div>
  );
}
