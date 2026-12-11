import { useState } from 'react';
import Icon from '../components/icons.jsx';
import { Card, CardHeader, Empty, ErrorState, PageHeader, Pill, ScoreBar, Skeleton } from '../components/ui.jsx';
import { useFetch } from '../context/AppContext.jsx';

const LEVEL = { near_copy: ['Near copy', 'high'], heavy: ['Heavy overlap', 'medium'], similar: ['Similar', 'info'] };

// Highlight the shared passages inside a chunk (case-insensitive, punctuation-tolerant).
function Marked({ text, shared }) {
  if (!text) return null;
  const words = (p) => p.split(' ').map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('[^a-z0-9]+');
  const parts = shared?.length ? text.split(new RegExp(`(${shared.map(words).join('|')})`, 'gi')) : [text];
  return (
    <p className="text-[13px] leading-relaxed">
      {parts.map((p, i) => (i % 2 === 1
        ? <mark key={i} className="rounded px-0.5" style={{ background: 'color-mix(in srgb, var(--danger) 22%, transparent)', color: 'inherit' }}>{p}</mark>
        : <span key={i}>{p}</span>))}
    </p>
  );
}

function Match({ m, i }) {
  const [open, setOpen] = useState(i === 0);
  const [lab, tone] = LEVEL[m.level];
  return (
    <div className="rounded-2xl border border-c overflow-hidden">
      <button className="w-full flex items-center gap-3 px-4 py-3 text-left row-hover" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="font-display font-semibold tnum text-lg w-14">{Math.round(m.score * 100)}%</span>
        <div className="min-w-0 flex-1">
          <div className="text-sm font-medium truncate">{m.section || m.filename}</div>
          <div className="text-xs text-faint truncate">matches {m.other_project}{m.other_file ? ` · ${m.other_section || m.other_file}` : ''}</div>
        </div>
        <Pill level={tone}>{lab}</Pill>
        <Icon name="right" size={16} className={`transition-transform ${open ? 'rotate-90' : ''}`} />
      </button>
      {open && (
        <div className="px-4 pb-4 grid md:grid-cols-2 gap-3">
          <div className="rounded-xl surface-2 border border-c p-3">
            <div className="text-[11px] font-semibold text-faint mb-1.5">This project</div>
            <Marked text={m.text} shared={m.shared} />
          </div>
          <div className="rounded-xl surface-2 border border-c p-3">
            <div className="text-[11px] font-semibold text-faint mb-1.5">{m.other_project}</div>
            {m.other_text ? <Marked text={m.other_text} shared={m.shared} /> : (
              <p className="text-xs text-muted">The other team’s text is private. The highlighted sentences on the left also appear in their document - rewrite them in your own words or cite the source.</p>
            )}
          </div>
          <div className="md:col-span-2 text-xs text-faint flex flex-wrap gap-x-4 gap-y-1">
            <span>Word-level similarity (TF-IDF cosine): <b className="tnum">{Math.round(m.cosine * 100)}%</b></span>
            <span>Text inside shared passages: <b className="tnum">{Math.round(m.overlap * 100)}%</b></span>
            {m.uploaded_first && <span>{m.uploaded_first === 'this' ? 'This project uploaded its version first.' : 'The other project uploaded its version first.'}</span>}
          </div>
        </div>
      )}
    </div>
  );
}

export default function Originality({ project }) {
  const r = useFetch(`/api/projects/${project.id}/similarity`);
  const d = r.data;
  const tone = d ? (d.originality >= 85 ? 'var(--s-live)' : d.originality >= 60 ? 'var(--s-comm)' : 'var(--danger)') : undefined;
  return (
    <>
      <PageHeader eyebrow="Data science · text similarity" title="Originality check"
        subtitle={project.is_teacher ? 'Compares this team’s documents with every other project on this CollabIQ server. A match is a reason to look closer - not proof of copying.' : 'Check your report before you submit: any paragraph that also appears in another team’s document is highlighted.'} />
      {r.error && <ErrorState message={r.error} onRetry={r.reload} />}
      {!d && !r.error && <Skeleton className="h-64" />}
      {d && (
        <div className="grid xl:grid-cols-[320px_minmax(0,1fr)] gap-4">
          <div className="space-y-4">
            <Card className="p-5">
              <div className="text-xs text-faint">Original text</div>
              <div className="font-display font-bold text-5xl tnum mt-1" style={{ color: tone }}>{d.chunks_checked ? `${Math.round(d.originality)}%` : '—'}</div>
              <p className="text-xs text-muted mt-2">{d.chunks_checked} passages ({d.total_words.toLocaleString()} words) compared with {d.compared_with} passages from {d.other_projects} other project(s).</p>
            </Card>
            <Card>
              <CardHeader title="By document" icon="file" />
              <div className="p-5 pt-3 space-y-3">
                {d.files.length === 0 && <p className="text-sm text-muted">No written documents yet - upload the report or slides in Files & Git.</p>}
                {d.files.map((f) => (
                  <div key={f.file_id}>
                    <div className="flex justify-between text-sm mb-1"><span className="truncate pr-2">{f.filename}</span><span className="tnum font-semibold">{Math.round(f.originality)}%</span></div>
                    <ScoreBar value={f.originality} max={100} color={f.originality >= 85 ? 'var(--s-live)' : f.originality >= 60 ? 'var(--s-comm)' : 'var(--danger)'} />
                  </div>
                ))}
              </div>
            </Card>
            <Card className="p-5 text-xs text-muted leading-relaxed">
              <div className="font-semibold text-sm text-[var(--text)] mb-1.5 flex items-center gap-2"><Icon name="sparkles" size={14} />How it works</div>
              Each document is split into ~140-word passages. Passages are turned into TF-IDF vectors (words and word pairs) and compared with cosine similarity; identical runs of 6+ words are found as well. Code files are skipped because shared boilerplate is normal.
            </Card>
          </div>
          <Card>
            <CardHeader title="Matching passages" subtitle={d.matches.length ? `${d.matches.length} passage(s) also appear elsewhere - highlighted text is shared word for word` : undefined} icon="layers" />
            <div className="p-5 pt-3 space-y-3">
              {d.matches.length === 0
                ? <Empty icon="check" title="No overlap found" text={d.other_projects ? 'None of the passages closely match another project on this server.' : 'There are no other projects on this server to compare with yet.'} />
                : d.matches.map((m, i) => <Match key={`${m.file_id}-${i}`} m={m} i={i} />)}
            </div>
          </Card>
        </div>
      )}
    </>
  );
}
