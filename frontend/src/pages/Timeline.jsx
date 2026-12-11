import { useEffect, useMemo, useRef, useState } from 'react';
import Icon from '../components/icons.jsx';
import { Card, Empty, ErrorState, PageHeader, Segmented, Skeleton } from '../components/ui.jsx';
import { useFetch } from '../context/AppContext.jsx';
import { colorOf } from '../lib/members.js';
import { go } from '../lib/route.js';

const DAY = 864e5;
const d0 = (s) => new Date(`${s.slice(0, 10)}T00:00:00`);
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const fmt = (d, o = { day: 'numeric', month: 'short' }) => d.toLocaleDateString([], o);
const WEEK = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

function Gantt({ data, project }) {
  const today = d0(data.today);
  const start = d0(data.start);
  const lastDue = Math.max(...data.tasks.map((t) => (t.due ? +d0(t.due) : 0)), ...data.milestones.map((m) => (m.due_date ? +d0(m.due_date) : 0)), data.deadline ? +d0(data.deadline) : 0, +today);
  const end = new Date(lastDue + 4 * DAY);
  const days = Math.round((end - start) / DAY) + 1;
  const PX = days > 120 ? 9 : days > 70 ? 13 : 18;
  const W = days * PX;
  const x = (d) => Math.round(((d - start) / DAY) * PX);
  const groups = [...data.members.map((m) => ({ id: m.id, name: m.name })), { id: null, name: 'Unassigned' }]
    .map((g) => ({ ...g, tasks: data.tasks.filter((t) => (t.assignee_id ?? null) === g.id) })).filter((g) => g.tasks.length);
  const weeks = [];
  for (let t = +start; t <= +end; t += 7 * DAY) weeks.push(new Date(t));
  const lines = [[today, 'Today', 'var(--accent-2)', false], ...(data.deadline ? [[d0(data.deadline), 'Deadline', 'var(--danger)', true]] : [])];

  const Row = ({ label, sub, children, h = 34 }) => (
    <div className="flex border-b border-c" style={{ height: h }}>
      <div className="w-[230px] shrink-0 px-4 flex flex-col justify-center sticky left-0 z-[2] border-r border-c" style={{ background: 'var(--surface-solid)' }}>
        <div className="text-[12.5px] font-medium truncate">{label}</div>{sub && <div className="text-[10.5px] text-faint truncate">{sub}</div>}
      </div>
      <div className="relative" style={{ width: W }}>{children}</div>
    </div>
  );

  const box = useRef(null);
  useEffect(() => {   // open the chart scrolled so "Today" is in view (older weeks stay one scroll away)
    const el = box.current; if (!el) return;
    el.scrollLeft = Math.max(0, x(today) + 230 - el.clientWidth * 0.7);
  }, [data]);   // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Card className="overflow-hidden">
      <div ref={box} className="overflow-x-auto scroll-thin">
        <div style={{ width: W + 230 }} className="relative">
          {/* header */}
          <div className="flex border-b border-c sticky top-0 z-[3]" style={{ background: 'color-mix(in srgb, var(--accent) 4%, var(--surface-solid))' }}>
            <div className="w-[230px] shrink-0 px-4 py-2.5 text-[11px] font-bold uppercase tracking-wider text-faint sticky left-0 z-[2] border-r border-c" style={{ background: 'color-mix(in srgb, var(--accent) 4%, var(--surface-solid))' }}>Task</div>
            <div className="relative h-10" style={{ width: W }}>
              {weeks.map((w) => <span key={+w} className="absolute top-3 text-[10.5px] text-faint tnum whitespace-nowrap" style={{ left: x(w) + 4 }}>{fmt(w)}</span>)}
            </div>
          </div>
          {/* grid + reference lines */}
          <div className="absolute top-10 bottom-0 pointer-events-none" style={{ left: 230, width: W }}>
            {weeks.map((w) => <span key={+w} className="absolute top-0 bottom-0 w-px" style={{ left: x(w), background: 'var(--grid)' }} />)}
            {lines.map(([d, label, color, dashed]) => (
              <span key={label} className="absolute top-0 bottom-0 z-[1]" style={{ left: x(d) + PX / 2, borderLeft: `2px ${dashed ? 'dashed' : 'solid'} ${color}` }}>
                <span className="absolute -top-0.5 left-1 text-[10px] font-bold px-1.5 rounded" style={{ color: '#fff', background: color }}>{label}</span>
              </span>
            ))}
          </div>
          <Row label="Milestones & meetings" h={40}>
            {data.milestones.filter((m) => m.due_date).map((m) => (
              <button key={`m${m.id}`} title={`${m.title} · ${fmt(d0(m.due_date))}`} onClick={() => go(`/p/${project.id}/milestones`)}
                className="absolute top-[11px] w-4 h-4 rotate-45 rounded-[3px]" style={{ left: x(d0(m.due_date)) + PX / 2 - 8, background: 'var(--accent-2)', boxShadow: '0 0 0 2px var(--surface-solid)' }} />
            ))}
            {data.meetings.map((m) => (
              <button key={`t${m.id}`} title={`Meeting: ${m.title} · ${fmt(new Date(m.at))}`} onClick={() => go(`/p/${project.id}/meetings`)}
                className="absolute top-[13px] w-3 h-3 rounded-full" style={{ left: x(d0(m.at)) + PX / 2 - 6, background: 'var(--accent)', boxShadow: '0 0 0 2px var(--surface-solid)' }} />
            ))}
          </Row>
          {groups.map((g) => (
            <div key={g.id ?? 'none'}>
              <div className="h-8 border-b border-c relative z-[2]" style={{ background: 'color-mix(in srgb, var(--accent) 4%, var(--surface-solid))', width: W + 230 }}>
                <div className="sticky left-0 inline-flex items-center gap-2 px-4 h-8 text-[11px] font-bold uppercase tracking-wider whitespace-nowrap">
                  <span className="w-2.5 h-2.5 rounded-full" style={{ background: g.id ? colorOf(project, g.id) : 'var(--s-na)' }} />{g.name}<span className="text-faint font-semibold normal-case tracking-normal">· {g.tasks.length} task(s)</span>
                </div>
              </div>
              {g.tasks.map((t) => {
                const s = d0(t.start);
                const due = t.due ? d0(t.due) : null;
                const e = t.completed ? d0(t.completed) : due || today;
                const late = t.status !== 'done' && due && due < today;
                const color = g.id ? colorOf(project, g.id) : 'var(--s-na)';
                const left = x(s), width = Math.max(x(e) - left + PX, PX * 2);
                const state = t.status === 'done' ? 'Done' : late ? 'Overdue' : t.status === 'doing' ? 'In progress' : 'To do';
                return (
                  <Row key={t.id} label={t.title} sub={`${state}${due ? ` · due ${fmt(due)}` : ''}`}>
                    <div className="gantt-bar" title={`${t.title}\n${fmt(s)} → ${fmt(e)} · ${state}`}
                      style={{ left, width, top: 6, background: t.status === 'done' ? color : `color-mix(in srgb, ${color} 24%, var(--surface-solid))`,
                        color: t.status === 'done' ? '#fff' : 'var(--text)', border: late ? '2px solid var(--danger)' : `1px solid color-mix(in srgb, ${color} 55%, transparent)` }}>
                      {t.status === 'done' && <Icon name="check" size={11} className="mr-1" />}{width > 70 ? state : ''}
                    </div>
                  </Row>
                );
              })}
            </div>
          ))}
        </div>
      </div>
      <div className="flex flex-wrap gap-x-5 gap-y-2 px-5 py-3 text-xs text-muted border-t border-c">
        <span className="inline-flex items-center gap-2"><span className="w-5 h-2.5 rounded" style={{ background: 'var(--series-1)' }} />Done (member colour)</span>
        <span className="inline-flex items-center gap-2"><span className="w-5 h-2.5 rounded border" style={{ background: 'color-mix(in srgb, var(--series-1) 24%, var(--surface-solid))', borderColor: 'var(--series-1)' }} />Open</span>
        <span className="inline-flex items-center gap-2"><span className="w-5 h-2.5 rounded" style={{ border: '2px solid var(--danger)' }} />Overdue</span>
        <span className="inline-flex items-center gap-2"><span className="w-2.5 h-2.5 rotate-45 rounded-[2px]" style={{ background: 'var(--accent-2)' }} />Milestone</span>
        <span className="inline-flex items-center gap-2"><span className="w-2.5 h-2.5 rounded-full" style={{ background: 'var(--accent)' }} />Meeting</span>
      </div>
    </Card>
  );
}

