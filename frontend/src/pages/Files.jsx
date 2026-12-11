import { useRef, useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, CardHeader, Empty, ErrorState, Field, Modal, PageHeader, Pill, Segmented, Skeleton, ago, fmtDay } from '../components/ui.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';
import { api, fileToBase64 } from '../services/api.js';

const KIND = { report: ['Document', 'book'], slides: ['Slides', 'grid'], code: ['Code', 'cpu'], notebook: ['Notebook', 'activity'], archive: ['Zip', 'layers'], text: ['Text', 'file'], other: ['File', 'file'] };
// PowerShell's `>` writes UTF-16, cmd/git-bash write UTF-8: detect the BOM so both work.
async function readText(file) {
  const b = new Uint8Array(await file.arrayBuffer());
  if (b[0] === 0xff && b[1] === 0xfe) return new TextDecoder('utf-16le').decode(b);
  if (b[0] === 0xfe && b[1] === 0xff) return new TextDecoder('utf-16be').decode(b);
  return new TextDecoder('utf-8').decode(b);
}
const ACCEPT = '.pdf,.docx,.pptx,.ipynb,.zip,.py,.js,.jsx,.ts,.tsx,.java,.c,.cpp,.cs,.php,.go,.rb,.sql,.r,.html,.css,.md,.txt,.csv,.json';

export function Uploader({ project, milestoneId, onDone, compact }) {
  const { toast } = useApp();
  const [busy, setBusy] = useState(null);
  const [hot, setHot] = useState(false);
  const input = useRef(null);
  const upload = async (files) => {
    for (const f of files) {
      if (f.size > 25 * 1024 * 1024) { toast(`${f.name} is larger than 25 MB`, 'error'); continue; }
      setBusy(f.name);
      try {
        const r = await api.post(`/api/projects/${project.id}/files`, { filename: f.name, content_b64: await fileToBase64(f), milestone_id: milestoneId || null });
        toast(r.warning ? `${f.name}: ${r.warning}` : `${f.name} uploaded · ${r.words.toLocaleString()} words, ${r.chunks} sections read by the AI`, r.warning ? 'info' : 'success');
      } catch (x) { toast(`${f.name}: ${x.message}`, 'error'); }
    }
    setBusy(null); onDone?.();
  };
  return (
    <div onDragOver={(e) => { e.preventDefault(); setHot(true); }} onDragLeave={() => setHot(false)} onDrop={(e) => { e.preventDefault(); setHot(false); upload([...e.dataTransfer.files]); }}
      onClick={() => !busy && input.current?.click()} role="button" tabIndex={0}
      className={`rounded-2xl border-2 border-dashed border-c text-center cursor-pointer transition-all hover:border-[var(--border-strong)] ${compact ? 'p-4' : 'p-8'} ${hot ? 'drop-hot' : ''}`} style={{ background: 'var(--surface-2)' }}>
      <input ref={input} type="file" multiple hidden accept={ACCEPT} onChange={(e) => { upload([...e.target.files]); e.target.value = ''; }} />
      {busy ? (
        <div className="flex items-center justify-center gap-2 text-sm"><span className="w-4 h-4 rounded-full border-2 border-current border-t-transparent animate-spin" />Reading {busy}…</div>
      ) : (
        <>
          <Icon name="upload" size={compact ? 20 : 28} className="mx-auto" style={{ color: 'var(--c-cyan)' }} />
          <div className="text-sm font-semibold mt-2">Drop files here or click to choose</div>
          {!compact && <div className="text-xs text-faint mt-1">Report (PDF/Word), slides (PowerPoint), notebooks, code files or a .zip of your code · max 25 MB</div>}
        </>
      )}
    </div>
  );
}

