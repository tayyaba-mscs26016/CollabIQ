import { useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, CardHeader, Empty, ErrorState, Kpi, PageHeader, Pill, ScoreBar, Skeleton, fmtDate } from '../components/ui.jsx';
import { Legend, LineChart, Quadrant, ShareBar } from '../charts/charts.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';
import { colorOf, crossTone, levelTone } from '../lib/members.js';

const DIMS = [['delivery', 'Task delivery', 'Tasks finished (on time counts more)'], ['code', 'Code', 'Cleaned, capped, log-scaled Git effort'],
  ['documents', 'Documents', 'Reports, slides and files uploaded'], ['collaboration', 'Collaboration', 'Work messages and starting discussions'],
  ['consistency', 'Consistency', 'Active weeks, not last-minute bursts']];

function MemberCard({ m, project, weights }) {
  return (
    <Card className="p-5">
      <div className="flex items-start gap-3">
        <Avatar name={m.name} size={40} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap"><span className="font-semibold">{m.name}</span><Pill level={levelTone(m.level)}>{m.level}</Pill></div>
          <div className="text-xs text-muted mt-0.5">{m.summary}</div>
        </div>
        <div className="text-right">
          <div className="font-display text-2xl font-semibold tnum" style={{ color: colorOf(project, m.member_id) }}>{m.fair_share_index.toFixed(2)}</div>
          <div className="text-[10.5px] text-faint">fair-share · {(m.contribution_share * 100).toFixed(0)}% of work</div>
        </div>
      </div>
      <div className="mt-4 space-y-2.5">
        {DIMS.map(([k, label, tip]) => {
          const v = m.indices[k];
          return (
            <div key={k} title={tip} className={weights[k] ? '' : 'opacity-40'}>
              <div className="flex justify-between text-xs mb-1"><span className="text-muted">{label} <span className="text-faint">· weight {Math.round((weights[k] || 0) * 100)}%</span></span><span className="tnum font-semibold">{v == null ? 'no data' : `${v.toFixed(2)}×`}</span></div>
              <ScoreBar value={v ?? 0} max={2} color={colorOf(project, m.member_id)} />
            </div>
          );
        })}
      </div>
      <div className="grid grid-cols-4 gap-2 mt-4 text-center">
        {[[`${m.tasks.done || 0}`, 'tasks done', m.tasks.late || m.tasks.overdue ? `${m.tasks.late || 0} late · ${m.tasks.overdue || 0} overdue` : 'all on time'],
          [`${m.code.commits || 0}`, 'commits', `${Math.round(m.code.lines || 0).toLocaleString()} lines`],
          [`${m.files.files || 0}`, 'files', `${(m.files.words || 0).toLocaleString()} words`],
          [`${m.chat.work || 0}`, 'work msgs', `of ${m.chat.messages || 0} messages`]].map(([v, l, s]) => (
          <div key={l} className="rounded-xl surface-2 border border-c py-2 px-1"><div className="font-display font-semibold tnum">{v}</div><div className="text-[10.5px] text-muted">{l}</div><div className="text-[10px] text-faint truncate">{s}</div></div>
        ))}
      </div>
      {(m.areas.length > 0 || m.focus_terms.length > 0) && (
        <div className="mt-4">
          <div className="text-[11px] font-semibold text-faint uppercase tracking-wider mb-1.5">Worked on</div>
          <div className="flex flex-wrap gap-1.5">
            {m.areas.map((a) => <span key={a.area} className="chip">{a.area} · {Math.round(a.share * 100)}%</span>)}
            {m.focus_terms.slice(0, 6).map((t) => <span key={t} className="chip" style={{ color: 'var(--c-cyan)' }}>{t}</span>)}
          </div>
        </div>
      )}
      {(m.flags.length > 0 || m.cross_check) && (
        <div className="mt-4 space-y-1.5">
          {m.flags.map((f) => <div key={f.code} className="text-xs flex items-start gap-2"><Icon name={f.level === 'info' ? 'flag' : 'alert'} size={13} style={{ color: f.level === 'high' ? 'var(--danger)' : f.level === 'medium' ? 'var(--s-comm)' : 'var(--c-blue)', marginTop: 1 }} />{f.text}</div>)}
          {m.cross_check && (
            <div className="text-xs flex items-start gap-2 pt-1"><Icon name="mic" size={13} style={{ marginTop: 1 }} /><span><Pill level={crossTone(m.cross_check)}>{m.cross_check.label}</Pill>{m.viva_understanding != null && <span className="text-muted"> viva {Math.round(m.viva_understanding)}%</span>}</span></div>
          )}
        </div>
      )}
    </Card>
  );
}

