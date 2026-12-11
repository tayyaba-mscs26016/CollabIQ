import { useEffect, useRef, useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, CardHeader, Confirm, Empty, ErrorState, Field, Modal, PageHeader, Pill, ScoreBar, Skeleton, fmtDay } from '../components/ui.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';
import { canListen, listen } from '../lib/speech.js';
import { MAX_SECONDS, fmtSecs, startRecording } from '../lib/recorder.js';
import { api, fileToBase64 } from '../services/api.js';

const when = (s) => new Date(s).toLocaleString([], { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
const pad = (n) => String(n).padStart(2, '0');
const localNow = (addH = 24) => { const d = new Date(Date.now() + addH * 36e5); d.setMinutes(0); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`; };

function MeetingForm({ project, open, onClose, onSaved }) {
  const { toast } = useApp();
  const [f, setF] = useState({ title: '', held_at: localNow(), duration_min: 30, agenda: '', attendees: project.members.map((m) => m.id) });
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try { const m = await api.post(`/api/projects/${project.id}/meetings`, f); toast('Meeting added'); onSaved(m); }
    catch (e) { toast(e.message, 'error'); } finally { setBusy(false); }
  };
  return (
    <Modal open={open} onClose={onClose} title="New meeting" subtitle="Schedule one, or log a meeting that already happened."
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button icon="check" loading={busy} disabled={f.title.trim().length < 2} onClick={save}>Save meeting</Button></>}>
      <div className="space-y-4">
        <Field label="Title"><input className="input" value={f.title} placeholder="e.g. Weekly sync" onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
        <div className="grid grid-cols-[1fr_120px] gap-3">
          <Field label="Date & time"><input type="datetime-local" className="input" value={f.held_at} onChange={(e) => setF({ ...f, held_at: e.target.value })} /></Field>
          <Field label="Minutes"><input type="number" min={5} max={480} className="input" value={f.duration_min} onChange={(e) => setF({ ...f, duration_min: +e.target.value || 30 })} /></Field>
        </div>
        <Field label="Agenda (optional)"><textarea className="input" rows={2} value={f.agenda} onChange={(e) => setF({ ...f, agenda: e.target.value })} /></Field>
        <Field label="Who is invited / attended">
          <div className="flex flex-wrap gap-2">{project.members.map((m) => {
            const on = f.attendees.includes(m.id);
            return <button type="button" key={m.id} className={`chip chip-btn ${on ? 'chip-on' : ''}`} onClick={() => setF({ ...f, attendees: on ? f.attendees.filter((x) => x !== m.id) : [...f.attendees, m.id] })}>{on && <Icon name="check" size={12} />}{m.name}</button>;
          })}</div>
        </Field>
      </div>
    </Modal>
  );
}

function NotesEditor({ project, meeting, onSaved }) {
  const { toast, lang, ai } = useApp();
  const [notes, setNotes] = useState(meeting.notes);
  const [att, setAtt] = useState(meeting.attendees);
  const [dict, setDict] = useState(null);
  const [rec, setRec] = useState(null);
  const [secs, setSecs] = useState(0);
  const [busy, setBusy] = useState(null);
  const base = useRef('');
  useEffect(() => { setNotes(meeting.notes); setAtt(meeting.attendees); }, [meeting.id, meeting.notes, meeting.attendees]);
  const live = useRef({});
  live.current = { dict, rec };
  useEffect(() => () => { live.current.dict?.stop(); live.current.rec?.cancel?.(); }, []);   // stop the mic when leaving the page
  useEffect(() => { if (!rec) return undefined; const t = setInterval(() => setSecs(rec.elapsed()), 300); return () => clearInterval(t); }, [rec]);
  const dirty = notes !== meeting.notes || JSON.stringify(att) !== JSON.stringify(meeting.attendees);

  const save = async (andMinutes) => {
    setBusy(andMinutes ? 'minutes' : 'save');
    try {
      let m = meeting;
      if (dirty) m = await api.patch(`/api/projects/${project.id}/meetings/${meeting.id}`, { notes, attendees: att });
      if (andMinutes) { m = await api.post(`/api/projects/${project.id}/meetings/${meeting.id}/minutes`); toast('AI minutes ready'); } else toast('Notes saved');
      onSaved(m);
    } catch (e) { toast(e.message, 'error'); } finally { setBusy(null); }
  };
  const toggleDictate = async () => {
    if (dict) { await dict.stop(); setDict(null); return; }
    base.current = notes ? `${notes.trimEnd()}\n` : '';
    setDict(listen({ lang, onText: (full, interim) => setNotes(base.current + [full, interim].filter(Boolean).join(' ')), onError: (m) => { toast(m, 'error'); setDict(null); } }));
  };
  const toggleRecord = async () => {
    if (rec) {
      setBusy('rec');
      try {
        const clip = await rec.stop(); setRec(null);
        const r = await api.post(`/api/projects/${project.id}/meetings/transcribe`, { audio_b64: await fileToBase64(clip.wav), mime: 'audio/wav' });
        setNotes((n) => `${n ? `${n.trimEnd()}\n` : ''}${r.text}`); toast('Recording written into the notes');
      } catch (e) { toast(e.message, 'error'); } finally { setBusy(null); }
      return;
    }
    try { setSecs(0); setRec(await startRecording()); } catch (e) { toast(e.message, 'error'); }
  };
  useEffect(() => { if (rec && secs >= MAX_SECONDS) toggleRecord(); }, [secs]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="space-y-4">
      <div>
        <div className="label">Attendance</div>
        <div className="flex flex-wrap gap-2">{project.members.map((m) => {
          const on = att.includes(m.id);
          return <button key={m.id} className={`chip chip-btn ${on ? 'chip-on' : ''}`} onClick={() => setAtt(on ? att.filter((x) => x !== m.id) : [...att, m.id].sort((a, b) => a - b))}>{on ? <Icon name="check" size={12} /> : <Icon name="x" size={12} />}{m.name}</button>;
        })}</div>
      </div>
      <div>
        <div className="flex items-center gap-2 mb-1.5">
          <span className="label !mb-0">Notes</span>
          <span className="text-[11px] text-faint">English or Roman Urdu · e.g. “Bilal tum API friday tak bana do”</span>
          <div className="ml-auto flex gap-2">
            {canListen && <Button size="sm" variant={dict ? 'danger' : 'ghost'} icon={dict ? 'stop' : 'mic'} onClick={toggleDictate}>{dict ? 'Stop dictation' : 'Dictate'}</Button>}
            {ai?.gemini && <Button size="sm" variant={rec ? 'danger' : 'ghost'} icon={rec ? 'stop' : 'volume'} loading={busy === 'rec'} onClick={toggleRecord}>{rec ? `Stop ${fmtSecs(secs)}` : 'Record'}</Button>}
          </div>
        </div>
        <textarea className="input font-[450] leading-relaxed" rows={9} value={notes} onChange={(e) => setNotes(e.target.value)}
          placeholder={'Write what was discussed, one point per line.\nDecisions: “We decided to…”, “… tay hua”\nTasks: “Hira tum report ka intro kal tak likh do”\nProblems: “Masla: …”'} />
        {dict && <div className="text-xs mt-1.5 flex items-center gap-2" style={{ color: 'var(--danger)' }}><span className="w-2 h-2 rounded-full pulse-soft" style={{ background: 'currentColor' }} />Listening… speak and the notes fill in</div>}
      </div>
      <div className="flex flex-wrap gap-2 justify-end">
        <Button variant="ghost" icon="check" disabled={!dirty} loading={busy === 'save'} onClick={() => save(false)}>Save notes</Button>
        <Button icon="sparkles" loading={busy === 'minutes'} disabled={notes.trim().split(/\s+/).length < 5} onClick={() => save(true)}>{meeting.minutes ? 'Regenerate AI minutes' : 'Generate AI minutes'}</Button>
      </div>
    </div>
  );
}

function Minutes({ project, meeting, onSaved }) {
  const { toast } = useApp();
  const [busy, setBusy] = useState(null);
  const m = meeting.minutes;
  if (!m) return null;
  const add = async (i) => {
    setBusy(i);
    try { onSaved(await api.post(`/api/projects/${project.id}/meetings/${meeting.id}/actions/${i}`, {})); toast('Added to the task board'); }
    catch (e) { toast(e.message, 'error'); } finally { setBusy(null); }
  };
  const List = ({ title, icon, color, items }) => items?.length ? (
    <div>
      <div className="text-xs font-bold uppercase tracking-wider mb-2 flex items-center gap-1.5" style={{ color }}><Icon name={icon} size={13} />{title}</div>
      <ul className="space-y-1.5">{items.map((x, i) => <li key={i} className="text-sm flex gap-2"><span className="mt-2 w-1.5 h-1.5 rounded-full shrink-0" style={{ background: color }} />{x}</li>)}</ul>
    </div>
  ) : null;
  return (
    <div className="rounded-2xl p-5 bg-grad-soft border" style={{ borderColor: 'color-mix(in srgb, var(--accent) 16%, transparent)' }}>
      <div className="flex items-center gap-2 mb-3">
        <span className="icon-tile w-8 h-8 text-white" style={{ background: 'var(--grad)' }}><Icon name="sparkles" size={15} /></span>
        <div className="font-display font-bold">AI minutes</div>
        <span className="chip !h-6 ml-auto">{m.method === 'gemini' ? 'Written by Gemini' : 'Built-in AI'}</span>
      </div>
      <p className="text-sm leading-relaxed">{m.summary}</p>
      {m.note && <p className="text-[11px] text-faint mt-1">{m.note}</p>}
      <div className="grid md:grid-cols-2 gap-5 mt-5">
        <List title="Decisions" icon="check" color="var(--s-live)" items={m.decisions} />
        <List title="Risks & problems" icon="alert" color="var(--danger)" items={m.risks} />
      </div>
      {m.action_items?.length > 0 && (
        <div className="mt-5">
          <div className="text-xs font-bold uppercase tracking-wider mb-2 flex items-center gap-1.5" style={{ color: 'var(--accent)' }}><Icon name="kanban" size={13} />Action items</div>
          <div className="space-y-2">
            {m.action_items.map((a, i) => (
              <div key={i} className="flex items-center gap-3 rounded-xl px-3 py-2.5 border border-c" style={{ background: 'var(--surface-solid)' }}>
                {a.owner ? <Avatar name={a.owner} size={28} /> : <span className="icon-tile w-7 h-7 surface-2"><Icon name="users" size={13} /></span>}
                <div className="min-w-0 flex-1"><div className="text-sm font-medium truncate">{a.task}</div><div className="text-[11px] text-faint">{a.owner || 'No owner'}{a.due_date ? ` · due ${fmtDay(a.due_date)}` : ''}</div></div>
                {a.status === 'added' ? <Pill level="good" icon="check">On the board</Pill>
                  : <Button size="sm" icon="plus" loading={busy === i} onClick={() => add(i)}>Add task</Button>}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function Meetings({ project }) {
  const { toast } = useApp();
  const list = useFetch(`/api/projects/${project.id}/meetings`);
  const [sel, setSel] = useState(null);
  const [form, setForm] = useState(false);
  const [del, setDel] = useState(null);
  const meetings = list.data?.meetings || [];
  const upcoming = meetings.filter((m) => m.status === 'upcoming').sort((a, b) => a.held_at.localeCompare(b.held_at));
  const past = meetings.filter((m) => m.status === 'done');
  const current = meetings.find((m) => m.id === sel) || past[0] || upcoming[0];
  const replace = (m) => { list.setData((d) => ({ ...d, meetings: d.meetings.some((x) => x.id === m.id) ? d.meetings.map((x) => (x.id === m.id ? m : x)) : [m, ...d.meetings] })); setSel(m.id); };
  const remove = async () => {
    try { await api.del(`/api/projects/${project.id}/meetings/${del.id}`); toast('Meeting deleted'); setDel(null); setSel(null); list.reload(true); }
    catch (e) { toast(e.message, 'error'); }
  };
  const next = upcoming[0];
  const hrs = next ? Math.round((new Date(next.held_at) - Date.now()) / 36e5) : 0;

  return (
    <div className="fade-in">
      <PageHeader eyebrow="Teamwork" title="Meetings" subtitle="Plan meetings, mark attendance, dictate the notes - the AI writes the minutes and turns “who will do what” into tasks."
        actions={<Button icon="plus" onClick={() => setForm(true)}>New meeting</Button>} />
      {list.error && <Card><ErrorState message={list.error} onRetry={list.reload} /></Card>}
      {list.loading && <div className="grid lg:grid-cols-[360px_1fr] gap-5"><Skeleton className="h-96" /><Skeleton className="h-96" /></div>}
      {list.data && !meetings.length && <Card><Empty icon="meeting" title="No meetings yet" text="Add your first team meeting - attendance and AI minutes start here." action={<Button icon="plus" onClick={() => setForm(true)}>New meeting</Button>} /></Card>}
      {list.data && meetings.length > 0 && (
        <div className="grid lg:grid-cols-[360px_1fr] gap-5 items-start">
          <div className="space-y-5">
            {next && (
              <div className="hero p-5 cursor-pointer" onClick={() => setSel(next.id)}>
                <div className="relative z-[1]">
                  <div className="chip !h-6 mb-3"><Icon name="clock" size={11} />{hrs < 24 ? `In ${Math.max(hrs, 0)} hour(s)` : `In ${Math.round(hrs / 24)} day(s)`}</div>
                  <div className="font-display text-xl font-bold">{next.title}</div>
                  <div className="hero-muted text-sm mt-1">{when(next.held_at)} · {next.duration_min} min</div>
                  {next.agenda && <p className="hero-muted text-[13px] mt-3 line-clamp-2">{next.agenda}</p>}
                </div>
              </div>
            )}
            <Card>
              <CardHeader icon="meeting" title="All meetings" subtitle={`${past.length} held · ${upcoming.length} upcoming`} />
              <div className="p-2 mt-2 max-h-[520px] overflow-y-auto scroll-thin">
                {[...upcoming, ...past].map((m) => {
                  const d = new Date(m.held_at), on = current?.id === m.id;
                  return (
                    <button key={m.id} onClick={() => setSel(m.id)} className={`w-full flex items-center gap-3 p-2.5 rounded-xl text-left transition ${on ? '' : 'row-hover'}`}
                      style={on ? { background: 'var(--accent-soft)', boxShadow: 'inset 0 0 0 1px color-mix(in srgb, var(--accent) 30%, transparent)' } : undefined}>
                      <span className="w-12 h-12 rounded-xl grid place-items-center shrink-0 leading-none text-center" style={{ background: m.status === 'upcoming' ? 'var(--grad)' : 'var(--surface-2)', color: m.status === 'upcoming' ? '#fff' : 'var(--text)' }}>
                        <span><span className="block text-[10px] font-bold uppercase opacity-80">{d.toLocaleDateString([], { month: 'short' })}</span><span className="block font-display text-lg font-bold">{d.getDate()}</span></span>
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-sm font-semibold truncate">{m.title}</span>
                        <span className="block text-[11px] text-faint">{m.status === 'upcoming' ? 'Upcoming' : `${m.attendees.length}/${project.members.length} attended`} · {d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                      </span>
                      {m.minutes && <span title="AI minutes" style={{ color: 'var(--accent)' }}><Icon name="sparkles" size={15} /></span>}
                    </button>
                  );
                })}
              </div>
            </Card>
            {list.data.attendance?.length > 0 && (
              <Card className="p-5">
                <div className="font-display font-bold mb-1">Attendance</div>
                <p className="text-xs text-faint mb-4">Share of past meetings each member joined. Also used by the prediction model.</p>
                <div className="space-y-3">{list.data.attendance.map((a) => (
                  <div key={a.member_id}><div className="flex justify-between text-[13px] mb-1"><span>{a.name}</span><span className="font-semibold tnum">{Math.round(a.rate * 100)}%</span></div><ScoreBar value={a.rate} max={1} /></div>
                ))}</div>
              </Card>
            )}
          </div>
          {current && (
            <Card className="p-6">
              <div className="flex flex-wrap items-start gap-3 mb-5">
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 mb-1"><Pill level={current.status === 'upcoming' ? 'info' : 'good'}>{current.status === 'upcoming' ? 'Upcoming' : 'Held'}</Pill><span className="text-xs text-faint">{current.duration_min} min</span></div>
                  <h2 className="font-display text-2xl font-bold">{current.title}</h2>
                  <div className="text-sm text-muted mt-0.5">{when(current.held_at)}</div>
                </div>
                <Button variant="ghost" size="sm" icon="trash" onClick={() => setDel(current)}>Delete</Button>
              </div>
              {current.agenda && <div className="rounded-xl surface-2 border border-c p-3 mb-5 text-sm"><span className="font-semibold">Agenda: </span>{current.agenda}</div>}
              <NotesEditor project={project} meeting={current} onSaved={replace} />
              <div className="mt-6"><Minutes project={project} meeting={current} onSaved={replace} /></div>
            </Card>
          )}
        </div>
      )}
      {form && <MeetingForm project={project} open onClose={() => setForm(false)} onSaved={(m) => { setForm(false); replace(m); list.reload(true); }} />}
      <Confirm open={!!del} title="Delete this meeting?" text={`“${del?.title}” and its minutes will be removed. Tasks already added stay on the board.`} danger confirmLabel="Delete" onConfirm={remove} onClose={() => setDel(null)} />
    </div>
  );
}
