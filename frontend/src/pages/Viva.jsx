import { useEffect, useRef, useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, CardHeader, Empty, ErrorState, Field, PageHeader, Pill, ScoreBar, Segmented, Skeleton, ago, fmtDay } from '../components/ui.jsx';
import { Gauge } from '../charts/charts.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';
import { api } from '../services/api.js';
import { canListen, canSpeak, listen, speak, stopSpeaking } from '../lib/speech.js';

const DIFF = { easy: 'good', medium: 'medium', hard: 'high' };
const tone10 = (s) => (s >= 7.5 ? 'var(--s-live)' : s >= 5 ? 'var(--s-comm)' : 'var(--danger)');

function StartPanel({ project, onStarted }) {
  const { user, lang, toast } = useApp();
  const teacher = project.is_teacher;
  const [f, setF] = useState({ member_id: project.my_member_id || project.members[0]?.id, mode: teacher ? 'official' : 'practice', language: lang, num_questions: 5 });
  const [busy, setBusy] = useState(false);
  const start = async () => {
    setBusy(true);
    try { const s = await api.post(`/api/projects/${project.id}/viva`, { ...f, member_id: +f.member_id }); onStarted(s.id); if (s.ai_note) toast(s.ai_note, 'info'); }
    catch (x) { toast(x.message, 'error'); } finally { setBusy(false); }
  };
  return (
    <Card glow className="p-6">
      <div className="flex items-start gap-4">
        <span className="w-12 h-12 rounded-2xl grid place-items-center text-white shrink-0" style={{ background: 'var(--grad)' }}><Icon name="mic" size={22} /></span>
        <div>
          <h3 className="font-display text-lg font-semibold">{teacher ? 'Take a viva' : 'Practise your viva'}</h3>
          <p className="text-sm text-muted mt-1 max-w-xl">Questions are written from {teacher ? 'the student’s' : 'YOUR'} part of the project - the files they uploaded, the code they committed and the tasks they finished. Answer by speaking (Chrome/Edge) or typing. Weak answers get a follow-up question, like a real examiner.</p>
        </div>
      </div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3 mt-5">
        {teacher && (
          <Field label="Student"><select className="select" value={f.member_id} onChange={(e) => setF({ ...f, member_id: e.target.value })}>{project.members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select></Field>
        )}
        {teacher && <Field label="Type"><Segmented value={f.mode} onChange={(v) => setF({ ...f, mode: v })} options={[['official', 'Official'], ['practice', 'Practice']]} /></Field>}
        <Field label="Language"><Segmented value={f.language} onChange={(v) => setF({ ...f, language: v })} options={[['en', 'English'], ['ur', 'Roman Urdu']]} /></Field>
        <Field label="Questions"><select className="select" value={f.num_questions} onChange={(e) => setF({ ...f, num_questions: +e.target.value })}>{[3, 4, 5, 6, 8, 10].map((n) => <option key={n}>{n}</option>)}</select></Field>
      </div>
      <div className="flex items-center gap-3 mt-5 flex-wrap">
        <Button icon="play" loading={busy} onClick={start} disabled={!f.member_id || (!teacher && !project.my_member_id)}>{f.mode === 'official' ? 'Start official viva' : 'Start practice viva'}</Button>
        {!canListen && <span className="text-xs text-faint flex items-center gap-1.5"><Icon name="alert" size={13} />This browser has no speech recognition - you can type answers (use Chrome or Edge for voice).</span>}
        {!teacher && <span className="text-xs text-faint">Practice results are private to you{project.teachers.length ? ' and your supervisor' : ''}.</span>}
        {teacher && user && <span className="text-xs text-faint">Official viva marks feed straight into the grade sheet.</span>}
      </div>
    </Card>
  );
}

function Evaluation({ t }) {
  const ev = t.evaluation; const mt = t.metrics || {};
  if (!ev) return null;
  const score = t.teacher_score ?? ev.score;
  return (
    <div className="mt-3 rounded-xl border border-c p-4 surface-2 fade-in">
      <div className="flex items-center gap-4 flex-wrap">
        <div className="font-display text-3xl font-semibold tnum" style={{ color: tone10(score) }}>{Number(score).toFixed(1)}<span className="text-base text-faint">/10</span></div>
        <div className="grid grid-cols-3 gap-3 flex-1 min-w-[220px]">
          {[['Correct', ev.correctness], ['Depth', ev.depth], ['Clarity', ev.clarity]].map(([l, v]) => (
            <div key={l}><div className="flex justify-between text-[11px] mb-1"><span className="text-muted">{l}</span><span className="tnum">{v ?? '—'}</span></div><ScoreBar value={v} max={10} /></div>
          ))}
        </div>
        {t.teacher_score != null && <Pill level="info" icon="cap">Teacher mark</Pill>}
        <Pill level="info">{ev.method === 'gemini' ? 'Marked by Gemini' : ev.method === 'skipped' ? 'Skipped' : 'Built-in examiner'}</Pill>
      </div>
      <p className="text-sm mt-3">{ev.feedback}</p>
      {ev.missing_points?.length > 0 && <div className="text-xs text-muted mt-2">Missing: {ev.missing_points.map((p) => <span key={p} className="chip !h-5 mr-1">{p}</span>)}</div>}
      {mt.words != null && (
        <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-faint mt-3">
          <span>{mt.input === 'voice' ? '🎙 spoken' : '⌨ typed'}</span><span>{mt.words} words</span>
          {mt.wpm != null && <span>{Math.round(mt.wpm)} words/min</span>}
          <span>{mt.fillers} filler word{mt.fillers === 1 ? '' : 's'}{mt.fillers ? ` (${Object.keys(mt.filler_words || {}).join(', ')})` : ''}</span>
          {mt.pauses != null && <span>{mt.pauses} long pause{mt.pauses === 1 ? '' : 's'}</span>}
          {mt.latency_s != null && <span>started after {Math.round(mt.latency_s)}s</span>}
          <span>fluency {Math.round(mt.fluency)}/100</span>
        </div>
      )}
    </div>
  );
}

function Session({ project, sid, onBack }) {
  const { toast } = useApp();
  const s = useFetch(`/api/projects/${project.id}/viva/${sid}`, [sid]);
  const [answer, setAnswer] = useState('');
  const [interim, setInterim] = useState('');
  const [rec, setRec] = useState(null);
  const [voiceUsed, setVoiceUsed] = useState(false);
  const [busy, setBusy] = useState(null);
  const [last, setLast] = useState(null);
  const [tq, setTq] = useState('');
  const [fin, setFin] = useState({ teacher_marks: '', teacher_comment: '' });
  const askedAt = useRef(Date.now());
  const d = s.data;
  const cur = d?.turns.find((t) => t.id === d.current_turn_id);

  useEffect(() => { askedAt.current = Date.now(); setAnswer(''); setInterim(''); setVoiceUsed(false); }, [cur?.id]);
  useEffect(() => () => stopSpeaking(), []);

  const mic = async () => {
    if (rec) {
      const r = await rec.stop(); setRec(null); setInterim('');
      setVoiceUsed(r); return;
    }
    stopSpeaking();
    const base = answer.trim();
    setRec(listen({ lang: d.language, askedAt: askedAt.current, onText: (full, part) => { setAnswer(`${base} ${full}`.trim()); setInterim(part); }, onError: (m) => { toast(m, 'error'); setRec(null); } }));
  };
  const submit = async (skip) => {
    let voice = voiceUsed;
    if (rec) { voice = await rec.stop(); setRec(null); }
    setBusy(skip ? 'skip' : 'send');
    const metrics = voice ? { input: 'voice', duration_s: voice.duration_s, pauses: voice.pauses, latency_s: voice.latency_s } : { input: 'typed' };
    try {
      const r = await api.post(`/api/projects/${project.id}/viva/${sid}/answer`, { turn_id: cur.id, answer: skip ? '' : answer, metrics });
      setLast(r.turns.find((t) => t.id === cur.id));
      s.setData(r);
      if (r.turns.length > d.turns.length) toast('The examiner wants to go deeper - follow-up question added', 'info');
    } catch (x) { toast(x.message, 'error'); } finally { setBusy(null); }
  };
  const addQ = async () => { try { s.setData(await api.post(`/api/projects/${project.id}/viva/${sid}/question`, { question: tq })); setTq(''); toast('Question added'); } catch (x) { toast(x.message, 'error'); } };
  const mark = async (turn, score) => { try { s.setData(await api.put(`/api/projects/${project.id}/viva/${sid}/score`, { turn_id: turn.id, score: +score })); } catch (x) { toast(x.message, 'error'); } };
  const finish = async () => {
    setBusy('finish');
    try {
      const body = d.can_mark ? { teacher_marks: fin.teacher_marks === '' ? null : +fin.teacher_marks, teacher_comment: fin.teacher_comment || null } : {};
      s.setData(await api.post(`/api/projects/${project.id}/viva/${sid}/finish`, body)); setLast(null); toast('Viva finished');
    } catch (x) { toast(x.message, 'error'); } finally { setBusy(null); }
  };

  if (s.error) return <Card><ErrorState message={s.error} onRetry={s.reload} /></Card>;
  if (!d) return <Skeleton className="h-96" />;
  const done = d.status === 'finished';
  const sm = d.summary || {};
  return (
    <>
      <PageHeader eyebrow={`${d.mode === 'official' ? 'Official' : 'Practice'} viva · ${d.language === 'ur' ? 'Roman Urdu' : 'English'}`} title={`${d.member_name}’s viva`}
        subtitle={d.ai_note || `Started ${ago(d.created_at)} · ${d.progress.answered} of ${d.progress.total} questions answered`}
        actions={<Button variant="ghost" icon="left" onClick={onBack}>All vivas</Button>} />
      {!done && (
        <div className="h-1.5 rounded-full surface-2 overflow-hidden mb-4"><div className="h-full rounded-full transition-all duration-500" style={{ width: `${(d.progress.answered / d.progress.total) * 100}%`, background: 'var(--grad)' }} /></div>
      )}
      <div className="grid xl:grid-cols-[1fr_340px] gap-4">
        <div className="space-y-4">
          {done && (
            <Card glow className="p-6">
              <div className="flex flex-wrap items-center gap-8">
                <Gauge value={(sm.understanding ?? 0) / 100} label="Understanding" />
                <Gauge value={(sm.fluency ?? 0) / 100} label="Speaking fluency" />
                <div className="flex-1 min-w-[220px] space-y-2 text-sm">
                  <div className="flex items-center gap-2"><span className="text-muted">Grade band</span><span className="font-display text-2xl font-semibold">{sm.grade_band || '—'}</span>{d.teacher_marks != null && <Pill level="info" icon="cap">Teacher: {d.teacher_marks}/100</Pill>}</div>
                  {sm.strong_topics?.length > 0 && <div><span className="text-muted">Strong: </span>{sm.strong_topics.join(', ')}</div>}
                  {sm.weak_topics?.length > 0 && <div><span className="text-muted">Revise: </span>{sm.weak_topics.join(', ')}</div>}
                  {d.teacher_comment && <div className="italic text-muted">“{d.teacher_comment}”</div>}
                </div>
              </div>
              {sm.tips?.length > 0 && <div className="mt-5 space-y-1.5">{sm.tips.map((t) => <div key={t} className="text-sm flex gap-2"><Icon name="sparkles" size={15} style={{ color: 'var(--c-violet)', marginTop: 2 }} />{t}</div>)}</div>}
            </Card>
          )}
          {!done && cur && (
            <Card className="p-6">
              <div className="flex items-center gap-2 flex-wrap text-xs">
                <span className="chip">Question {d.turns.findIndex((t) => t.id === cur.id) + 1} of {d.turns.length}</span>
                <Pill level={DIFF[cur.difficulty] || 'info'}>{cur.difficulty}</Pill>
                {cur.is_followup ? <Pill level="info" icon="refresh">Follow-up</Pill> : null}
                {cur.origin === 'teacher' && <Pill level="info" icon="cap">Teacher’s question</Pill>}
                <span className="text-faint truncate">{cur.topic} · {cur.source}</span>
              </div>
              <h2 className="font-display text-xl md:text-2xl font-semibold mt-4 leading-snug">{cur.question}</h2>
              {canSpeak && <button className="text-xs font-semibold mt-2 flex items-center gap-1.5" style={{ color: 'var(--c-cyan)' }} onClick={() => speak(cur.question, d.language)}><Icon name="play" size={12} />Read the question aloud</button>}
              {d.can_answer ? (
                <>
                  <div className="flex items-center gap-4 mt-6">
                    <button onClick={mic} disabled={!canListen} aria-label={rec ? 'Stop recording' : 'Start recording'}
                      className={`w-16 h-16 rounded-full grid place-items-center text-white shrink-0 transition-all disabled:opacity-40 ${rec ? 'mic-ring' : ''}`}
                      style={{ background: rec ? '#ef4444' : 'var(--grad)' }}>
                      <Icon name={rec ? 'stop' : 'mic'} size={26} />
                    </button>
                    <div className="text-sm text-muted">{rec ? <span style={{ color: '#ef4444' }} className="font-semibold">Listening… speak your answer, then press stop.</span> : canListen ? 'Press the mic and answer out loud - or type below.' : 'Type your answer below.'}{d.language === 'ur' && canListen && <div className="text-xs text-faint mt-0.5">Roman Urdu mode: speak Urdu/English mix - it is written in English letters.</div>}</div>
                  </div>
                  <textarea className="input mt-4" rows={5} value={answer + (interim ? ` ${interim}` : '')} onChange={(e) => { setAnswer(e.target.value); setInterim(''); }} placeholder="Your answer appears here while you speak. You can also type or correct it." aria-label="Answer" />
                  <div className="flex justify-between items-center mt-3 gap-2">
                    <span className="text-xs text-faint">{answer.split(/\s+/).filter(Boolean).length} words</span>
                    <div className="flex gap-2">
                      <Button variant="ghost" loading={busy === 'skip'} onClick={() => submit(true)}>Skip</Button>
                      <Button icon="send" loading={busy === 'send'} disabled={!answer.trim() && !rec} onClick={() => submit(false)}>Submit answer</Button>
                    </div>
                  </div>
                </>
              ) : <p className="text-sm text-muted mt-6">Waiting for {d.member_name.split(' ')[0]} to answer…</p>}
            </Card>
          )}
          {!done && !cur && (
            <Card className="p-6 text-center"><Icon name="check" size={28} className="mx-auto" style={{ color: 'var(--s-live)' }} /><h3 className="font-display font-semibold mt-2">All questions answered</h3>
              <p className="text-sm text-muted mt-1">{d.can_mark ? 'Add your own question, adjust marks on the right, then finish the viva.' : d.mode === 'official' ? 'Your teacher will close the viva.' : 'Finish to see your summary and tips.'}</p>
              {d.mode === 'practice' && !d.can_mark && <Button className="mt-4" icon="check" loading={busy === 'finish'} onClick={finish}>Finish & see results</Button>}
            </Card>
          )}
          {last && !done && <Card className="p-5"><div className="text-xs text-faint mb-1">Your last answer</div><div className="text-sm font-medium">{last.question}</div><Evaluation t={last} /></Card>}
          {(done || d.can_mark) && (
            <Card>
              <CardHeader title="Question by question" icon="list" subtitle={done ? 'With the reference the examiner used' : 'Teacher view - live'} />
              <div className="p-5 space-y-5">
                {d.turns.map((t, i) => (
                  <div key={t.id} className="border-b border-c pb-5 last:border-0 last:pb-0">
                    <div className="flex items-start gap-2"><span className="chip !h-5 shrink-0">Q{i + 1}</span><div className="text-sm font-semibold flex-1">{t.question}</div>
                      {d.can_mark && t.answered_at && (
                        <select className="select !h-8 !w-24 !text-xs" value={t.teacher_score ?? ''} onChange={(e) => e.target.value !== '' && mark(t, e.target.value)} aria-label="Teacher score">
                          <option value="">AI {t.evaluation?.score ?? '—'}</option>{[...Array(11).keys()].map((n) => <option key={n} value={n}>{n}/10</option>)}
                        </select>
                      )}
                    </div>
                    {t.answered_at ? <p className="text-sm text-muted mt-2 whitespace-pre-wrap">{t.answer || <i>(skipped)</i>}</p> : <p className="text-xs text-faint mt-2">Not answered yet</p>}
                    <Evaluation t={t} />
                    {t.reference && (done || d.can_mark) && <details className="mt-2"><summary className="text-xs text-faint cursor-pointer">Reference ({t.source})</summary><pre className="text-xs whitespace-pre-wrap mt-1 p-3 rounded-xl surface-2 border border-c font-sans">{t.reference.slice(0, 1200)}</pre></details>}
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>
        <div className="space-y-4">
          <Card>
            <CardHeader title="Progress" icon="target" />
            <div className="p-5 pt-3 space-y-2">
              {d.turns.map((t, i) => (
                <div key={t.id} className="flex items-center gap-2 text-sm">
                  <span className="w-6 h-6 rounded-full grid place-items-center text-[11px] font-semibold shrink-0" style={{ background: t.id === d.current_turn_id ? 'var(--c-blue)' : 'var(--surface-2)', color: t.id === d.current_turn_id ? 'white' : 'var(--muted)' }}>{i + 1}</span>
                  <span className="truncate flex-1 text-muted">{t.topic}{t.is_followup ? ' (follow-up)' : ''}</span>
                  {t.evaluation && <span className="tnum font-semibold text-xs" style={{ color: tone10(t.teacher_score ?? t.evaluation.score) }}>{(t.teacher_score ?? t.evaluation.score).toFixed(1)}</span>}
                </div>
              ))}
            </div>
          </Card>
          {d.can_mark && !done && (
            <Card>
              <CardHeader title="Examiner controls" subtitle="Only you see this" icon="cap" />
              <div className="p-5 pt-3 space-y-3">
                <Field label="Ask your own question"><textarea className="input" rows={2} value={tq} onChange={(e) => setTq(e.target.value)} placeholder="Why did you choose this dataset?" /></Field>
                <Button size="sm" variant="ghost" icon="plus" disabled={tq.trim().length < 5} onClick={addQ}>Add question</Button>
                <div className="h-px" style={{ background: 'var(--border)' }} />
                <Field label="Final viva mark (0-100, optional)" hint="Leave empty to use the AI understanding score"><input className="input" type="number" min={0} max={100} value={fin.teacher_marks} onChange={(e) => setFin({ ...fin, teacher_marks: e.target.value })} /></Field>
                <Field label="Comment"><textarea className="input" rows={2} value={fin.teacher_comment} onChange={(e) => setFin({ ...fin, teacher_comment: e.target.value })} /></Field>
                <Button className="w-full" icon="check" loading={busy === 'finish'} onClick={finish}>Finish viva</Button>
              </div>
            </Card>
          )}
          {!done && d.mode === 'practice' && !d.can_mark && cur && <Button variant="ghost" className="w-full" loading={busy === 'finish'} onClick={finish}>End practice now</Button>}
        </div>
      </div>
    </>
  );
}

export default function Viva({ project }) {
  const [sid, setSid] = useState(() => +new URLSearchParams(window.location.hash.split('?')[1] || '').get('s') || null);
  const list = useFetch(`/api/projects/${project.id}/viva`, [sid]);
  const open = (id) => { setSid(id); window.history.replaceState(null, '', `#/p/${project.id}/viva${id ? `?s=${id}` : ''}`); };
  if (sid) return <Session project={project} sid={sid} onBack={() => open(null)} />;
  return (
    <>
      <PageHeader eyebrow="Speech AI · NLP" title="Viva Room" subtitle="A personal examiner that only asks about the work each student actually did." />
      {(project.my_member_id || project.is_teacher) && <StartPanel project={project} onStarted={open} />}
      <Card className="mt-4">
        <CardHeader title={project.is_teacher ? 'All vivas' : 'My vivas'} icon="list" />
        <div className="p-2">
          {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
          {!list.data && !list.error && <div className="p-3"><Skeleton className="h-14" /></div>}
          {list.data?.length === 0 && <Empty icon="mic" title="No vivas yet" text="Start one above - it takes about 5 minutes." />}
          {list.data?.map((v) => (
            <button key={v.id} onClick={() => open(v.id)} className="w-full flex items-center gap-3 p-3 rounded-xl row-hover text-left">
              <Avatar name={v.member_name} size={34} />
              <div className="min-w-0 flex-1"><div className="text-sm font-semibold">{v.member_name}</div><div className="text-xs text-faint">{fmtDay(v.created_at)} · {v.num_questions} questions · {v.language === 'ur' ? 'Roman Urdu' : 'English'}</div></div>
              <Pill level={v.mode === 'official' ? 'info' : 'good'}>{v.mode}</Pill>
              {v.status === 'finished' ? (
                <div className="text-right w-24"><div className="font-display font-semibold tnum">{v.teacher_marks ?? v.summary?.understanding ?? '—'}{v.summary?.understanding != null || v.teacher_marks != null ? '%' : ''}</div><div className="text-[10.5px] text-faint">{v.teacher_marks != null ? 'teacher mark' : `band ${v.summary?.grade_band || '—'}`}</div></div>
              ) : <Pill level="medium">In progress</Pill>}
              <Icon name="right" size={16} className="text-faint" />
            </button>
          ))}
        </div>
      </Card>
    </>
  );
}