export default function Contribution({ project }) {
  const { user } = useApp();
  const [fresh, setFresh] = useState(0);
  const an = useFetch(`/api/projects/${project.id}/analysis${fresh ? '?fresh=true' : ''}`, [fresh]);
  const a = an.data;
  const order = (list) => list.slice().sort((x, y) => project.members.findIndex((m) => m.id === x.member_id) - project.members.findIndex((m) => m.id === y.member_id));
  const shown = a ? order(a.members).slice(0, 4) : [];
  const timeline = a?.timeline.map((w) => ({ week: w.week, ...Object.fromEntries(shown.map((m) => [`m${m.member_id}`, w[String(m.member_id)] || 0])) })) || [];
  const empty = a && !a.team.totals.messages && !a.team.totals.tasks && !a.team.totals.commits && !a.team.totals.files;
  const withViva = (a?.members || []).filter((m) => m.viva_understanding != null);

  return (
    <>
      <PageHeader eyebrow="Data science · contribution analytics" title="Who did what"
        subtitle="Every member’s share of the recorded work, from four evidence sources. 1.0 means exactly an equal share. Use it to start a conversation, not to blame anyone."
        actions={<Button variant="ghost" icon="refresh" loading={an.loading && !!a} onClick={() => setFresh((f) => f + 1)}>Re-analyse now</Button>} />
      {an.error && <Card><ErrorState message={an.error} onRetry={an.reload} /></Card>}
      {!a && !an.error && <div className="grid grid-cols-2 xl:grid-cols-4 gap-4"><Skeleton className="h-28" /><Skeleton className="h-28" /><Skeleton className="h-28" /><Skeleton className="h-28" /><Skeleton className="h-72 col-span-2 xl:col-span-4" /></div>}
      {empty && <Card><Empty icon="chart" title="Nothing to analyse yet" text="Use Team Chat, the Task Board, upload files and import Git history. The analysis builds itself from that activity." /></Card>}
      {a && !empty && (
        <>
          <div className="grid grid-cols-2 xl:grid-cols-4 gap-4 stagger">
            <Kpi label="Team balance (Gini)" value={a.team.gini} decimals={2} icon="users" accent="violet" hint={`${a.team.balance} · 0 = equal`} />
            <Kpi label="Tasks done" value={a.team.totals.tasks_done} icon="kanban" hint={`of ${a.team.totals.tasks} tasks`} />
            <Kpi label="Commits analysed" value={a.team.totals.commits} icon="git" accent="blue" hint={a.git?.unmatched?.length ? `${a.git.unmatched.length} Git author(s) not matched` : 'All authors matched'} />
            <Kpi label="Work messages" value={a.team.totals.work_messages} icon="chat" accent="emerald" hint={`of ${a.team.totals.messages} chat messages`} />
          </div>
          <div className="grid xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] gap-4 mt-4">
            <Card>
              <CardHeader title="Weekly activity" subtitle="Weighted events per week (commit 2, task done 3, file 2, work message 1)" icon="trend" />
              <div className="px-5 pb-5 pt-3">
                <LineChart data={timeline} x="week" fmtX={(v) => fmtDate(v)} series={shown.map((m) => ({ key: `m${m.member_id}`, label: m.name }))} height={250} />
                <div className="mt-2"><Legend items={shown.map((m) => ({ label: m.name, color: colorOf(project, m.member_id) }))} /></div>
                {a.members.length > 4 && <p className="text-[11px] text-faint mt-2">Showing the first 4 members; every member has a card below.</p>}
              </div>
            </Card>
            <Card>
              <CardHeader title="Share of the work" icon="chart" subtitle={`Window ${a.window.start} → ${a.window.end} · ${a.window.weeks} weeks`} />
              <div className="p-5">
                <ShareBar items={order(a.members).map((m) => ({ label: m.name.split(' ')[0], value: m.contribution_share, color: colorOf(project, m.member_id) }))} />
                <div className="mt-5 text-xs text-muted leading-relaxed space-y-2">
                  <p><b>How it is calculated.</b> For each dimension a member’s share is compared with an equal share (1.0×), capped at 2×. Dimensions are weighted ({Object.entries(a.weights).map(([k, w]) => `${k} ${Math.round(w * 100)}%`).join(', ')}) and combined; the Gini coefficient measures how unequal the team is.</p>
                  <p className="text-faint">{a.method}</p>
                </div>
              </div>
            </Card>
          </div>
          {user.role === 'teacher' && (
            <Card className="mt-4">
              <CardHeader title="Integrity cross-check" subtitle="Recorded contribution vs. official-viva understanding. Students who did lots of work but cannot explain it (or the opposite) deserve a closer look." icon="shield" />
              <div className="p-5">{withViva.length ? <Quadrant points={order(withViva).map((m) => ({ label: m.name, x: m.fair_share_index, y: m.viva_understanding, color: colorOf(project, m.member_id) }))} /> : <p className="text-sm text-muted">No vivas yet - run an official viva from the Viva Room.</p>}</div>
            </Card>
          )}
          <div className="grid md:grid-cols-2 gap-4 mt-4 stagger">{order(a.members).map((m) => <MemberCard key={m.member_id} m={m} project={project} weights={a.weights} />)}</div>
        </>
      )}
    </>
  );
}