function Calendar({ data, project }) {
  const today = d0(data.today);
  const [month, setMonth] = useState(new Date(today.getFullYear(), today.getMonth(), 1));
  const items = useMemo(() => {
    const m = {};
    const push = (k, it) => { (m[k] = m[k] || []).push(it); };
    data.tasks.filter((t) => t.due).forEach((t) => push(t.due.slice(0, 10), { kind: 'task', t }));
    data.milestones.filter((x) => x.due_date).forEach((x) => push(x.due_date.slice(0, 10), { kind: 'ms', t: x }));
    data.meetings.forEach((x) => push(x.at.slice(0, 10), { kind: 'meet', t: x }));
    return m;
  }, [data]);
  const first = new Date(month);
  const offset = (first.getDay() + 6) % 7;
  const cells = Array.from({ length: 42 }, (_, i) => new Date(first.getFullYear(), first.getMonth(), i - offset + 1));
  const shift = (n) => setMonth(new Date(month.getFullYear(), month.getMonth() + n, 1));
  return (
    <Card className="overflow-hidden">
      <div className="flex items-center gap-2 px-5 py-4">
        <h3 className="font-display font-bold text-lg">{fmt(month, { month: 'long', year: 'numeric' })}</h3>
        <div className="ml-auto flex gap-2">
          <button className="icon-btn" onClick={() => shift(-1)} aria-label="Previous month"><Icon name="left" /></button>
          <button className="btn btn-ghost btn-sm" onClick={() => setMonth(new Date(today.getFullYear(), today.getMonth(), 1))}>Today</button>
          <button className="icon-btn" onClick={() => shift(1)} aria-label="Next month"><Icon name="right" /></button>
        </div>
      </div>
      <div className="grid grid-cols-7 border-t border-c" style={{ background: 'var(--surface-2)' }}>
        {WEEK.map((w) => <div key={w} className="px-2 py-2 text-[11px] font-bold uppercase tracking-wider text-faint border-r border-c last:border-r-0">{w}</div>)}
      </div>
      <div className="grid grid-cols-7 border-t border-c">
        {cells.map((d) => {
          const k = iso(d), list = items[k] || [];
          const inMonth = d.getMonth() === month.getMonth();
          const isToday = k === data.today, isDeadline = k === data.deadline;
          return (
            <div key={k} className="cal-cell" style={{ background: inMonth ? 'transparent' : 'var(--surface-2)', opacity: inMonth ? 1 : 0.55 }}>
              <div className="flex items-center gap-1">
                <span className={`text-xs tnum w-6 h-6 grid place-items-center rounded-full ${isToday ? 'text-white font-bold' : 'text-muted'}`} style={isToday ? { background: 'var(--grad)' } : undefined}>{d.getDate()}</span>
                {isDeadline && <span className="text-[10px] font-bold px-1.5 rounded" style={{ color: 'var(--danger)', background: 'color-mix(in srgb, var(--danger) 12%, transparent)' }}>Deadline</span>}
              </div>
              {list.slice(0, 4).map((it, i) => {
                if (it.kind === 'task') {
                  const late = it.t.status !== 'done' && it.t.due < data.today;
                  const c = it.t.assignee_id ? colorOf(project, it.t.assignee_id) : 'var(--s-na)';
                  return <button key={i} onClick={() => go(`/p/${project.id}/tasks`)} title={`${it.t.title} · ${it.t.assignee || 'Unassigned'}`} className="cal-item"
                    style={{ background: `color-mix(in srgb, ${c} 14%, transparent)`, borderLeft: `3px solid ${late ? 'var(--danger)' : c}`, textDecoration: it.t.status === 'done' ? 'line-through' : 'none', color: late ? 'var(--danger)' : 'var(--text)' }}>{it.t.title}</button>;
                }
                if (it.kind === 'ms') return <button key={i} onClick={() => go(`/p/${project.id}/milestones`)} className="cal-item font-semibold text-white" style={{ background: 'var(--accent-2)' }}>◆ {it.t.title}</button>;
                return <button key={i} onClick={() => go(`/p/${project.id}/meetings`)} className="cal-item font-semibold" style={{ background: 'var(--accent-soft)', color: 'var(--accent)' }}>● {it.t.at.slice(11, 16)} {it.t.title}</button>;
              })}
              {list.length > 4 && <div className="text-[10.5px] text-faint mt-1 px-1">+{list.length - 4} more</div>}
            </div>
          );
        })}
      </div>
    </Card>
  );
}

