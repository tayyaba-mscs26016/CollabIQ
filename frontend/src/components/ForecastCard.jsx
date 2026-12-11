import { LineChart, Legend, SERIES } from '../charts/charts.jsx';
import { useFetch } from '../context/AppContext.jsx';
import { Card, CardHeader, ErrorState, Pill, Skeleton, fmtDay } from './ui.jsx';

export const FORECAST = {
  on_track: ['On track', 'good'], at_risk: ['At risk', 'medium'], late: ['Likely late', 'high'], overdue: ['Overdue', 'high'],
  stalled: ['Stalled', 'high'], done: ['All done', 'good'], no_deadline: ['No deadline', 'info'], no_data: ['No tasks yet', 'info'],
};

export default function ForecastCard({ project, compact = false }) {
  const f = useFetch(`/api/projects/${project.id}/forecast`);
  const d = f.data;
  const [label, tone] = FORECAST[d?.status] || ['…', 'info'];
  const series = (d?.series || []).filter((_, i, arr) => arr.length < 120 || i % 2 === 0 || i === arr.length - 1);
  const deadlineIdx = d?.deadline ? series.findIndex((r) => r.date >= d.deadline) : -1;
  const prob = d?.on_time_probability;
  return (
    <Card>
      <CardHeader title="Deadline forecast" subtitle="Regression on the team’s pace + 2,000 Monte Carlo simulations of the remaining work" icon="trend"
        action={d ? <Pill level={tone}>{label}</Pill> : null} />
      <div className="px-5 pb-5 pt-4">
        {f.error && <ErrorState message={f.error} onRetry={f.reload} />}
        {!d && !f.error && <Skeleton className="h-48" />}
        {d && (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
              {[
                ['Chance on time', prob != null ? `${Math.round(prob * 100)}%` : '—'],
                ['Expected finish', d.finish_date ? fmtDay(d.finish_date) : d.status === 'done' ? 'Done' : '—'],
                ['Pace now', `${d.velocity_per_week}/wk`],
                ['Pace needed', d.required_per_week != null ? `${d.required_per_week}/wk` : '—'],
              ].map(([k, v]) => (
                <div key={k} className="rounded-xl surface-2 border border-c px-3 py-2.5">
                  <div className="text-[11px] text-faint">{k}</div>
                  <div className="font-display font-semibold text-lg tnum">{v}</div>
                </div>
              ))}
            </div>
            <p className="text-sm text-muted mb-3">{d.headline}{d.finish_range ? ` Likely range: ${fmtDay(d.finish_range[0])} – ${fmtDay(d.finish_range[1])}.` : ''}</p>
            {!compact && series.length > 1 && (
              <>
                <LineChart data={series} x="date" height={210} area={false} yLabel="Open tasks"
                  series={[{ key: 'open', label: 'Open tasks' }, { key: 'projected', label: 'Projection at current pace', dashed: true }]}
                  fmtX={(v, i, full) => (full ? fmtDay(v) : fmtDay(v).replace(/, \d{4}$/, ''))}
                  refLine={deadlineIdx >= 0 ? { index: deadlineIdx, label: 'Deadline' } : null} />
                <div className="mt-2"><Legend items={[{ label: 'Open tasks', color: SERIES[0] }, { label: 'Projection at current pace', color: SERIES[1], dashed: true }]} /></div>
              </>
            )}
            {d.advice?.length > 0 && <ul className="mt-3 space-y-1.5 text-sm">{d.advice.map((a) => <li key={a} className="flex gap-2"><span style={{ color: 'var(--s-comm)' }}>•</span>{a}</li>)}</ul>}
          </>
        )}
      </div>
    </Card>
  );
}
