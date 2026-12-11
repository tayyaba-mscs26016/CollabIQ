import { useEffect, useState } from 'react';
import Icon from '../components/icons.jsx';
import { Button, Field, Segmented } from '../components/ui.jsx';
import { useApp } from '../context/AppContext.jsx';
import { request } from '../services/api.js';
import { clearPendingInvite, pendingInvite } from '../lib/invite.js';

const DEMO = [
  ['teacher', 'Supervisor (teacher)', 'sana@demo.collabiq', 'cap', 'See who did what, grade the team, take official vivas'],
  ['student', 'Team leader (student)', 'tayyaba@demo.collabiq', 'users', 'Chat, tasks, files, contribution, practice viva'],
  ['student2', 'Team member (student)', 'usman@demo.collabiq', 'mic', 'A member with low contribution - see the flags'],
];

const FEATURES = [
  ['chat', 'Team chat → tasks', 'AI spots “who will do what” in your discussion'],
  ['chart', 'Fair contribution', 'Chat, tasks, Git & files → fair-share index'],
  ['mic', 'Personal AI viva', 'Questions from YOUR own code and report'],
  ['award', 'Evidence-based grading', 'Rubric + contribution + viva cross-check'],
  ['meeting', 'Meetings + AI minutes', 'Decisions & action items become tasks'],
  ['brain', 'Grade & risk prediction', 'ML early warning with the reasons'],
];