export default function Timeline({ project }) {
  const { data, loading, error, reload } = useFetch(`/api/projects/${project.id}/timeline`);
  const [view, setView] = useState('gantt');
  const stats = useMemo(() => {
    if (!data) return null;
    const open = data.tasks.filter((t) => t.status !== 'done');
    return { open: open.length, late: open.filter((t) => t.due && t.due < data.today).length,
      week: open.filter((t) => t.due && t.due >= data.today && (d0(t.due) - d0(data.today)) / DAY <= 7).length,
      next: data.milestones.find((m) => m.due_date >= data.today) };
  }, [data]);
  return (
    <div className="fade-in">
      <PageHeader eyebrow="Planning" title="Timeline & calendar" subtitle="Every task, milestone and meeting on one timeline. Bars run from when a task was created to when it was finished (or is due)."
        actions={<Segmented value={view} onChange={setView} options={[['gantt', 'Gantt'], ['calendar', 'Calendar']]} />} />
      {error && <Card><ErrorState message={error} onRetry={reload} /></Card>}
      {loading && <Skeleton className="h-[480px]" />}
      {data && (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-5 stagger">
            {[['Open tasks', stats.open, 'kanban', 'var(--accent)'], ['Overdue', stats.late, 'alert', 'var(--danger)'], ['Due in 7 days', stats.week, 'clock', 'var(--s-comm)'],
              ['Next milestone', stats.next ? fmt(d0(stats.next.due_date)) : '—', 'flag', 'var(--accent-2)', stats.next?.title]].map(([l, v, i, c, sub]) => (
              <Card key={l} className="p-4 flex items-center gap-3">
                <span className="icon-tile w-11 h-11" style={{ background: `color-mix(in srgb, ${c} 13%, transparent)`, color: c }}><Icon name={i} size={19} /></span>
                <div className="min-w-0"><div className="text-xs text-muted">{l}</div><div className="font-display text-2xl font-bold tnum leading-tight">{v}</div>{sub && <div className="text-[11px] text-faint truncate">{sub}</div>}</div>
              </Card>
            ))}
          </div>
          {!data.tasks.length && !data.milestones.length ? <Card><Empty icon="calendar" title="Nothing scheduled yet" text="Add tasks with deadlines, milestones or meetings and they appear here." /></Card>
            : view === 'gantt' ? <Gantt data={data} project={project} /> : <Calendar data={data} project={project} />}
        </>
      )}
      {data && view === 'gantt' && <p className="text-xs text-faint mt-3">Tip: scroll sideways on the chart. Hover a bar for its dates; click a milestone or meeting to open it.</p>}
    </div>
  );
}

