import { useEffect, useMemo, useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, CardHeader, Empty, ErrorState, Kpi, PageHeader, Pill, Segmented, Skeleton, fmtDate, fmtDay, fmtTime } from '../components/ui.jsx';
import { useFetch } from '../context/AppContext.jsx';

const TYPE = {
  task: ['Tasks', 'kanban', 'var(--series-1)'],
  commit: ['Commits', 'git', 'var(--series-2)'],
  file: ['Files', 'file', 'var(--series-3)'],
  message: ['Chat', 'chat', 'var(--series-4)'],
  meeting: ['Meetings', 'meeting', 'var(--c-blue)'],
  submission: ['Submissions', 'flag', 'var(--s-live)'],
  viva: ['Viva', 'mic', 'var(--accent)'],
};
const TONE = { good: 'var(--s-live)', warn: 'var(--s-comm)', bad: 'var(--danger)' };

function TeamTable({ team, selected, onPick }) {
  const cols = [
    ['Tasks done', (t) => `${t.tasks_done}/${t.tasks_assigned}`],
    ['Overdue', (t) => (t.tasks_overdue ? <b style={{ color: 'var(--danger)' }}>{t.tasks_overdue}</b> : '0')],
    ['Commits', (t) => <>{t.commits}<span className="text-faint text-[11px]"> · {t.lines} lines</span></>],
    ['Files', (t) => t.files],
    ['Work chat', (t) => t.work_messages],
    ['Meetings', (t) => (t.meetings_past ? `${t.meetings_attended}/${t.meetings_past}` : '—')],
    ['Submissions', (t) => t.submissions],
    ['Viva', (t) => (t.viva ? <>{Math.round(t.viva.score)}<span className="text-faint text-[11px]">{t.viva.mode === 'official' ? '' : ' (practice)'}</span></> : '—')],
    ['Active days', (t) => t.active_days],
    ['Last active', (t) => (t.last_active ? fmtDate(t.last_active) : '—')],
  ];
  return (
    <Card className="mb-6 overflow-hidden">
      <CardHeader icon="users" title="Whole team at a glance" subtitle="Click a student to open their full work log below." />
      <div className="overflow-x-auto mt-4">
        <table className="w-full text-[13px]">
          <thead><tr className="text-left text-[11px] uppercase tracking-wider text-faint border-b border-c">
            <th className="pl-5 pr-3 py-2.5 font-bold">Student</th>
            {cols.map(([h]) => <th key={h} className="px-2.5 py-2.5 font-bold whitespace-nowrap text-right last:pr-5">{h}</th>)}
          </tr></thead>
          <tbody>{team.map((t) => {
            const on = t.member_id === selected;
            return (
              <tr key={t.member_id} onClick={() => onPick(t.member_id)} className="cursor-pointer border-b border-c last:border-0 hover:bg-[var(--bg2)]"
                style={on ? { background: 'color-mix(in srgb, var(--accent) 8%, transparent)' } : undefined}>
                <td className="px-5 py-3"><div className="flex items-center gap-2.5"><Avatar name={t.name} size={28} />
                  <div className="min-w-0"><div className="font-semibold truncate">{t.name}{t.is_leader && <span className="text-faint font-normal"> · leader</span>}</div>
                    {t.role_in_team && <div className="text-[11px] text-faint truncate">{t.role_in_team}</div>}</div></div></td>
                {cols.map(([h, f]) => <td key={h} className="px-2.5 py-3 text-right tnum whitespace-nowrap last:pr-5">{f(t)}</td>)}
              </tr>
            );
          })}</tbody>
        </table>
      </div>
    </Card>
  );
}

function ActivityBars({ daily }) {
  const max = Math.max(1, ...daily.map((d) => d.count));
  return (
    <div>
      <div className="flex items-end gap-[3px] h-24" role="img" aria-label="Activity per day over the last 8 weeks">
        {daily.map((d) => (
          <div key={d.date} className="flex-1 h-full flex items-end group relative">
            <div className="w-full rounded-t-[4px]" style={{ height: d.count ? `${Math.max(8, (d.count / max) * 100)}%` : '2px', background: d.count ? 'var(--series-1)' : 'var(--bg2)' }} />
            <span className="pointer-events-none absolute bottom-full left-1/2 -translate-x-1/2 mb-1 hidden group-hover:block whitespace-nowrap rounded-lg px-2 py-1 text-[11px] border border-c z-10"
              style={{ background: 'var(--surface-solid)' }}>{fmtDay(d.date)}: <b>{d.count}</b> {d.count === 1 ? 'action' : 'actions'}</span>
          </div>
        ))}
      </div>
      <div className="flex justify-between text-[10.5px] text-faint mt-1.5"><span>{fmtDay(daily[0].date)}</span><span>today</span></div>
    </div>
  );
}

