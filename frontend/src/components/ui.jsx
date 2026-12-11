import { useEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import Icon from './icons.jsx';

export function Card({ className = '', children, glow, ...rest }) {
  return <div className={`card ${glow ? 'glow-ring' : ''} ${className}`} {...rest}>{children}</div>;
}

export function CardHeader({ title, subtitle, icon, action, className = '' }) {
  return (
    <div className={`flex items-start justify-between gap-3 px-5 pt-5 ${className}`}>
      <div className="flex items-start gap-3 min-w-0">
        {icon && <IconTile icon={icon} size={38} />}
        <div className="min-w-0">
          <h3 className="font-display font-bold text-[15.5px] leading-tight">{title}</h3>
          {subtitle && <p className="text-xs text-muted mt-1">{subtitle}</p>}
        </div>
      </div>
      {action}
    </div>
  );
}

export function useCountUp(value, duration = 900) {
  const [v, setV] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    if (value == null || Number.isNaN(+value)) return undefined;
    const start = performance.now(), a = from.current, b = +value;
    let raf;
    const step = (t) => {
      const p = Math.min((t - start) / duration, 1), e = 1 - Math.pow(1 - p, 3);
      setV(a + (b - a) * e);
      if (p < 1) raf = requestAnimationFrame(step); else from.current = b;
    };
    raf = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf);
  }, [value, duration]);
  return v;
}

const ACCENTS = { cyan: '#7c5cf2', blue: '#1a9fb0', violet: '#e0559c', emerald: '#059669', amber: '#c97d0c' };
export const accentColor = (a) => ACCENTS[a] || a;

export function IconTile({ icon, accent = 'cyan', size = 40 }) {
  const c = accentColor(accent);
  return <span className="icon-tile" style={{ width: size, height: size, background: `color-mix(in srgb, ${c} 13%, transparent)`, color: c }}><Icon name={icon} size={Math.round(size * 0.45)} /></span>;
}

export function Kpi({ label, value, decimals = 0, suffix = '', prefix = '', icon = 'activity', accent = 'cyan', delta, deltaGoodWhenDown, hint, spark }) {
  const n = useCountUp(value);
  const known = value != null && !Number.isNaN(+value);
  const good = delta == null ? null : deltaGoodWhenDown ? delta < 0 : delta > 0;
  return (
    <Card className="p-5 card-hover relative overflow-hidden">
      <div className="flex items-start justify-between relative">
        <IconTile icon={icon} accent={accent} />
        {delta != null && Number.isFinite(delta) && (
          <span className="text-[11px] font-bold tnum px-2 h-6 rounded-full inline-flex items-center" style={{ color: good ? 'var(--s-live)' : 'var(--danger)', background: `color-mix(in srgb, ${good ? 'var(--s-live)' : 'var(--danger)'} 11%, transparent)` }}>
            {delta > 0 ? '▲' : '▼'} {Math.abs(delta).toFixed(0)}%
          </span>
        )}
      </div>
      <div className="mt-4 text-[13px] font-medium text-muted">{label}</div>
      <div className="mt-1 font-display text-[34px] font-bold tnum leading-none tracking-tight">{known ? `${prefix}${n.toFixed(decimals)}${suffix}` : '—'}</div>
      <div className="mt-2.5 flex items-end justify-between gap-2 relative min-h-[18px]">
        <span className="text-[11.5px] text-faint">{known ? hint : 'Not enough data'}</span>
        {spark}
      </div>
    </Card>
  );
}

export function Button({ variant = 'primary', size, icon, loading, children, className = '', ...rest }) {
  return (
    <button className={`btn btn-${variant} ${size === 'sm' ? 'btn-sm' : ''} ${className}`} disabled={loading || rest.disabled} {...rest}>
      {loading ? <span className="w-4 h-4 rounded-full border-2 border-current border-t-transparent animate-spin" /> : icon && <Icon name={icon} size={size === 'sm' ? 14 : 16} />}
      {children}
    </button>
  );
}

export const Skeleton = ({ className = '' }) => <div className={`skeleton ${className}`} />;

export function SkeletonCards({ n = 4, h = 'h-28' }) {
  return <>{Array.from({ length: n }).map((_, i) => <Skeleton key={i} className={h} />)}</>;
}

