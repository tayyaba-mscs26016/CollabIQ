import Icon from '../components/icons.jsx';
import { Avatar, Card, CardHeader, ErrorState, Kpi, PageHeader, Pill, Skeleton } from '../components/ui.jsx';
import { useFetch } from '../context/AppContext.jsx';

const RISK = { high: ['High risk', 'high', 'alert'], medium: ['Watch', 'medium', 'clock'], low: ['On track', 'good', 'check'] };
const GRADE_COLOR = (g) => (g >= 70 ? 'var(--s-live)' : g >= 50 ? 'var(--s-comm)' : 'var(--danger)');

function RangeBar({ value, range }) {
  return (
    <div className="relative h-8 mt-1" aria-label={`Predicted ${value}%, likely between ${range[0]} and ${range[1]}`}>
      <div className="absolute inset-x-0 top-3.5 h-1.5 rounded-full" style={{ background: 'var(--bg2)' }} />
      {[50, 70].map((c) => <span key={c} className="absolute top-2 h-4 w-px" style={{ left: `${c}%`, background: 'var(--border-strong)' }} />)}
      <div className="absolute top-3.5 h-1.5 rounded-full" style={{ left: `${range[0]}%`, width: `${Math.max(range[1] - range[0], 1)}%`, background: 'color-mix(in srgb, var(--accent) 35%, transparent)' }} />
      <span className="absolute top-[7px] w-4 h-4 rounded-full border-[3px]" style={{ left: `calc(${value}% - 8px)`, background: 'var(--surface-solid)', borderColor: 'var(--accent)' }} />
      <span className="absolute -bottom-1 text-[9.5px] text-faint" style={{ left: 0 }}>0</span>
      <span className="absolute -bottom-1 text-[9.5px] text-faint" style={{ left: 'calc(50% - 6px)' }}>50</span>
      <span className="absolute -bottom-1 text-[9.5px] text-faint" style={{ left: 'calc(70% - 6px)' }}>70</span>
      <span className="absolute -bottom-1 text-[9.5px] text-faint right-0">100</span>
    </div>
  );
}

function StudentCard({ s }) {
  const [lab, tone, icon] = RISK[s.risk_level];
  return (
    <Card className="p-5 card-hover">
      <div className="flex items-center gap-3">
        <Avatar name={s.name} size={40} />
        <div className="min-w-0 flex-1"><div className="font-semibold truncate">{s.name}</div><div className="text-xs text-faint">Chance of ending below 50%: <b className="tnum">{Math.round(s.risk_probability * 100)}%</b></div></div>
        <Pill level={tone} icon={icon}>{lab}</Pill>
      </div>
      <div className="flex items-end gap-3 mt-5">
        <div className="font-display text-[44px] font-extrabold tnum leading-none" style={{ color: GRADE_COLOR(s.predicted_grade) }}>{Math.round(s.predicted_grade)}<span className="text-2xl">%</span></div>
        <div className="pb-1.5">
          <span className="inline-grid place-items-center min-w-9 h-7 px-2 rounded-lg font-display font-bold text-sm text-white" style={{ background: 'var(--grad)' }}>{s.letter}</span>
        </div>
        <div className="pb-1.5 text-xs text-muted ml-auto text-right">predicted final grade<br />likely {s.range[0]}–{s.range[1]}%</div>
      </div>
      <RangeBar value={s.predicted_grade} range={s.range} />
      <div className="mt-5 space-y-2">
        <div className="text-[11px] font-bold uppercase tracking-wider text-faint">Why the model thinks so</div>
        {s.drivers.length === 0 && <div className="text-sm text-muted">No single factor stands out.</div>}
        {s.drivers.map((d) => (
          <div key={d.feature} className="flex items-center gap-2.5 text-sm">
            <span className="icon-tile w-6 h-6 rounded-lg" style={{ background: `color-mix(in srgb, ${d.raises_risk ? 'var(--danger)' : 'var(--s-live)'} 12%, transparent)`, color: d.raises_risk ? 'var(--danger)' : 'var(--s-live)' }}>
              <Icon name={d.raises_risk ? 'alert' : 'check'} size={12} />
            </span>
            <span className="flex-1">{d.label} <b className="tnum">{d.value}</b>{d.imputed && <span className="text-faint text-xs"> (no data yet - typical value used)</span>}</span>
            <span className="text-[11px] font-semibold" style={{ color: d.raises_risk ? 'var(--danger)' : 'var(--s-live)' }}>{d.raises_risk ? 'raises risk' : 'lowers risk'}</span>
          </div>
        ))}
      </div>
      <div className="mt-4 rounded-xl px-3.5 py-2.5 text-[13px] flex gap-2 bg-grad-soft"><Icon name="sparkles" size={15} style={{ color: 'var(--accent)' }} className="mt-0.5" /><span><b>Suggestion: </b>{s.advice}</span></div>
    </Card>
  );
}

