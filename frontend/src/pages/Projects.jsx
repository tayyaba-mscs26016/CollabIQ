import { useState } from 'react';
import Icon from '../components/icons.jsx';
import { Button, Card, DemoTag, Empty, ErrorState, Field, Modal, Pill, SkeletonCards, fmtDay } from '../components/ui.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';
import { go } from '../lib/route.js';
import { api } from '../services/api.js';

export default function Projects() {
  const { user, t, toast } = useApp();
  const list = useFetch('/api/projects');
  const [open, setOpen] = useState(null);
  const [form, setForm] = useState({ title: '', course: '', description: '', deadline: '' });
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const create = async (e) => {
    e.preventDefault(); setBusy(true); setErr('');
    try {
      const p = await api.post('/api/projects', { ...form, deadline: form.deadline || null, course: form.course || null });
      toast('Project created - share the team code with your teammates');
      go(`/p/${p.id}/team`);
    } catch (x) { setErr(x.message); } finally { setBusy(false); }
  };
  const join = async (e) => {
    e.preventDefault(); setBusy(true); setErr('');
    try { const p = await api.post('/api/projects/join', { code }); toast(`Joined “${p.title}”`); go(`/p/${p.id}/overview`); }
    catch (x) { setErr(x.message); } finally { setBusy(false); }
  };

  return (
    <>
      <section className="hero p-7 md:p-9 mb-6 fade-in">
        <div className="relative z-[1] flex flex-col md:flex-row md:items-end gap-6">
          <div className="flex-1">
            <span className="chip !py-1 text-[11px] font-bold uppercase tracking-wider">{user.role === 'teacher' ? 'Supervisor' : 'Student'}</span>
            <h1 className="font-display text-[34px] font-extrabold tracking-tight mt-3">Hello, {user.full_name.split(' ')[0]} 👋</h1>
            <p className="hero-muted mt-1.5 max-w-xl text-[15px]">{user.role === 'teacher' ? 'Teams you supervise. Join a team with the teacher code the students give you.' : 'Your team projects. Create one as team leader, or join your team with its code.'}</p>
          </div>
          <div className="flex gap-2.5">
            <Button variant="ghost" icon="link" onClick={() => { setOpen('join'); setErr(''); }}>{t('Join with code')}</Button>
            <Button icon="plus" onClick={() => { setOpen('create'); setErr(''); }}>{t('New project')}</Button>
          </div>
        </div>
      </section>

      {list.error && <Card><ErrorState message={list.error} onRetry={list.reload} /></Card>}
      {!list.data && !list.error && <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4"><SkeletonCards n={3} h="h-52" /></div>}
      {list.data?.length === 0 && (
        <Card><Empty icon="layers" title="No projects yet" text={user.role === 'teacher' ? 'Ask a team for their TEACHER code (starts with T) and join their project.' : 'Create your team project, or join with the 6-letter code from your team leader.'}
          action={<Button icon="plus" onClick={() => setOpen(user.role === 'teacher' ? 'join' : 'create')}>{user.role === 'teacher' ? 'Join a team' : 'Create project'}</Button>} /></Card>
      )}
      <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4 stagger">
        {list.data?.map((p) => {
          const pct = p.counts.tasks ? Math.round((p.counts.tasks_done / p.counts.tasks) * 100) : 0;
          const days = p.deadline ? Math.ceil((new Date(`${p.deadline}T23:59:59`) - Date.now()) / 864e5) : null;
          return (
            <Card key={p.id} className="p-5 card-hover cursor-pointer flex flex-col" onClick={() => go(`/p/${p.id}/overview`)}>
              <div className="flex items-start justify-between gap-3">
                <span className="icon-tile w-11 h-11 text-white font-display font-bold text-[15px]" style={{ background: 'var(--grad)' }}>{p.title.replace(/[^A-Za-z ]/g, '').split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase()}</span>
                <div className="min-w-0 flex-1">
                  <h3 className="font-display font-bold leading-snug">{p.title}</h3>
                  <p className="text-xs text-faint mt-1">{p.course || 'Team project'}</p>
                </div>
                {p.is_demo ? <DemoTag>Demo</DemoTag> : p.is_leader ? <Pill level="info">Leader</Pill> : null}
              </div>
              <div className="grid grid-cols-4 gap-2 mt-4 text-center">
                {[['users', p.counts.members, 'members'], ['kanban', `${p.counts.tasks_done}/${p.counts.tasks}`, 'tasks'], ['chat', p.counts.messages, 'messages'], ['git', p.counts.commits, 'commits']].map(([i, v, l]) => (
                  <div key={l} className="rounded-xl surface-2 border border-c py-2"><div className="font-display font-semibold tnum text-sm">{v}</div><div className="text-[10.5px] text-faint">{l}</div></div>
                ))}
              </div>
              <div className="mt-4">
                <div className="flex justify-between text-xs mb-1.5"><span className="text-muted">Tasks done</span><span className="tnum font-semibold">{pct}%</span></div>
                <div className="h-1.5 rounded-full surface-2 overflow-hidden"><div className="h-full rounded-full" style={{ width: `${pct}%`, background: 'var(--grad)' }} /></div>
              </div>
              <div className="mt-auto pt-4 flex flex-wrap items-center gap-2 text-xs">
                {p.balance && <Pill level={p.balance === 'Balanced' ? 'good' : p.balance === 'Uneven' ? 'high' : 'medium'}>{p.balance}</Pill>}
                {p.flags > 0 && <Pill level="high" icon="alert">{p.flags} member alert{p.flags > 1 ? 's' : ''}</Pill>}
                <span className="ml-auto text-faint flex items-center gap-1"><Icon name="clock" size={13} />{days == null ? 'No deadline' : days >= 0 ? `${days} days left` : `ended ${fmtDay(p.deadline)}`}</span>
              </div>
            </Card>
          );
        })}
      </div>

      <Modal open={open === 'create'} onClose={() => setOpen(null)} title="New team project" subtitle="You become the team leader. Milestones for Proposal, Mid and Final are added automatically."
        footer={<><Button variant="ghost" onClick={() => setOpen(null)}>Cancel</Button><Button form="create-p" loading={busy}>Create</Button></>}>
        <form id="create-p" className="space-y-4" onSubmit={create}>
          <Field label="Project title"><input className="input" required minLength={3} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. Smart Attendance using Face Recognition" /></Field>
          <Field label="Course (optional)"><input className="input" value={form.course} onChange={(e) => setForm({ ...form, course: e.target.value })} placeholder="Final Year Project / Data Science" /></Field>
          <Field label="Short description" hint="Used by the AI planner and the viva examiner"><textarea className="input" rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
          <Field label="Final deadline (optional)"><input className="input" type="date" value={form.deadline} onChange={(e) => setForm({ ...form, deadline: e.target.value })} /></Field>
          {err && <p className="text-sm" style={{ color: 'var(--danger)' }}>{err}</p>}
        </form>
      </Modal>
      <Modal open={open === 'join'} onClose={() => setOpen(null)} title="Join a project" subtitle={user.role === 'teacher' ? 'Enter the TEACHER code (starts with T) shown on the team page.' : 'Enter the 6-letter team code your leader shared.'}
        footer={<><Button variant="ghost" onClick={() => setOpen(null)}>Cancel</Button><Button form="join-p" loading={busy}>Join</Button></>}>
        <form id="join-p" onSubmit={join} className="space-y-3">
          <input className="input !h-12 text-center font-display text-xl tracking-[.3em] uppercase" required minLength={4} maxLength={20} value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="ABC123" autoFocus />
          {err && <p className="text-sm" style={{ color: 'var(--danger)' }}>{err}</p>}
        </form>
      </Modal>
    </>
  );
}
