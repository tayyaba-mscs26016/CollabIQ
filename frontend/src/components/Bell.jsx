import { useCallback, useEffect, useRef, useState } from 'react';
import Icon from './icons.jsx';
import { ago } from './ui.jsx';
import { api } from '../services/api.js';
import { go } from '../lib/route.js';

const TYPE = {
  overdue: ['alert', 'var(--danger)'], due_soon: ['clock', 'var(--s-comm)'], assigned: ['kanban', 'var(--accent)'],
  team_overdue: ['alert', 'var(--s-comm)'], chat: ['chat', 'var(--series-2)'], meeting: ['meeting', 'var(--accent-2)'],
  milestone: ['flag', 'var(--s-comm)'], review: ['award', 'var(--accent)'], team_risk: ['trend', 'var(--danger)'],
  student_risk: ['brain', 'var(--danger)'],
};

// Bell in the top bar: live reminders worked out by the server, polled every minute.
// When the app window is open but hidden, new reminders also pop up as Windows notifications (if allowed).
export default function Bell() {
  const [data, setData] = useState({ items: [], unread: 0 });
  const [open, setOpen] = useState(false);
  const shown = useRef(new Set(JSON.parse(sessionStorage.getItem('tv-notified') || '[]')));
  const box = useRef(null);

  const load = useCallback(async () => {
    try {
      const d = await api.get('/api/notifications');
      setData(d);
      if (typeof Notification !== 'undefined' && Notification.permission === 'granted' && document.hidden) {
        d.items.filter((n) => !n.read && !shown.current.has(n.key)).slice(0, 3).forEach((n) => {
          try { new Notification(`CollabIQ · ${n.title}`, { body: `${n.project}: ${n.body}`, icon: '/favicon.png', tag: n.key }); } catch { /* ignore */ }
        });
      }
      d.items.forEach((n) => shown.current.add(n.key));
      sessionStorage.setItem('tv-notified', JSON.stringify([...shown.current].slice(-300)));
    } catch { /* offline for a moment - try again next minute */ }
  }, []);

  useEffect(() => { load(); const t = setInterval(load, 60000); return () => clearInterval(t); }, [load]);
  useEffect(() => {
    const close = (e) => { if (open && box.current && !box.current.contains(e.target)) setOpen(false); };
    window.addEventListener('mousedown', close);
    return () => window.removeEventListener('mousedown', close);
  }, [open]);

  const read = async (keys, all) => {
    setData((d) => ({ unread: all ? 0 : Math.max(0, d.unread - keys.filter((k) => d.items.find((n) => n.key === k && !n.read)).length),
      items: d.items.map((n) => (all || keys.includes(n.key) ? { ...n, read: true } : n)) }));
    try { await api.post('/api/notifications/read', all ? { all: true } : { keys }); } catch { /* ignore */ }
  };
  const openItem = (n) => { read([n.key]); setOpen(false); go(n.link); };
  const canAsk = typeof Notification !== 'undefined' && Notification.permission === 'default';

  return (
    <div className="relative" ref={box}>
      <button className="icon-btn" onClick={() => { setOpen((o) => !o); if (!open) load(); }} aria-label={`Notifications (${data.unread} unread)`}>
        <Icon name="bell" />
        {data.unread > 0 && <span className="bell-dot tnum">{data.unread > 9 ? '9+' : data.unread}</span>}
      </button>
      {open && (
        <div className="absolute right-0 top-12 w-[380px] max-w-[92vw] card z-50 fade-in overflow-hidden" style={{ background: 'var(--surface-solid)', boxShadow: 'var(--shadow-lg)' }}>
          <div className="flex items-center gap-2 px-4 pt-4 pb-3">
            <div className="font-display font-bold">Notifications</div>
            {data.unread > 0 && <span className="nav-badge !ml-0">{data.unread} new</span>}
            <button className="ml-auto text-xs font-semibold disabled:opacity-40" style={{ color: 'var(--accent)' }} disabled={!data.unread} onClick={() => read([], true)}>Mark all read</button>
          </div>
          <div className="max-h-[420px] overflow-y-auto scroll-thin px-2 pb-2">
            {data.items.length === 0 && <div className="text-sm text-muted text-center py-10">You’re all caught up ✨</div>}
            {data.items.map((n) => {
              const [icon, color] = TYPE[n.type] || ['bell', 'var(--accent)'];
              return (
                <button key={n.key} onClick={() => openItem(n)} className="w-full text-left flex gap-3 p-2.5 rounded-xl row-hover">
                  <span className="icon-tile w-9 h-9" style={{ background: `color-mix(in srgb, ${color} 13%, transparent)`, color }}><Icon name={icon} size={16} /></span>
                  <span className="flex-1 min-w-0">
                    <span className="flex items-center gap-2"><span className={`text-[13px] truncate ${n.read ? 'font-medium text-muted' : 'font-semibold'}`}>{n.title}</span>
                      {!n.read && <span className="w-2 h-2 rounded-full shrink-0" style={{ background: 'var(--accent-2)' }} />}</span>
                    <span className="block text-xs text-muted line-clamp-2 mt-0.5">{n.body}</span>
                    <span className="block text-[10.5px] text-faint mt-1">{n.project} · {ago(n.at)}</span>
                  </span>
                </button>
              );
            })}
          </div>
          {canAsk && (
            <button className="w-full text-xs font-semibold py-2.5 border-t border-c" style={{ color: 'var(--accent)' }}
              onClick={() => Notification.requestPermission().then(() => setOpen(false))}>
              Show reminders as Windows notifications
            </button>
          )}
        </div>
      )}
    </div>
  );
}