export default function Login() {
  const { login, theme, setTheme } = useApp();
  const [tab, setTab] = useState('signin');
  const [form, setForm] = useState({ email: '', password: '', full_name: '', role: 'student' });
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState('');
  const [invite, setInvite] = useState(null);
  const [demo, setDemo] = useState(true);
  useEffect(() => { request('GET', '/api/server/info').then((i) => setDemo(i.demo !== false)).catch(() => {}); }, []);

  useEffect(() => {
    const code = pendingInvite();
    if (!code) return;
    request('GET', `/api/invite/${encodeURIComponent(code)}`)
      .then((inv) => { setInvite(inv); setTab('register'); setForm((f) => ({ ...f, role: inv.role })); })
      .catch((e) => { setInvite({ error: e.message }); clearPendingInvite(); });
  }, []);

  const submit = async (e, creds) => {
    e?.preventDefault();
    setError(''); setBusy(creds ? creds.email : 'form');
    try {
      const res = tab === 'register' && !creds
        ? await request('POST', '/api/auth/register', { email: form.email, password: form.password, full_name: form.full_name, role: form.role })
        : await request('POST', '/api/auth/login', creds || { email: form.email, password: form.password });
      login(res);
    } catch (err) { setError(err.message); } finally { setBusy(null); }
  };

  return (
    <div className="app-bg min-h-full grid lg:grid-cols-[1.1fr_1fr]">
      <section className="hero !rounded-[28px] m-4 relative hidden lg:flex flex-col justify-between p-12 overflow-hidden">
        <div className="absolute -left-24 -bottom-32 w-[420px] h-[420px] rounded-full pointer-events-none" style={{ background: 'radial-gradient(circle, rgba(255,255,255,.18), transparent 65%)' }} />
        <div className="relative flex items-center gap-3">
          <div className="w-11 h-11 rounded-2xl grid place-items-center bg-white shadow-xl"><Icon name="logo" size={22} strokeWidth={2.1} style={{ color: 'var(--accent)' }} /></div>
          <span className="font-display text-xl font-bold">CollabIQ</span>
        </div>
        <div className="relative max-w-xl">
          <div className="chip mb-6"><span className="status-dot pulse" style={{ color: '#7dffc4' }} />Smart teamwork, fair grades · Final-year & course projects</div>
          <h1 className="font-display text-[52px] font-extrabold leading-[1.05] tracking-tight">Work together.<br />Prove who did what.<br /><span className="hero-muted">Ace the viva.</span></h1>
          <p className="hero-muted mt-5 text-[15.5px] leading-relaxed max-w-lg">One workspace for student teams and their supervisor: plan in a team chat, hold meetings with AI minutes, see every deadline on a timeline, measure real contribution and practise a spoken viva built from your own project.</p>
          <div className="grid grid-cols-2 gap-3 mt-9 max-w-xl stagger">
            {FEATURES.map(([i, t, s]) => (
              <div key={t} className="rounded-2xl p-4 flex gap-3 items-start border border-white/25" style={{ background: 'rgba(255,255,255,.13)', backdropFilter: 'blur(6px)' }}>
                <span className="w-9 h-9 rounded-xl grid place-items-center shrink-0 bg-white" style={{ color: 'var(--accent)' }}><Icon name={i} size={17} /></span>
                <div><div className="text-sm font-semibold">{t}</div><div className="text-xs hero-muted mt-0.5">{s}</div></div>
              </div>
            ))}
          </div>
        </div>
        <p className="relative text-xs hero-muted max-w-lg">Contribution scores and grade predictions are estimates from recorded activity — they point the teacher to evidence, they never accuse anyone.</p>
      </section>

      <section className="flex items-center justify-center p-6 md:p-10">
        <div className="w-full max-w-[440px]">
          <div className="flex justify-between items-center mb-8">
            <div className="lg:hidden font-display text-lg font-bold">Collab<span className="text-grad">IQ</span></div>
            <button className="icon-btn ml-auto" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label="Toggle theme"><Icon name={theme === 'dark' ? 'sun' : 'moon'} /></button>
          </div>
          <div className="card glow-ring p-7">
            <h2 className="font-display text-2xl font-semibold">{tab === 'signin' ? 'Welcome back' : 'Create your account'}</h2>
            <p className="text-sm text-muted mt-1">{tab === 'signin' ? (demo ? 'Sign in, or explore with a demo account.' : 'Sign in to your team workspace.') : 'Students create or join a team. Teachers supervise teams.'}</p>
            {invite && !invite.error && (
              <div className="mt-4 rounded-xl px-3.5 py-3 text-[13px] flex gap-2.5 bg-grad-soft border border-c">
                <Icon name="users" size={16} className="mt-0.5 shrink-0" style={{ color: 'var(--accent)' }} />
                <span>You are invited to join <b>{invite.title}</b> as a <b>{invite.role === 'teacher' ? 'teacher / supervisor' : 'student'}</b>. Create your account (or sign in if you already have one) and you will be added automatically.</span>
              </div>
            )}
            {invite?.error && <div className="mt-4 text-sm flex gap-2 items-center" style={{ color: 'var(--danger)' }}><Icon name="alert" size={15} />{invite.error}</div>}
            <div className="mt-5"><Segmented value={tab} onChange={(v) => { setTab(v); setError(''); }} options={[['signin', 'Sign in'], ['register', 'Register']]} /></div>
            <form className="mt-5 space-y-4" onSubmit={submit}>
              {tab === 'register' && (
                <>
                  <Field label="Full name" hint="Use the same name your teammates know you by"><input className="input" required minLength={2} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></Field>
                  <Field label="I am a">
                    <Segmented value={form.role} onChange={(v) => setForm({ ...form, role: v })} options={[['student', 'Student'], ['teacher', 'Teacher / Supervisor']]} />
                  </Field>
                </>
              )}
              <Field label="Email"><input className="input" type="email" required autoComplete="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></Field>
              <Field label="Password" hint={tab === 'register' ? 'At least 8 characters' : undefined}>
                <input className="input" type="password" required minLength={tab === 'register' ? 8 : 1} autoComplete={tab === 'register' ? 'new-password' : 'current-password'} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
              </Field>
              {error && <div className="text-sm flex gap-2 items-center" style={{ color: 'var(--danger)' }}><Icon name="alert" size={15} />{error}</div>}
              <Button className="w-full !h-11" loading={busy === 'form'}>{tab === 'signin' ? 'Sign in' : 'Create account'}</Button>
            </form>

            {demo && !(invite && !invite.error) && (<>
            <div className="flex items-center gap-3 my-6 text-[11px] text-faint uppercase tracking-widest"><span className="flex-1 h-px" style={{ background: 'var(--border)' }} />Demo accounts<span className="flex-1 h-px" style={{ background: 'var(--border)' }} /></div>
            <div className="space-y-2">
              {DEMO.map(([role, label, email, icon, desc]) => (
                <button key={role} disabled={!!busy} onClick={() => submit(null, { email, password: 'Demo@12345' })}
                  className="w-full flex items-center gap-3 p-3 rounded-xl border border-c surface-2 text-left transition-all hover:border-[var(--border-strong)] hover:translate-x-0.5 disabled:opacity-60">
                  <span className="w-10 h-10 rounded-xl grid place-items-center shrink-0 text-white" style={{ background: role === 'teacher' ? 'linear-gradient(135deg,#a95cf0,#e0559c)' : role === 'student' ? 'linear-gradient(135deg,#7c5cf2,#a95cf0)' : 'linear-gradient(135deg,#1a9fb0,#7c5cf2)' }}><Icon name={icon} size={18} /></span>
                  <span className="flex-1 min-w-0"><span className="block text-sm font-semibold">{label}</span><span className="block text-xs text-faint truncate">{desc}</span></span>
                  {busy === email ? <span className="w-4 h-4 rounded-full border-2 border-current border-t-transparent animate-spin" /> : <Icon name="right" size={16} className="text-faint" />}
                </button>
              ))}
            </div>
            <p className="text-[11px] text-faint mt-3 text-center">Demo password: Demo@12345 · demo data is fictional</p>
            </>)}
          </div>
        </div>
      </section>
    </div>
  );
}
