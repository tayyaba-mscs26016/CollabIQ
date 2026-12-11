import { useState } from 'react';
import Icon from '../components/icons.jsx';
import { FORECAST } from '../components/ForecastCard.jsx';
import { Button, Card, ErrorState, PageHeader, Pill, Skeleton, fmtDay } from '../components/ui.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';

const PERIODS = [[7, 'Last 7 days'], [14, 'Last 14 days'], [30, 'Last 30 days']];

function Section({ title, children }) {
  return (
    <section className="mt-6 break-inside-avoid">
      <h3 className="font-display font-semibold text-[15px] mb-2">{title}</h3>
      {children}
    </section>
  );
}

export default function Report({ project }) {
  const { user } = useApp();
  const [days, setDays] = useState(7);
  const r = useFetch(`/api/projects/${project.id}/report?days=${days}`);
  const d = r.data;
  const [fl, ft] = FORECAST[d?.forecast?.status] || ['—', 'info'];
  return (
    <>
      <PageHeader eyebrow="Generative AI · supervisor report" title="Progress report"
        subtitle="What the team did in the chosen period, per student, with risks and next steps. Print it or save it as PDF."
        actions={(
          <div className="flex gap-2 no-print">
            <select className="select !h-10 !w-auto" value={days} onChange={(e) => setDays(+e.target.value)} aria-label="Period">
              {PERIODS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
            <Button variant="ghost" icon="refresh" onClick={() => r.reload(true)}>Regenerate</Button>
            <Button icon="printer" onClick={() => window.print()} disabled={!d}>Print / PDF</Button>
          </div>
        )} />
      {r.error && <ErrorState message={r.error} onRetry={r.reload} />}
      {!d && !r.error && <Card className="p-6 space-y-3"><Skeleton className="h-6 w-1/2" /><Skeleton className="h-24" /><Skeleton className="h-40" /></Card>}
      {d && (
        <Card className="p-6 md:p-8 print-area">
          <div className="flex flex-wrap items-start justify-between gap-4 pb-5 border-b border-c">
            <div>
              <div className="text-[11px] font-bold uppercase tracking-[.14em] text-faint">CollabIQ · Progress report</div>
              <h2 className="font-display font-bold text-2xl mt-1">{d.project.title}</h2>
              <div className="text-sm text-muted mt-1">{d.project.course ? `${d.project.course} · ` : ''}{fmtDay(d.period.from)} – {fmtDay(d.period.to)}</div>
            </div>
            <div className="text-right text-xs text-muted">
              <div>Prepared for {user.full_name}</div>
              <div>Deadline {fmtDay(d.project.deadline)}</div>
              <div className="mt-1.5"><Pill level={ft}>{fl}</Pill></div>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 mt-5">
            {[['Tasks finished', d.totals.tasks_done], ['Commits', d.totals.commits], ['Lines of code', d.totals.lines], ['Files uploaded', d.totals.files], ['Work messages', d.totals.work_messages]].map(([k, v]) => (
              <div key={k} className="rounded-xl surface-2 border border-c px-3 py-2.5"><div className="text-[11px] text-faint">{k}</div><div className="font-display font-semibold text-xl tnum">{v}</div></div>
            ))}
          </div>

          <Section title="Summary">
            <p className="text-sm leading-relaxed">{d.narrative.summary}</p>
            {d.narrative.recommendations?.length > 0 && (
              <ul className="mt-3 space-y-1.5 text-sm">{d.narrative.recommendations.map((x) => <li key={x} className="flex gap-2"><Icon name="right" size={15} className="mt-0.5 shrink-0" style={{ color: 'var(--c-cyan)' }} />{x}</li>)}</ul>
            )}
            <div className="text-[11px] text-faint mt-2">{d.narrative.method === 'gemini' ? 'Written by Gemini from the facts below.' : 'Written by the built-in AI from the facts below.'}{d.narrative.note ? ` ${d.narrative.note}` : ''}</div>
          </Section>

          <Section title="Per student">
            <div className="overflow-x-auto scroll-thin">
              <table className="grid-t">
                <thead><tr><th>Student</th><th>Tasks done</th><th>Commits</th><th>Files</th><th>Work msgs</th><th>Finished in this period</th></tr></thead>
                <tbody>
                  {d.people.map((p) => (
                    <tr key={p.member_id}>
                      <td className="font-medium whitespace-nowrap">{p.name}{p.quiet && <span className="ml-2"><Pill level="medium">no activity</Pill></span>}</td>
                      <td className="tnum">{p.tasks_done}{p.tasks_done ? <span className="text-faint text-xs"> ({p.on_time} on time)</span> : ''}</td>
                      <td className="tnum">{p.commits}{p.lines ? <span className="text-faint text-xs"> · {p.lines} ln</span> : ''}</td>
                      <td className="tnum">{p.files}</td>
                      <td className="tnum">{p.work_messages}</td>
                      <td className="text-xs text-muted">{p.done_titles.join(', ') || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>

          <div className="grid md:grid-cols-2 gap-x-8">
            <Section title={`Overdue (${d.overdue.length})`}>
              {d.overdue.length ? <ul className="text-sm space-y-1">{d.overdue.map((t) => <li key={t.title}><b>{t.title}</b> <span className="text-muted">· {t.who} · due {fmtDay(t.due_date)}</span></li>)}</ul> : <p className="text-sm text-muted">Nothing overdue.</p>}
            </Section>
            <Section title={`Due in the next 7 days (${d.upcoming.length})`}>
              {d.upcoming.length ? <ul className="text-sm space-y-1">{d.upcoming.map((t) => <li key={t.title}><b>{t.title}</b> <span className="text-muted">· {t.who} · {fmtDay(t.due_date)}</span></li>)}</ul> : <p className="text-sm text-muted">No deadlines this week.</p>}
              {d.next_milestone && <p className="text-sm mt-2">Next milestone: <b>{d.next_milestone.title}</b> on {fmtDay(d.next_milestone.due_date)}</p>}
            </Section>
          </div>

          <Section title="Deadline forecast">
            <p className="text-sm">{d.forecast.headline}</p>
            {d.forecast.advice?.length > 0 && <ul className="text-sm text-muted mt-1.5 list-disc pl-5">{d.forecast.advice.map((a) => <li key={a}>{a}</li>)}</ul>}
          </Section>

          <Section title="Contribution signals (whole project)">
            <p className="text-sm text-muted mb-1.5">Team balance: {d.balance} (Gini {d.gini}). Signals start a conversation - they are not accusations.</p>
            {d.flags.length ? <ul className="text-sm space-y-1">{d.flags.map((f, i) => <li key={i}><b>{f.name}:</b> {f.text}</li>)}</ul> : <p className="text-sm text-muted">No warning signs.</p>}
          </Section>
        </Card>
      )}
    </>
  );
}
