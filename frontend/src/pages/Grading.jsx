import { useEffect, useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, CardHeader, ErrorState, Modal, PageHeader, Pill, Skeleton } from '../components/ui.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';
import { api, downloadFile } from '../services/api.js';
import { crossTone } from '../lib/members.js';

const TYPES = [['team', 'Team mark × contribution'], ['viva', 'From official viva'], ['contribution', 'From fair-share index'], ['individual', 'Entered by teacher']];

function RubricEditor({ rubric, onSave, onClose }) {
  const [rows, setRows] = useState(rubric.map((r) => ({ ...r })));
  const upd = (i, k, v) => setRows((x) => x.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  const total = rows.reduce((a, r) => a + (+r.max || 0), 0);
  return (
    <div className="space-y-2">
      {rows.map((r, i) => (
        <div key={i} className="grid grid-cols-[1fr_80px_190px_32px] gap-2 items-center">
          <input className="input !h-9" value={r.label} onChange={(e) => { upd(i, 'label', e.target.value); if (!rubric[i]) upd(i, 'key', e.target.value.toLowerCase().replace(/[^a-z0-9]+/g, '_').slice(0, 30) || `item${i}`); }} aria-label="Label" />
          <input className="input !h-9" type="number" min={1} value={r.max} onChange={(e) => upd(i, 'max', +e.target.value)} aria-label="Max marks" />
          <select className="select !h-9" value={r.type} onChange={(e) => upd(i, 'type', e.target.value)}>{TYPES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          <button className="icon-btn !w-8 !h-8" onClick={() => setRows((x) => x.filter((_, j) => j !== i))} aria-label="Remove"><Icon name="trash" size={14} /></button>
        </div>
      ))}
      <div className="flex justify-between items-center pt-2">
        <Button size="sm" variant="ghost" icon="plus" onClick={() => setRows((x) => [...x, { key: `item${x.length + 1}`, label: 'New item', max: 5, type: 'individual' }])}>Add item</Button>
        <span className="text-sm text-muted">Total <b className="tnum">{total}</b> marks</span>
      </div>
      <div className="flex justify-end gap-2 pt-3"><Button variant="ghost" onClick={onClose}>Cancel</Button><Button onClick={() => onSave(rows)}>Save rubric</Button></div>
    </div>
  );
}

export default function Grading({ project }) {
  const { toast } = useApp();
  const g = useFetch(`/api/projects/${project.id}/grading`);
  const [team, setTeam] = useState({});
  const [edit, setEdit] = useState(false);
  const d = g.data;
  useEffect(() => { if (d) setTeam(d.team_marks || {}); }, [d]);
  const put = async (body, msg) => { try { g.setData(await api.put(`/api/projects/${project.id}/grading`, body)); if (msg) toast(msg); } catch (x) { toast(x.message, 'error'); } };

  if (g.error) return <Card><ErrorState message={g.error} onRetry={g.reload} /></Card>;
  if (!d) return <Skeleton className="h-96" />;
  if (d.student_view) {
    const r = d.rows[0];
    return (
      <>
        <PageHeader title="My grade (preview)" subtitle="How your teacher’s rubric applies to you. Final marks are decided by your teacher." />
        {!r ? <Card className="p-6 text-sm text-muted">Only team members have a grade.</Card> : (
          <Card className="p-6">
            <div className="flex items-center gap-6 flex-wrap">
              <div><div className="text-xs text-muted">Total so far</div><div className="font-display text-4xl font-semibold tnum">{r.total}<span className="text-lg text-faint">/{d.total_max}</span></div></div>
              <div><div className="text-xs text-muted">Grade</div><div className="font-display text-4xl font-semibold">{r.letter || '—'}</div>{!r.complete && <div className="text-[11px] text-faint">waiting for some marks</div>}</div>
            </div>
            <div className="mt-6 divide-c">
              {d.rubric.map((c) => { const cell = r.cells[c.key]; return (
                <div key={c.key} className="py-3 flex items-center gap-3 text-sm"><span className="flex-1">{c.label}<span className="block text-xs text-faint">{cell.basis}</span></span><span className="font-semibold tnum">{cell.final ?? '—'} / {c.max}</span></div>
              ); })}
            </div>
          </Card>
        )}
      </>
    );
  }
  const teamItems = d.rubric.filter((c) => c.type === 'team');
  return (
    <>
      <PageHeader eyebrow="Supervisor" title="Grading" subtitle="AI suggests each mark from evidence; you always have the final say. Type in any cell to override it."
        actions={<>
          <Button variant="ghost" icon="sliders" onClick={() => setEdit(true)}>Edit rubric</Button>
          <Button icon="download" onClick={() => downloadFile(`/api/projects/${project.id}/grading.csv`, 'grades.csv').catch((x) => toast(x.message, 'error'))}>Export CSV</Button>
        </>} />
      {teamItems.length > 0 && (
        <Card className="mb-4">
          <CardHeader title="Team marks" subtitle="One mark for the whole team’s work. Each student gets it × their contribution factor (0.6-1.1)." icon="users" />
          <div className="p-5 flex flex-wrap gap-4 items-end">
            {teamItems.map((c) => (
              <label key={c.key} className="block"><span className="label">{c.label} (/{c.max})</span>
                <input className="input !w-32" type="number" min={0} max={c.max} step="0.5" value={team[c.key] ?? ''} onChange={(e) => setTeam({ ...team, [c.key]: e.target.value === '' ? null : +e.target.value })} /></label>
            ))}
            <Button onClick={() => put({ team_marks: team }, 'Team marks saved')}>Save team marks</Button>
          </div>
        </Card>
      )}
      <Card>
        <div className="overflow-x-auto scroll-thin">
          <table className="grid-t">
            <thead><tr><th>Student</th><th>Fair-share</th>{d.rubric.map((c) => <th key={c.key} className="!whitespace-normal min-w-[5.5rem] max-w-[8rem]">{c.label}<span className="block normal-case tracking-normal font-medium">/{c.max}</span></th>)}<th>Total</th><th>Grade</th><th>Cross-check</th></tr></thead>
            <tbody>
              {d.rows.map((r) => (
                <tr key={r.member_id} className="row-hover">
                  <td><div className="flex items-center gap-2"><Avatar name={r.name} size={28} /><span className="font-medium whitespace-nowrap">{r.name}</span></div></td>
                  <td className="tnum">{r.fair_share_index?.toFixed(2) ?? '—'}<span className="block text-[10.5px] text-faint">×{r.factor.toFixed(2)}</span></td>
                  {d.rubric.map((c) => {
                    const cell = r.cells[c.key];
                    return (
                      <td key={c.key} title={cell.basis}>
                        <input key={`${cell.override}`} className="input !h-8 !w-[4.6rem] !px-2 tnum" type="number" min={0} max={c.max} step="0.5" defaultValue={cell.override ?? ''} placeholder={cell.suggested ?? '—'}
                          style={cell.override != null ? { borderColor: 'var(--c-violet)' } : undefined}
                          onBlur={(e) => { const v = e.target.value === '' ? null : +e.target.value; if (v !== (cell.override ?? null)) put({ overrides: { [`${r.member_id}:${c.key}`]: v } }, v == null ? 'Override removed' : 'Mark saved'); }}
                          aria-label={`${r.name} ${c.label}`} />
                        <span className="block text-[10px] text-faint mt-0.5">{cell.override != null ? `AI: ${cell.suggested ?? '—'}` : cell.suggested != null ? 'AI' : 'missing'}</span>
                      </td>
                    );
                  })}
                  <td className="font-display font-semibold tnum whitespace-nowrap">{r.total}<span className="block text-[10.5px] text-faint font-sans font-normal">{r.percent}%</span></td>
                  <td className="font-display text-lg font-semibold">{r.letter || <span className="text-xs text-faint font-sans" title="Some marks are still missing">—</span>}</td>
                  <td><Pill level={crossTone(r.cross_check)} title={r.cross_check.text}>{r.cross_check.label}</Pill></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="px-5 py-4 border-t border-c text-xs text-muted flex gap-2"><Icon name="shield" size={14} className="shrink-0 mt-0.5" />Grey numbers are AI suggestions (hover a cell to see why). A purple border means you overrode it. Cross-check compares recorded work with the official viva - a “couldn’t explain” flag is a reason to ask more questions, not proof of cheating.</div>
      </Card>
      <Modal open={edit} onClose={() => setEdit(false)} title="Rubric" subtitle="Items, maximum marks and where each suggestion comes from" width="max-w-2xl">
        {edit && <RubricEditor rubric={d.rubric} onClose={() => setEdit(false)} onSave={(rows) => { put({ rubric: rows }, 'Rubric saved'); setEdit(false); }} />}
      </Modal>
    </>
  );
}