function GitPanel({ project }) {
  const { toast } = useApp();
  const g = useFetch(`/api/projects/${project.id}/git`);
  const [mode, setMode] = useState('paste');
  const [text, setText] = useState('');
  const [path, setPath] = useState('');
  const [busy, setBusy] = useState(false);
  const canMap = project.is_leader || project.is_teacher;
  const done = (r) => { toast(`${r.added} new commits imported${r.duplicates ? ` (${r.duplicates} already there)` : ''}`); setText(''); g.reload(true); };
  const importText = async (t) => { setBusy(true); try { done(await api.post(`/api/projects/${project.id}/git/text`, { text: t })); } catch (x) { toast(x.message, 'error'); } finally { setBusy(false); } };
  const importFolder = async () => { setBusy(true); try { done(await api.post(`/api/projects/${project.id}/git/folder`, { path })); } catch (x) { toast(x.message, 'error'); } finally { setBusy(false); } };
  const map = async (key, v) => {
    try { g.setData(await api.put(`/api/projects/${project.id}/git/identity`, { mapping: { [key]: v ? +v : null } })); toast('Author matched'); } catch (x) { toast(x.message, 'error'); }
  };
  const d = g.data;
  return (
    <Card>
      <CardHeader title="Git history" subtitle="Commits show who wrote which code. Lock files, build output and huge auto-generated commits are filtered out." icon="git"
        action={d?.commits ? <Pill level="good">{d.commits} commits</Pill> : null} />
      <div className="p-5 space-y-4">
        <Segmented size="sm" value={mode} onChange={setMode} options={[['paste', 'Paste / upload log'], ['folder', 'Read a folder on this PC']]} />
        {mode === 'paste' ? (
          <>
            <div className="text-xs text-muted">1. Open a terminal <b>inside your project folder</b> and run this command (copy button on the right):</div>
            <div className="flex gap-2">
              <code className="flex-1 text-[11px] p-2.5 rounded-xl surface-2 border border-c overflow-x-auto whitespace-nowrap scroll-thin">{d?.command || '…'} &gt; gitlog.txt</code>
              <button className="icon-btn shrink-0" aria-label="Copy command" onClick={() => { navigator.clipboard?.writeText(`${d.command} > gitlog.txt`); toast('Command copied', 'info'); }}><Icon name="copy" size={16} /></button>
            </div>
            <div className="text-xs text-muted">2. Upload the <b>gitlog.txt</b> file it creates, or paste its text:</div>
            <textarea className="input font-mono !text-xs" rows={4} value={text} onChange={(e) => setText(e.target.value)} placeholder="@@@a1b2c3|Ali Raza|ali@gmail.com|2026-11-02T10:00:00+05:00|Add login page …" />
            <div className="flex gap-2 justify-end">
              <label className="btn btn-ghost btn-sm cursor-pointer"><Icon name="upload" size={14} />gitlog.txt<input type="file" hidden accept=".txt,.log" onChange={async (e) => { const f = e.target.files[0]; if (f) importText(await readText(f)); e.target.value = ''; }} /></label>
              <Button size="sm" icon="git" loading={busy} disabled={text.trim().length < 10} onClick={() => importText(text)}>Import</Button>
            </div>
          </>
        ) : (
          <>
            <Field label="Project folder path" hint="Works when CollabIQ runs on the same computer as the code and Git is installed. Example: C:\Users\you\Desktop\my-fyp">
              <input className="input" value={path} onChange={(e) => setPath(e.target.value)} placeholder="C:\Users\...\my-project" />
            </Field>
            <div className="flex justify-end"><Button size="sm" icon="git" loading={busy} disabled={path.length < 2} onClick={importFolder}>Read Git history</Button></div>
          </>
        )}
        {d?.authors?.length > 0 && (
          <div>
            <div className="text-xs font-semibold text-muted mb-2 mt-2">Who is who - AI matched Git names to team members</div>
            <div className="divide-c rounded-xl border border-c">
              {d.authors.map((a) => (
                <div key={a.key} className="p-3 flex items-center gap-3 text-sm flex-wrap">
                  <div className="min-w-0 flex-1"><div className="font-medium truncate">{a.name} <span className="text-faint font-normal">&lt;{a.email}&gt;</span></div><div className="text-[11px] text-faint">{a.commits} commits · {a.manual ? 'set by hand' : a.why}</div></div>
                  {!a.member_id && <Pill level="medium">Not matched</Pill>}
                  <select className="select !h-8 !w-44 !text-xs" disabled={!canMap} value={a.member_id || ''} onChange={(e) => map(a.key, e.target.value)} aria-label={`Member for ${a.name}`}>
                    <option value="">Not a team member</option>{project.members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
                  </select>
                </div>
              ))}
            </div>
          </div>
        )}
        {d?.recent?.length > 0 && (
          <div>
            <div className="text-xs font-semibold text-muted mb-2">Latest commits</div>
            <div className="space-y-1.5 max-h-56 overflow-y-auto scroll-thin">
              {d.recent.slice(0, 12).map((c) => (
                <div key={c.hash} className="flex items-center gap-2 text-xs"><code className="text-faint">{c.hash.slice(0, 7)}</code><span className="truncate flex-1">{c.message}</span><span className="text-faint shrink-0">{c.author} · {fmtDay(c.date)}</span><span className="tnum text-faint w-14 text-right">{c.lines ?? 0} ln</span></div>
              ))}
            </div>
          </div>
        )}
      </div>
    </Card>
  );
}

export default function Files({ project }) {
  const { toast } = useApp();
  const list = useFetch(`/api/projects/${project.id}/files`);
  const [prev, setPrev] = useState(null);
  const show = async (f) => { try { setPrev(await api.get(`/api/projects/${project.id}/files/${f.id}/preview`)); } catch (x) { toast(x.message, 'error'); } };
  const remove = async (f) => { try { await api.del(`/api/projects/${project.id}/files/${f.id}`); toast('File deleted', 'info'); list.reload(true); } catch (x) { toast(x.message, 'error'); } };
  return (
    <>
      <PageHeader title="Files & Git" subtitle="Everything the team builds. The AI reads these files to measure document work and to write each member’s personal viva questions." />
      <div className="grid xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)] gap-4">
        <div className="space-y-4">
          {project.my_member_id ? <Uploader project={project} onDone={() => list.reload(true)} /> : <Card className="p-4 text-sm text-muted">Only team members upload files. As a teacher you can open and review them.</Card>}
          <Card>
            <CardHeader title="Project files" subtitle="Uploaded by the team (newest first)" icon="file" />
            <div className="p-2">
              {list.error && <ErrorState message={list.error} onRetry={list.reload} />}
              {!list.data && !list.error && <div className="p-3 space-y-2"><Skeleton className="h-12" /><Skeleton className="h-12" /></div>}
              {list.data?.length === 0 && <Empty icon="file" title="No files yet" text="Upload your report, slides or code so the viva questions are about YOUR project." />}
              {list.data?.map((f) => {
                const [label, icon] = KIND[f.kind] || KIND.other;
                return (
                  <div key={f.id} className="flex items-center gap-3 p-3 rounded-xl row-hover">
                    <span className="w-10 h-10 rounded-xl grid place-items-center surface-2 border border-c shrink-0" style={{ color: 'var(--c-cyan)' }}><Icon name={icon} size={17} /></span>
                    <button className="min-w-0 flex-1 text-left" onClick={() => show(f)}>
                      <div className="text-sm font-medium truncate">{f.filename}</div>
                      <div className="text-xs text-faint flex items-center gap-1.5 flex-wrap">{label} · {(f.words || 0).toLocaleString()} words · {f.chunks} AI sections · {f.member_name && <><Avatar name={f.member_name} size={14} />{f.member_name.split(' ')[0]}</>} · {ago(f.uploaded_at)}</div>
                    </button>
                    {f.purpose === 'submission' && <Pill level="info">Submission</Pill>}
                    {(project.is_leader || f.member_id === project.my_member_id) && <button className="text-faint hover:text-[var(--danger)]" onClick={() => remove(f)} aria-label="Delete file"><Icon name="trash" size={15} /></button>}
                  </div>
                );
              })}
            </div>
          </Card>
        </div>
        <GitPanel project={project} />
      </div>
      <Modal open={!!prev} onClose={() => setPrev(null)} title={prev?.file.filename} subtitle="What the AI extracted (first sections)" width="max-w-2xl">
        {prev?.excerpts.length === 0 && <p className="text-sm text-muted">No readable text was found in this file.</p>}
        <div className="space-y-3">{prev?.excerpts.map((e, i) => <div key={i} className="rounded-xl surface-2 border border-c p-3"><div className="text-[11px] text-faint mb-1">{e.source}</div><pre className="text-xs whitespace-pre-wrap font-sans">{e.text.slice(0, 900)}</pre></div>)}</div>
      </Modal>
    </>
  );
}