function ModelCard({ m, features }) {
  const max = Math.max(...m.importance.map((x) => x.weight));
  return (
    <Card>
      <CardHeader icon="brain" title="About the model" subtitle={m.trained_on} />
      <div className="p-5 space-y-5">
        <div className="grid grid-cols-2 gap-3">
          {[['Risk AUC', m.metrics.risk_auc.toFixed(2), '1.0 = perfect ranking'], ['Risk accuracy', `${Math.round(m.metrics.risk_accuracy * 100)}%`, 'at 50% cut-off'],
            ['Grade error', `±${m.metrics.grade_mae}`, 'mean absolute, % points'], ['Grade R²', m.metrics.grade_r2.toFixed(2), 'variance explained']].map(([l, v, h]) => (
            <div key={l} className="rounded-xl surface-2 border border-c p-3"><div className="text-[11px] text-muted">{l}</div><div className="font-display text-xl font-bold tnum">{v}</div><div className="text-[10.5px] text-faint">{h}</div></div>
          ))}
        </div>
        <div className="text-[11px] text-faint -mt-2">{m.metrics.cv} on {m.samples.toLocaleString()} simulated students · {m.models.grade} + {m.models.risk}</div>
        <div>
          <div className="text-xs font-bold uppercase tracking-wider text-faint mb-2.5">What matters most (feature importance)</div>
          <div className="space-y-2">{m.importance.map((f) => (
            <div key={f.feature} className="grid grid-cols-[150px_1fr_40px] items-center gap-2 text-[13px]">
              <span className="truncate">{f.label}</span>
              <span className="h-2 rounded-full overflow-hidden" style={{ background: 'var(--bg2)' }}><span className="block h-full rounded-full" style={{ width: `${(f.weight / max) * 100}%`, background: 'var(--series-1)' }} /></span>
              <span className="text-right tnum text-faint text-xs">{Math.round(f.weight * 100)}%</span>
            </div>
          ))}</div>
        </div>
        <details className="text-[12.5px] text-muted">
          <summary className="cursor-pointer font-semibold text-[var(--text)]">The 9 features</summary>
          <ul className="mt-2 space-y-1">{features.map((f) => <li key={f.key}>• {f.label} <span className="text-faint">(better when {f.good_when})</span></li>)}</ul>
        </details>
        <p className="text-[11.5px] text-faint leading-relaxed">An early-warning signal, not a grade. There are no labelled past results yet, so the models learn from a simulated cohort whose rules are published in the code (engine/predict.py). Talk to the student before acting on a prediction.</p>
      </div>
    </Card>
  );
}

export default function Predictions({ project }) {
  const { data, loading, error, reload } = useFetch(`/api/projects/${project.id}/predictions`);
  const teacher = data?.viewer === 'teacher';
  return (
    <div className="fade-in">
      <PageHeader eyebrow="Machine learning" title="Grade & risk prediction"
        subtitle={teacher ? 'Each student’s likely final grade and their risk of ending below 50%, with the reasons - so you can help early.' : 'Your likely final grade and what would raise it. Only you and your teacher can see this.'} />
      {error && <Card><ErrorState message={error} onRetry={reload} /></Card>}
      {loading && <div className="grid md:grid-cols-2 gap-5"><Skeleton className="h-80" /><Skeleton className="h-80" /></div>}
      {data && (
        <>
          {teacher && data.team && (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6 stagger">
              <Kpi label="Predicted team average" value={data.team.avg_grade} suffix="%" icon="target" accent="cyan" hint="mean of the students below" />
              <Kpi label="Students at high risk" value={data.team.at_risk} icon="alert" accent="violet" hint="≥ 50% chance below 50" />
              <Kpi label="On watch" value={data.team.watch} icon="clock" accent="amber" hint="20–50% chance" />
              <Kpi label="Model quality (AUC)" value={data.model.metrics.risk_auc} decimals={2} icon="brain" accent="blue" hint={data.model.metrics.cv} />
            </div>
          )}
          <div className="grid xl:grid-cols-[1fr_400px] gap-5 items-start">
            <div className={`grid gap-5 ${data.students.length > 1 ? 'md:grid-cols-2' : ''}`}>
              {data.students.map((s) => <StudentCard key={s.member_id} s={s} />)}
              {!data.students.length && <Card className="p-8 text-sm text-muted">You are not a member of this team.</Card>}
            </div>
            <ModelCard m={data.model} features={data.features} />
          </div>
        </>
      )}
    </div>
  );
}
