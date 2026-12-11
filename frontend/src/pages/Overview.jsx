import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, CardHeader, Empty, Kpi, Pill, ScoreBar, Skeleton, fmtDay } from '../components/ui.jsx';
import { ShareBar } from '../charts/charts.jsx';
import ForecastCard from '../components/ForecastCard.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';
import { go } from '../lib/route.js';
import { colorOf, levelTone } from '../lib/members.js';

export default function Overview({ project }) {
  const { user } = useApp();
  const pid = project.id;
  const an = useFetch(`/api/projects/${pid}/analysis`);
  const tasks = useFetch(`/api/projects/${pid}/tasks`);
  const ms = useFetch(`/api/projects/${pid}/milestones`);
  const a = an.data;
  const today = new Date().toISOString().slice(0, 10);
  const open = (tasks.data || []).filter((t) => t.status !== 'done');
  const overdue = open.filter((t) => t.overdue);
  const mine = open.filter((t) => t.assignee_id === project.my_member_id);
  const next = (ms.data || []).find((m) => m.due_date && m.due_date >= today);
  const days = project.deadline ? Math.ceil((new Date(`${project.deadline}T23:59:59`) - Date.now()) / 864e5) : null;
  const seeAll = project.is_teacher || project.is_leader;
  const alerts = (a?.members || []).filter((m) => seeAll || m.member_id === project.my_member_id).flatMap((m) => m.flags.filter((f) => f.level !== 'info').map((f) => ({ ...f, name: m.name, id: m.member_id })));

  const pct = project.counts.tasks ? Math.round((project.counts.tasks_done / project.counts.tasks) * 100) : 0;
  const R = 46, C = 2 * Math.PI * R;
  const meet = useFetch(`/api/projects/${pid}/meetings`);
  const pred = useFetch(`/api/projects/${pid}/predictions`);
  const nextMeet = (meet.data?.meetings || []).filter((m) => m.status === 'upcoming').sort((x, y) => x.held_at.localeCompare(y.held_at))[0];
  const me = pred.data?.students?.find((s) => s.member_id === project.my_member_id);

  return (
    <>
      <section className="hero p-7 md:p-8 mb-6 fade-in">
        <div className="relative z-[1] flex flex-col lg:flex-row lg:items-center gap-7">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="chip !py-1 text-[11px] font-bold uppercase tracking-wider">{project.course || 'Team project'}</span>
              {project.is_demo ? <span className="chip !py-1 text-[11px]">Demo · fictional data</span> : null}
            </div>
            <h1 className="font-display text-[30px] md:text-[34px] font-extrabold leading-tight mt-3 tracking-tight">{project.title}</h1>
            {project.description && <p className="hero-muted mt-2 max-w-2xl text-[15px] leading-relaxed line-clamp-2">{project.description}</p>}
            <div className="flex flex-wrap gap-2.5 mt-5">
              <Button icon="chat" onClick={() => go(`/p/${pid}/chat`)}>Open team chat</Button>
              {project.my_member_id && <Button variant="ghost" icon="mic" onClick={() => go(`/p/${pid}/viva`)}>Practice my viva</Button>}
              <Button variant="ghost" icon="calendar" onClick={() => go(`/p/${pid}/timeline`)}>Timeline</Button>
            </div>
          </div>
          <div className="flex items-center gap-6 shrink-0">
            <div className="relative w-[120px] h-[120px]" aria-label={`${pct}% of tasks done`}>
              <svg viewBox="0 0 120 120" className="w-full h-full -rotate-90">
                <circle cx="60" cy="60" r={R} fill="none" stroke="rgba(255,255,255,.22)" strokeWidth="10" />
                <circle cx="60" cy="60" r={R} fill="none" stroke="#fff" strokeWidth="10" strokeLinecap="round" strokeDasharray={C} strokeDashoffset={C * (1 - pct / 100)} style={{ transition: 'stroke-dashoffset 1s ease' }} />
              </svg>
              <div className="absolute inset-0 grid place-items-center text-center"><div><div className="font-display text-[28px] font-extrabold tnum leading-none">{pct}%</div><div className="hero-muted text-[11px] mt-1">tasks done</div></div></div>
            </div>
            <div className="space-y-3">
              <div><div className="font-display text-[28px] font-extrabold tnum leading-none">{days == null ? '—' : days < 0 ? 'Past' : days}</div><div className="hero-muted text-xs mt-1">{days == null ? 'no deadline set' : days < 0 ? 'deadline passed' : `days to ${fmtDay(project.deadline)}`}</div></div>
              <div><div className="font-display text-[28px] font-extrabold tnum leading-none">{project.members.length}</div><div className="hero-muted text-xs mt-1">team members</div></div>
            </div>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4 stagger">
        <Kpi label="Tasks completed" value={project.counts.tasks ? (project.counts.tasks_done / project.counts.tasks) * 100 : null} suffix="%" icon="kanban" hint={`${project.counts.tasks_done} of ${project.counts.tasks} tasks`} />
        <Kpi label="Overdue tasks" value={tasks.data ? overdue.length : null} icon="alert" accent="amber" hint={overdue.length ? 'Need attention' : 'All on track'} />
        <Kpi label="Team balance (Gini)" value={a ? a.team.gini : null} decimals={2} icon="users" accent="violet" hint={a ? `${a.team.balance} · 0 = perfectly equal` : ''} />
        <Kpi label="Chat messages" value={project.counts.messages} icon="chat" accent="blue" hint="in Team Chat" />
      </div>

      <div className="grid xl:grid-cols-3 gap-4 mt-4">
        <div className="xl:col-span-2 space-y-4">
        <Card>
          <CardHeader title="Who is doing what" subtitle="Fair-share index from chat, tasks, Git commits and documents (1.0 = an equal share)" icon="chart"
            action={<Button size="sm" variant="ghost" onClick={() => go(`/p/${pid}/contribution`)}>Details</Button>} />
          <div className="p-5">
            {!a ? <Skeleton className="h-48" /> : !a.team.totals.messages && !a.team.totals.tasks && !a.team.totals.commits ? (
              <Empty icon="chart" title="No activity yet" text="Chat in Team Chat, add tasks, upload files or import Git history - the analysis updates automatically." />
            ) : (
              <>
                <ShareBar items={a.members.slice().sort((x, y) => project.members.findIndex((m) => m.id === x.member_id) - project.members.findIndex((m) => m.id === y.member_id))
                  .map((m) => ({ label: m.name, value: m.contribution_share, color: colorOf(project, m.member_id) }))} />
                <div className="mt-5 divide-c">
                  {a.members.map((m) => (
                    <div key={m.member_id} className="py-3 flex items-center gap-3">
                      <Avatar name={m.name} size={34} />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2 flex-wrap"><span className="font-semibold text-sm">{m.name}</span><Pill level={levelTone(m.level)}>{m.level}</Pill></div>
                        <div className="text-xs text-muted mt-0.5 truncate">{m.summary}</div>
                      </div>
                      <div className="w-32 hidden sm:block"><ScoreBar value={m.fair_share_index} max={1.5} color={colorOf(project, m.member_id)} /></div>
                      <span className="font-display font-semibold tnum w-12 text-right">{m.fair_share_index.toFixed(2)}</span>
                    </div>
                  ))}
                </div>
              </>
            )}
          </div>
        </Card>
        <ForecastCard project={project} />
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader title={project.my_member_id ? 'My open tasks' : 'Open tasks'} icon="kanban" action={<Button size="sm" variant="ghost" onClick={() => go(`/p/${pid}/tasks`)}>Board</Button>} />
            <div className="p-5 pt-3 space-y-2">
              {!tasks.data ? <Skeleton className="h-24" /> : (project.my_member_id ? mine : open).slice(0, 5).map((t) => (
                <div key={t.id} className="flex items-start gap-2.5 text-sm">
                  <span className="mt-1.5 w-2 h-2 rounded-full shrink-0" style={{ background: t.overdue ? 'var(--danger)' : t.status === 'doing' ? 'var(--c-blue)' : 'var(--faint)' }} />
                  <span className="flex-1 min-w-0"><span className="block truncate">{t.title}</span><span className="text-xs text-faint">{t.assignee_name || 'Unassigned'} · {t.due_date ? `due ${fmtDay(t.due_date)}` : 'no date'}</span></span>
                  {t.overdue && <Pill level="high">Overdue</Pill>}
                </div>
              ))}
              {tasks.data && !(project.my_member_id ? mine : open).length && <p className="text-sm text-muted">Nothing open. 🎉</p>}
            </div>
          </Card>
          <Card>
            <CardHeader title="Up next" icon="calendar" action={<Button size="sm" variant="ghost" onClick={() => go(`/p/${pid}/timeline`)}>Calendar</Button>} />
            <div className="p-5 pt-3 space-y-3">
              {[nextMeet && { icon: 'meeting', tone: 'var(--series-2)', title: nextMeet.title, sub: `Meeting · ${new Date(nextMeet.held_at).toLocaleString([], { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}`, to: 'meetings' },
                next && { icon: 'flag', tone: 'var(--series-4)', title: next.title, sub: `Milestone · due ${fmtDay(next.due_date)} · ${next.submissions.length} submission(s)`, to: 'milestones' }]
                .filter(Boolean).map((it) => (
                  <button key={it.to} onClick={() => go(`/p/${pid}/${it.to}`)} className="w-full flex items-center gap-3 text-left rounded-xl p-2 -m-2 hover:bg-[var(--bg2)] transition-colors">
                    <span className="icon-tile w-10 h-10" style={{ background: `color-mix(in srgb, ${it.tone} 14%, transparent)`, color: it.tone }}><Icon name={it.icon} size={18} /></span>
                    <span className="min-w-0"><span className="block font-semibold text-sm truncate">{it.title}</span><span className="block text-xs text-muted truncate">{it.sub}</span></span>
                  </button>
                ))}
              {!nextMeet && !next && <p className="text-sm text-muted">No upcoming meetings or milestones.</p>}
            </div>
          </Card>
          {pred.data && (project.is_teacher ? pred.data.team : me) && (
            <Card className="overflow-hidden">
              <CardHeader title={project.is_teacher ? 'Risk prediction' : 'My predicted grade'} subtitle="Machine-learning early warning" icon="brain"
                action={<Button size="sm" variant="ghost" onClick={() => go(`/p/${pid}/predictions`)}>Why?</Button>} />
              <div className="p-5 pt-2">
                {project.is_teacher ? (
                  <div className="space-y-2.5">
                    {pred.data.students.slice().sort((x, y) => y.risk_probability - x.risk_probability).map((s) => (
                      <div key={s.member_id} className="flex items-center gap-2.5 text-sm">
                        <Avatar name={s.name} size={26} /><span className="flex-1 truncate">{s.name}</span>
                        <span className="tnum font-semibold">{Math.round(s.predicted_grade)}%</span>
                        <Pill level={s.risk_level === 'low' ? 'good' : s.risk_level}>{s.risk_level === 'low' ? 'On track' : s.risk_level === 'high' ? 'High risk' : 'Watch'}</Pill>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="flex items-end gap-3">
                    <div className="font-display text-[40px] font-extrabold tnum leading-none" style={{ color: 'var(--accent)' }}>{Math.round(me.predicted_grade)}%</div>
                    <div className="pb-1 text-xs text-muted">likely {me.range[0]}–{me.range[1]}%<br />{me.advice}</div>
                  </div>
                )}
              </div>
            </Card>
          )}
          <Card>
            <CardHeader title="Attention" subtitle={seeAll ? "Patterns worth a conversation - not accusations" : "Things to improve in your own work"} icon="alert" />
            <div className="p-5 pt-3 space-y-2.5">
              {!a ? <Skeleton className="h-16" /> : alerts.length === 0 ? <p className="text-sm text-muted">No warning signs right now.</p> : alerts.slice(0, 5).map((f, i) => (
                <div key={i} className="flex items-start gap-2.5 text-sm"><Icon name="alert" size={15} style={{ color: f.level === 'high' ? 'var(--danger)' : 'var(--s-comm)', marginTop: 2 }} /><span><b>{f.name.split(' ')[0]}</b>: {f.text}</span></div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </>
  );
}