function Event({ e }) {
  const [, icon, color] = TYPE[e.type];
  return (
    <div className="flex gap-3 py-3">
      <span className="icon-tile w-8 h-8 rounded-xl shrink-0" style={{ background: `color-mix(in srgb, ${color} 13%, transparent)`, color }}><Icon name={icon} size={15} /></span>
      <div className="min-w-0 flex-1">
        <div className="flex items-start gap-2">
          <div className="font-medium text-[13.5px] flex-1 min-w-0 break-words">{e.title}</div>
          <span className="text-[11px] text-faint tnum whitespace-nowrap pt-0.5">{e.at && e.at.length > 10 ? fmtTime(e.at) : ''}</span>
        </div>
        <div className="text-[12px] text-muted mt-0.5 flex items-center gap-1.5">
          {TONE[e.tone] && <span className="w-1.5 h-1.5 rounded-full inline-block" style={{ background: TONE[e.tone] }} />}{e.detail}
        </div>
        {e.files?.length > 0 && <div className="flex flex-wrap gap-1 mt-1.5">{e.files.map((f) => <code key={f} className="text-[10.5px] px-1.5 py-0.5 rounded-md border border-c surface-2">{f}</code>)}</div>}
        {e.note && <div className="text-[12px] mt-1.5 rounded-lg px-2.5 py-1.5 surface-2 border border-c"><b>Note: </b>{e.note}</div>}
      </div>
    </div>
  );
}

