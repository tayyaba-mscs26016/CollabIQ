import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, CardHeader, DemoTag, Empty, ErrorState, Kpi, PageHeader, Pill, Skeleton, fmtDay } from '../components/ui.jsx';
import { useFetch } from '../context/AppContext.jsx';
import { go } from '../lib/route.js';
import { crossTone, levelTone } from '../lib/members.js';
import { FORECAST } from '../components/ForecastCard.jsx';

export default function Supervisor() {
  const ov = useFetch('/api/teacher/overview');
  const d = ov.data;
  const students = d?.flatMap((p) => p.students) || [];
  return (
    <>
      <PageHeader eyebrow="Supervisor" title="All my teams" subtitle="Every student’s recorded contribution, warning signs and viva result in one place." />
      {ov.error && <Card><ErrorState message={ov.error} onRetry={ov.reload} /></Card>}
      {!d && !ov.error && <Skeleton className="h-80" />}
      {d?.length === 0 && <Card><Empty icon="cap" title="No teams yet" text="Ask each team for their teacher code (shown on their Team page) and use “Join with code” on My projects." action={<Button onClick={() => go('/')}>Go to My projects</Button>} /></Card>}
      {d?.length > 0 && (
        <>
          <div className="grid grid-cols-2 xl:grid-cols-4 gap-4 stagger">
            <Kpi label="Teams" value={d.length} icon="layers" hint={`${students.length} students`} />
            <Kpi label="Students needing attention" value={d.reduce((a, p) => a + p.alerts, 0)} icon="alert" accent="amber" hint={`${d.reduce((a, p) => a + (p.predicted_at_risk || 0), 0)} predicted at high risk (ML)`} />
            <Kpi label="Official vivas done" value={d.reduce((a, p) => a + p.vivas_done, 0)} icon="mic" accent="violet" hint={`of ${students.length} students`} />
            <Kpi label="Teams at risk of missing the deadline" value={d.filter((p) => ['late', 'at_risk', 'stalled', 'overdue'].includes(p.forecast?.status)).length} icon="trend" accent="blue" hint={`${d.reduce((a, p) => a + p.pending_reviews, 0)} submission(s) waiting for marks`} />
          </div>
          <div className="space-y-4 mt-4">
            {d.map((p) => (
              <Card key={p.id}>
                <CardHeader title={p.title} subtitle={`${p.course || 'Team project'} · deadline ${fmtDay(p.deadline)} · ${p.balance} team (Gini ${p.gini})`} icon="users"
                  action={<div className="flex gap-2 items-center">{p.is_demo ? <DemoTag>Demo</DemoTag> : null}{p.pending_reviews > 0 && <Pill level="medium">{p.pending_reviews} to review</Pill>}
                    <Button size="sm" variant="ghost" icon="printer" onClick={() => go(`/p/${p.id}/report`)}>Report</Button><Button size="sm" variant="ghost" icon="brain" onClick={() => go(`/p/${p.id}/predictions`)}>Predictions</Button><Button size="sm" onClick={() => go(`/p/${p.id}/grading`)}>Grade</Button></div>} />
                <div className="mx-5 mt-4 grid md:grid-cols-2 gap-3">
                  <button className="text-left rounded-xl surface-2 border border-c px-4 py-3 row-hover" onClick={() => go(`/p/${p.id}/overview`)}>
                    <div className="flex items-center gap-2 text-xs text-faint"><Icon name="trend" size={13} />Deadline forecast <Pill level={(FORECAST[p.forecast?.status] || [])[1] || 'info'}>{(FORECAST[p.forecast?.status] || ['—'])[0]}</Pill>
                      {p.forecast?.on_time_probability != null && <span className="ml-auto tnum font-semibold text-[var(--text)]">{Math.round(p.forecast.on_time_probability * 100)}% on time</span>}</div>
                    <div className="text-xs text-muted mt-1 line-clamp-2">{p.forecast?.headline}</div>
                  </button>
                  <button className="text-left rounded-xl surface-2 border border-c px-4 py-3 row-hover" onClick={() => go(`/p/${p.id}/originality`)}>
                    <div className="flex items-center gap-2 text-xs text-faint"><Icon name="shield" size={13} />Originality
                      {p.copy_matches > 0 ? <Pill level="high">{p.copy_matches} matching passage(s)</Pill> : <Pill level="good">no overlap</Pill>}
                      <span className="ml-auto tnum font-semibold text-[var(--text)]">{p.originality != null ? `${Math.round(p.originality)}% original` : 'no documents'}</span></div>
                    <div className="text-xs text-muted mt-1">Compared with every other team’s documents on this server.</div>
                  </button>
                </div>
                <div className="overflow-x-auto scroll-thin p-2">
                  <table className="grid-t">
                    <thead><tr><th>Student</th><th>Fair-share</th><th>Level</th><th>Warning signs</th><th>Official viva</th><th>Cross-check</th><th>Predicted</th><th /></tr></thead>
                    <tbody>
                      {p.students.map((s) => (
                        <tr key={s.member_id} className="row-hover">
                          <td><div className="flex items-center gap-2"><Avatar name={s.name} size={28} /><span className="font-medium whitespace-nowrap">{s.name}</span></div></td>
                          <td className="font-display font-semibold tnum">{s.fair_share_index.toFixed(2)}</td>
                          <td><Pill level={levelTone(s.level)}>{s.level}</Pill></td>
                          <td className="text-xs text-muted max-w-[280px]">{s.flags.filter((f) => f.level !== 'info').map((f) => f.text).join(' · ') || '—'}</td>
                          <td className="tnum">{s.official_viva != null ? `${Math.round(s.official_viva)}%` : <span className="text-faint text-xs">not yet</span>}</td>
                          <td><Pill level={crossTone(s.cross_check)} title={s.cross_check.text}>{s.cross_check.label}</Pill></td>
                          <td>{s.predicted_grade != null ? <button className="flex items-center gap-2 whitespace-nowrap" onClick={() => go(`/p/${p.id}/predictions`)} title="Machine-learning estimate - open for the reasons">
                            <span className="tnum font-semibold">{Math.round(s.predicted_grade)}%</span>
                            <Pill level={s.risk_level === 'low' ? 'good' : s.risk_level}>{s.risk_level === 'low' ? 'on track' : s.risk_level === 'high' ? 'high risk' : 'watch'}</Pill></button> : '—'}</td>
                          <td><button className="text-xs font-semibold flex items-center gap-1 whitespace-nowrap" style={{ color: 'var(--accent)' }} onClick={() => go(`/p/${p.id}/viva`)}><Icon name="mic" size={13} />Viva</button></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            ))}
          </div>
        </>
      )}
    </>
  );
}