export function Empty({ icon = 'layers', title, text, action }) {
  return (
    <div className="flex flex-col items-center text-center py-12 px-6">
      <div className="w-16 h-16 rounded-3xl grid place-items-center mb-4 bg-grad-soft" style={{ color: 'var(--accent)' }}><Icon name={icon} size={26} /></div>
      <h4 className="font-display font-semibold">{title}</h4>
      {text && <p className="text-sm text-muted mt-1 max-w-sm">{text}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="flex flex-col items-center text-center py-10 px-6">
      <div className="w-12 h-12 rounded-2xl grid place-items-center mb-3" style={{ color: 'var(--danger)', background: 'color-mix(in srgb, var(--danger) 12%, transparent)' }}><Icon name="alert" size={22} /></div>
      <p className="text-sm font-medium">{message}</p>
      {onRetry && <Button variant="ghost" size="sm" icon="refresh" className="mt-3" onClick={() => onRetry()}>Retry</Button>}
    </div>
  );
}

export function Modal({ open, onClose, title, subtitle, children, footer, width = 'max-w-lg' }) {
  useEffect(() => {
    if (!open) return undefined;
    const k = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', k);
    return () => window.removeEventListener('keydown', k);
  }, [open, onClose]);
  if (!open) return null;
  // rendered into <body>: an animated (transformed) page wrapper would otherwise clip the fixed backdrop
  return createPortal(
    <div className="fixed inset-0 z-[1000] grid place-items-center p-4" role="dialog" aria-modal="true">
      <div className="absolute inset-0 bg-black/55 backdrop-blur-sm fade-in" onClick={onClose} />
      <div className={`card relative w-full ${width} fade-in`} style={{ background: 'var(--surface-solid)' }}>
        <div className="flex items-start justify-between px-6 pt-5">
          <div><h3 className="font-display text-lg font-semibold">{title}</h3>{subtitle && <p className="text-sm text-muted mt-0.5">{subtitle}</p>}</div>
          <button className="icon-btn !w-8 !h-8" onClick={onClose} aria-label="Close"><Icon name="x" size={16} /></button>
        </div>
        <div className="px-6 py-4 max-h-[70vh] overflow-y-auto scroll-thin">{children}</div>
        {footer && <div className="px-6 pb-5 flex justify-end gap-2">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}

export function Confirm({ open, title, text, confirmLabel = 'Confirm', danger, onConfirm, onClose, loading }) {
  return (
    <Modal open={open} onClose={onClose} title={title} width="max-w-md"
      footer={<><Button variant="ghost" onClick={onClose}>Cancel</Button><Button variant={danger ? 'danger' : 'primary'} loading={loading} onClick={onConfirm}>{confirmLabel}</Button></>}>
      <p className="text-sm text-muted">{text}</p>
    </Modal>
  );
}

export function Segmented({ options, value, onChange, size }) {
  return (
    <div className="inline-flex p-1 rounded-xl border border-c gap-1" style={{ background: 'var(--bg2)' }}>
      {options.map((o) => {
        const [v, l] = Array.isArray(o) ? o : [o, o];
        return (
          <button key={v} onClick={() => onChange(v)}
            className={`px-3 ${size === 'sm' ? 'h-7 text-xs' : 'h-8 text-[13px]'} rounded-lg font-semibold transition-all ${value === v ? 'text-white shadow' : 'text-muted hover:text-[var(--text)]'}`}
            style={value === v ? { background: 'var(--grad)' } : undefined}>{l}</button>
        );
      })}
    </div>
  );
}

export function Field({ label, hint, children }) {
  return (
    <label className="block">
      {label && <span className="label">{label}</span>}
      {children}
      {hint && <span className="block text-[11px] text-faint mt-1">{hint}</span>}
    </label>
  );
}

export function DemoTag({ children = 'Synthetic demo data' }) {
  return <span className="chip" style={{ color: 'var(--s-comm)', borderColor: 'color-mix(in srgb, var(--s-comm) 35%, transparent)' }}><Icon name="flag" size={11} />{children}</span>;
}

export function PageHeader({ title, subtitle, actions, eyebrow }) {
  return (
    <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-4 mb-6">
      <div>
        {eyebrow && <div className="text-[11px] font-bold tracking-[.18em] uppercase text-grad mb-2 inline-block">{eyebrow}</div>}
        <h1 className="font-display text-[26px] md:text-[32px] font-extrabold tracking-tight leading-tight">{title}</h1>
        {subtitle && <p className="text-sm text-muted mt-1.5 max-w-2xl">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export const fmtTime = (iso) => (iso ? new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—');
export const fmtDate = (iso) => (iso ? new Date(iso).toLocaleDateString([], { month: 'short', day: 'numeric' }) : '—');
export const ago = (iso) => {
  if (!iso) return '—';
  const m = Math.floor((Date.now() - new Date(iso)) / 6e4);
  if (m < 1) return 'just now'; if (m < 60) return `${m} min ago`;
  const h = Math.floor(m / 60); if (h < 24) return `${h} h ago`; return `${Math.floor(h / 24)} d ago`;
};
export const fmtDay = (iso) => (iso ? new Date(iso.length === 10 ? `${iso}T00:00:00` : iso).toLocaleDateString([], { day: 'numeric', month: 'short', year: 'numeric' }) : '—');

const LEVEL = { high: 'var(--danger)', medium: 'var(--s-comm)', info: 'var(--c-blue)', good: 'var(--s-live)' };
export function Pill({ level = 'info', icon, children, title }) {
  const color = LEVEL[level] || level;
  return (
    <span title={title} className="status whitespace-nowrap" style={{ color, background: `color-mix(in srgb, ${color} 13%, transparent)` }}>
      {icon ? <Icon name={icon} size={11} /> : <span className="status-dot" />}{children}
    </span>
  );
}

export function Avatar({ name = '?', size = 32 }) {
  // Neutral on purpose: member colours are reserved for charts (colour follows the member there).
  const ini = name.split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  return <span className="inline-grid place-items-center rounded-full font-semibold shrink-0 border border-c" style={{ width: size, height: size, fontSize: size * 0.36, background: 'var(--grad-soft)', color: 'var(--accent)', borderColor: 'color-mix(in srgb, var(--accent) 18%, transparent)' }}>{ini}</span>;
}

export function ScoreBar({ value, max = 100, color }) {
  const v = value == null ? 0 : Math.max(0, Math.min(1, value / max));
  const c = color || (v >= 0.7 ? 'var(--s-live)' : v >= 0.5 ? 'var(--s-comm)' : 'var(--danger)');
  return <div className="h-2 rounded-full overflow-hidden w-full" style={{ background: 'var(--bg2)' }}><div className="h-full rounded-full transition-all duration-700" style={{ width: `${v * 100}%`, background: c }} /></div>;
}