export default function WorkLog({ project }) {
  const [memberId, setMemberId] = useState(null);
  const [type, setType] = useState('all');
  const q = memberId ? `?member_id=${memberId}` : '';
  const { data, loading, error, reload } = useFetch(`/api/projects/${project.id}/worklog${q}`);
  useEffect(() => { setType('all'); }, [memberId]);

  const counts = useMemo(() => {
    const c = {}; (data?.events || []).forEach((e) => { c[e.type] = (c[e.type] || 0) + 1; }); return c;
  }, [data]);
  const groups = useMemo(() => {
    const out = [];
    (data?.events || []).filter((e) => type === 'all' || e.type === type).forEach((e) => {
      const day = (e.at || '').slice(0, 10);
      if (!out.length || out[out.length - 1].day !== day) out.push({ day, items: [] });
      out[out.length - 1].items.push(e);
    });
    return out;
  }, [data, type]);

  const s = data?.summary;
  const m = data?.member;
  const attendance = s && s.meetings_past ? Math.round((s.meetings_attended / s.meetings_past) * 100) : null;

  return (
    <div className="fade-in">
      <PageHeader eyebrow="Evaluation" title="Work log"
        subtitle={data?.can_see_all
          ? 'What each student actually did, with dates: tasks finished, Git commits, files, work messages, meetings, milestone submissions and viva results.'
          : 'Everything you did in this project, with dates. Your teacher sees the same log.'}
        actions={data && <Button variant="ghost" size="sm" icon="printer" onClick={() => window.print()}>Print</Button>} />
      {error && <Card><ErrorState message={error} onRetry={reload} /></Card>}
      {loading && !data && <div className="space-y-5"><Skeleton className="h-48" /><Skeleton className="h-80" /></div>}
      {data && (
        <>
          {data.can_see_all && data.team.length > 1 && <TeamTable team={data.team} selected={m?.id} onPick={setMemberId} />}
          {!m && <Card><Empty icon="users" title="No students yet" text="Students appear here once they join the team with the team code." /></Card>}
          {m && s && (
            <>
              <Card className="p-5 mb-5">
                <div className="flex flex-wrap items-center gap-4">
                  <Avatar name={m.name} size={48} />
                  <div className="min-w-0 flex-1">
                    <div className="font-display text-xl font-bold">{m.name}{m.is_leader && <span className="text-sm text-faint font-normal"> · team leader</span>}</div>
                    <div className="text-[13px] text-muted">{[m.role_in_team, m.email].filter(Boolean).join(' · ')}</div>
                    {m.skills?.length > 0 && <div className="flex flex-wrap gap-1 mt-1.5">{m.skills.map((k) => <span key={k} className="text-[11px] px-2 py-0.5 rounded-full border border-c">{k}</span>)}</div>}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {s.tasks_overdue > 0 && <Pill level="high" icon="alert">{s.tasks_overdue} overdue</Pill>}
                    {s.tasks_late > 0 && <Pill level="medium" icon="clock">{s.tasks_late} finished late</Pill>}
                    {s.last_active && <Pill level="info" icon="activity">Last active {fmtDay(s.last_active)}</Pill>}
                  </div>
                </div>
              </Card>
              <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4 mb-5 stagger">
                <Kpi label="Tasks done" value={s.tasks_done} icon="kanban" accent="cyan" hint={`of ${s.tasks_assigned} assigned`} />
                <Kpi label="Git commits" value={s.commits} icon="git" accent="blue" hint={`${s.lines} lines written`} />
                <Kpi label="Files uploaded" value={s.files} icon="file" accent="amber" hint={`${s.submissions} sent for milestones`} />
                <Kpi label="Work messages" value={s.work_messages} icon="chat" accent="violet" hint={`of ${s.messages} in chat`} />
                <Kpi label="Meetings attended" value={attendance} suffix={attendance == null ? '' : '%'} icon="meeting" accent="emerald" hint={s.meetings_past ? `${s.meetings_attended} of ${s.meetings_past}` : 'no meetings yet'} />
                <Kpi label="Viva score" value={s.viva ? s.viva.score : null} icon="mic" accent="cyan"
                  hint={s.viva ? (s.viva.mode === 'official' ? 'official viva' : 'practice viva') : ('vivas' in s ? 'no finished viva yet' : 'private to the student')} />
              </div>
              <div className="grid xl:grid-cols-[1fr_340px] gap-5 items-start">
                <Card>
                  <CardHeader icon="list" title="Timeline" subtitle={`${data.events.length} recorded actions, newest first`} />
                  <div className="px-5 pt-4 overflow-x-auto">
                    <Segmented size="sm" value={type} onChange={setType}
                      options={[['all', `All ${data.events.length}`], ...Object.keys(TYPE).filter((k) => counts[k]).map((k) => [k, `${TYPE[k][0]} ${counts[k]}`])]} />
                  </div>
                  <div className="px-5 pb-4">
                    {!groups.length && <Empty icon="list" title="Nothing recorded yet" text="Tasks, commits, files, chat and meetings will show up here as the student works." />}
                    {groups.map((g) => (
                      <div key={g.day} className="mt-4">
                        <div className="text-[11px] font-bold uppercase tracking-wider text-faint sticky top-0 py-1" style={{ background: 'var(--surface-solid)' }}>{g.day ? fmtDay(g.day) : 'No date'}</div>
                        <div className="divide-y divide-[var(--border)]">{g.items.map((e, i) => <Event key={i} e={e} />)}</div>
                      </div>
                    ))}
                  </div>
                </Card>
                <div className="space-y-5">
                  <Card className="p-5">
                    <div className="font-display font-bold text-[15px]">Activity, last 8 weeks</div>
                    <div className="text-[12px] text-muted mb-4">{s.active_days} active day{s.active_days === 1 ? '' : 's'} in total</div>
                    <ActivityBars daily={data.daily} />
                  </Card>
                  <Card className="p-5 text-[12.5px] text-muted leading-relaxed">
                    <div className="font-display font-bold text-[15px] text-[var(--text)] mb-1.5 flex items-center gap-2"><Icon name="shield" size={15} />Where this comes from</div>
                    Tasks come from the task board, commits from the Git log (matched to students on the Contribution page), files and submissions from uploads, and meetings from the attendance list. Only work-related chat messages are listed. Viva results are shown only to the teacher and the student.
                  </Card>
                </div>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
