import { useCallback, useEffect, useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, CardHeader, Field, Modal, PageHeader, Pill } from '../components/ui.jsx';
import { useApp } from '../context/AppContext.jsx';
import { api } from '../services/api.js';
import { copyText, inviteLink } from '../lib/invite.js';

function CodeBox({ label, code, hint }) {
  const { toast } = useApp();
  return (
    <div className="rounded-2xl border border-c surface-2 p-4">
      <div className="text-xs text-muted">{label}</div>
      <div className="flex items-center gap-3 mt-1">
        <span className="font-display text-2xl font-semibold tracking-[.25em]">{code}</span>
        <button className="icon-btn !w-8 !h-8" onClick={() => { navigator.clipboard?.writeText(code); toast('Code copied', 'info'); }} aria-label="Copy code"><Icon name="copy" size={14} /></button>
      </div>
      <div className="text-[11px] text-faint mt-1">{hint}</div>
    </div>
  );
}

const LOCAL = ['127.0.0.1', 'localhost', '::1', '[::1]'];

function InviteRow({ who, link, message }) {
  const { toast } = useApp();
  return (
    <div className="rounded-2xl border border-c surface-2 p-4">
      <div className="text-xs text-muted">{who}</div>
      <div className="font-mono text-[12.5px] mt-1 break-all">{link}</div>
      <div className="flex flex-wrap gap-2 mt-3">
        <Button size="sm" variant="ghost" icon="copy" onClick={async () => toast(await copyText(link) ? 'Invite link copied' : 'Could not copy - select the link and copy it', 'info')}>Copy link</Button>
        <a className="btn btn-ghost btn-sm" href={`https://wa.me/?text=${encodeURIComponent(message)}`} target="_blank" rel="noreferrer"><Icon name="send" size={14} />Send on WhatsApp</a>
      </div>
    </div>
  );
}

function InviteCard({ project }) {
  const { toast } = useApp();
  const [s, setS] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = useCallback(() => api.get('/api/share').then(setS).catch(() => {}), []);
  useEffect(() => { load(); }, [load]);
  const st = s?.online?.status;
  useEffect(() => {
    if (st !== 'starting' && st !== 'installing') return undefined;
    const t = setInterval(load, 1500); return () => clearInterval(t);
  }, [st, load]);
  const act = async (what) => {
    setBusy(true);
    try { setS(await api.post(`/api/share/${what}`, {})); } catch (e) { toast(e.message, 'error'); } finally { setBusy(false); }
  };

  // Opened through the online or WiFi link already? Then this page's own address is the shareable one.
  const here = LOCAL.includes(window.location.hostname) ? null : window.location.origin;
  const base = here || (st === 'running' ? s.online.url : null);
  const name = project.title.split(' - ')[0];
  const msg = (role, link) => `Assalam o Alaikum! Join our project "${name}" on CollabIQ:\n${link}\n\nOpen the link, create your account as ${role} (or sign in), and you will be added to the project automatically.`;

  return (
    <Card className="mb-4">
      <CardHeader icon="link" title="Invite by link" subtitle="Send a link. They open it, create an account and land straight in this project - no code to type." />
      <div className="p-5 pt-4 space-y-3">
        {base && (
          <div className="grid md:grid-cols-2 gap-3">
            <InviteRow who="Students (teammates)" link={inviteLink(base, project.member_code)} message={msg('Student', inviteLink(base, project.member_code))} />
            {project.teacher_code && <InviteRow who="Teacher / supervisor only" link={inviteLink(base, project.teacher_code)} message={msg('Teacher', inviteLink(base, project.teacher_code))} />}
          </div>
        )}
        {!here && s && st !== 'running' && (
          <div className="rounded-2xl border border-dashed border-c p-4 flex flex-wrap items-center gap-3">
            <div className="flex-1 min-w-[220px] text-[13px]">
              {st === 'installing' && <><b>Getting Cloudflare's link tool…</b><div className="text-muted text-xs mt-0.5">Only the first time (about 50 MB). Keep CollabIQ open.</div></>}
              {st === 'starting' && <><b>Creating the online link…</b><div className="text-muted text-xs mt-0.5">This takes a few seconds.</div></>}
              {(st === 'off' || st === 'error') && <><b>Teammates at home?</b><div className="text-muted text-xs mt-0.5">Create a free online link (Cloudflare). It works on laptops and phones while this laptop is on and CollabIQ is open.</div></>}
              {st === 'error' && <div className="text-xs mt-1.5 flex gap-1.5 items-start" style={{ color: 'var(--danger)' }}><Icon name="alert" size={13} className="mt-0.5 shrink-0" />{s.online.error}</div>}
            </div>
            {s.can_control
              ? <Button icon="globe" loading={busy || st === 'starting' || st === 'installing'} onClick={() => act('start')}>{st === 'error' ? 'Try again' : 'Create online link'}</Button>
              : <span className="text-xs text-muted">Ask the person whose laptop runs CollabIQ to create the link.</span>}
          </div>
        )}
        {!here && st === 'running' && (
          <div className="flex flex-wrap items-center gap-3 text-xs text-muted">
            <Pill level="good" icon="globe">Online link is on</Pill>
            <span className="flex-1 min-w-[200px]">Keep this laptop on and CollabIQ open. The link changes every time it is started again.</span>
            {s.can_control && <Button size="sm" variant="ghost" icon="stop" loading={busy} onClick={() => act('stop')}>Stop link</Button>}
          </div>
        )}
        {!here && s?.wifi_url && (
          <div className="text-xs text-muted">Same WiFi instead? Use <button className="font-mono underline" onClick={async () => toast(await copyText(inviteLink(s.wifi_url, project.member_code)) ? 'WiFi invite link copied' : 'Could not copy', 'info')}>{inviteLink(s.wifi_url, project.member_code)}</button> (click to copy).</div>
        )}
      </div>
    </Card>
  );
}

export default function Team({ project, reloadProject }) {
  const { toast, user } = useApp();
  const [modal, setModal] = useState(null);
  const [f, setF] = useState({});
  const [p, setP] = useState({ title: project.title, course: project.course || '', description: project.description || '', deadline: project.deadline || '' });
  const manage = project.is_leader || project.is_teacher;

  const openMember = (m) => { setF({ name: m?.name || '', email: m?.email || '', skills: (m?.skills || []).join(', '), aliases: (m?.aliases || []).join(', '), role_in_team: m?.role_in_team || '' }); setModal(m || {}); };
  const saveMember = async (e) => {
    e.preventDefault();
    const body = { name: f.name, email: f.email || null, role_in_team: f.role_in_team || null, skills: f.skills.split(',').map((x) => x.trim()).filter(Boolean), aliases: f.aliases.split(',').map((x) => x.trim()).filter(Boolean) };
    try {
      if (modal.id) await api.patch(`/api/projects/${project.id}/members/${modal.id}`, body); else await api.post(`/api/projects/${project.id}/members`, body);
      toast('Saved'); setModal(null); reloadProject();
    } catch (x) { toast(x.message, 'error'); }
  };
  const remove = async (m) => { try { await api.del(`/api/projects/${project.id}/members/${m.id}`); toast(`${m.name} removed`, 'info'); reloadProject(); } catch (x) { toast(x.message, 'error'); } };
  const saveProject = async (e) => {
    e.preventDefault();
    try { await api.patch(`/api/projects/${project.id}`, { ...p, course: p.course || null, deadline: p.deadline || null }); toast('Project updated'); reloadProject(); } catch (x) { toast(x.message, 'error'); }
  };

  return (
    <>
      <PageHeader title="Team" subtitle="Members, their skills (used by the AI planner) and the codes to invite people." actions={manage && <Button icon="plus" onClick={() => openMember(null)}>Add member</Button>} />
      {manage && (
        <div className="grid md:grid-cols-2 gap-4 mb-4">
          <CodeBox label="Team code - for students" code={project.member_code} hint="Teammates register as Student, then “Join with code”." />
          {project.teacher_code && <CodeBox label="Teacher code - give only to your supervisor" code={project.teacher_code} hint="Lets a teacher see contribution, grade and take official vivas." />}
        </div>
      )}
      {manage && <InviteCard project={project} />}
      <div className="grid xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] gap-4">
        <Card>
          <CardHeader title={`${project.members.length} members`} icon="users" subtitle={project.teachers.length ? `Supervisor: ${project.teachers.map((t) => t.full_name).join(', ')}` : 'No supervisor has joined yet'} />
          <div className="p-2">
            {project.members.map((m) => (
              <div key={m.id} className="flex items-center gap-3 p-3 rounded-xl row-hover">
                <Avatar name={m.name} size={38} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap"><span className="font-semibold text-sm">{m.name}</span>{m.is_leader ? <Pill level="info">Leader</Pill> : null}{!m.has_account && <Pill level="medium" title="Added by the leader; links automatically when they register with this email or name">No account yet</Pill>}</div>
                  <div className="text-xs text-faint truncate">{m.role_in_team || 'Member'}{m.email ? ` · ${m.email}` : ''}</div>
                  {m.skills?.length > 0 && <div className="flex flex-wrap gap-1 mt-1.5">{m.skills.map((s) => <span key={s} className="chip !h-5">{s}</span>)}</div>}
                </div>
                {(manage || m.id === project.my_member_id) && <button className="icon-btn !w-8 !h-8" onClick={() => openMember(m)} aria-label={`Edit ${m.name}`}><Icon name="edit" size={14} /></button>}
                {manage && !m.is_leader && <button className="icon-btn !w-8 !h-8" onClick={() => remove(m)} aria-label={`Remove ${m.name}`}><Icon name="trash" size={14} /></button>}
              </div>
            ))}
          </div>
        </Card>
        {manage && (
          <Card>
            <CardHeader title="Project details" icon="gear" />
            <form className="p-5 space-y-3" onSubmit={saveProject}>
              <Field label="Title"><input className="input" required minLength={3} value={p.title} onChange={(e) => setP({ ...p, title: e.target.value })} /></Field>
              <Field label="Course"><input className="input" value={p.course} onChange={(e) => setP({ ...p, course: e.target.value })} /></Field>
              <Field label="Description"><textarea className="input" rows={3} value={p.description} onChange={(e) => setP({ ...p, description: e.target.value })} /></Field>
              <Field label="Deadline"><input className="input" type="date" value={p.deadline} onChange={(e) => setP({ ...p, deadline: e.target.value })} /></Field>
              <div className="flex justify-end"><Button>Save</Button></div>
            </form>
          </Card>
        )}
      </div>
      <Modal open={!!modal} onClose={() => setModal(null)} title={modal?.id ? `Edit ${modal.name}` : 'Add member'} subtitle={modal?.id ? undefined : 'Add teammates who have not registered yet - their account links when they join.'}
        footer={<><Button variant="ghost" onClick={() => setModal(null)}>Cancel</Button><Button form="mem-f">Save</Button></>}>
        <form id="mem-f" className="space-y-3" onSubmit={saveMember}>
          <Field label="Name"><input className="input" required minLength={2} value={f.name || ''} onChange={(e) => setF({ ...f, name: e.target.value })} /></Field>
          <Field label="Email"><input className="input" type="email" value={f.email || ''} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
          <Field label="Role in team"><input className="input" value={f.role_in_team || ''} onChange={(e) => setF({ ...f, role_in_team: e.target.value })} placeholder="Backend developer" /></Field>
          <Field label="Skills (comma separated)" hint="Helps the AI planner give the right tasks to the right person"><input className="input" value={f.skills || ''} onChange={(e) => setF({ ...f, skills: e.target.value })} placeholder="python, react, report writing" /></Field>
          <Field label="Other names / Git usernames" hint="e.g. ali-r, ali.raza@gmail.com - used to match Git commits"><input className="input" value={f.aliases || ''} onChange={(e) => setF({ ...f, aliases: e.target.value })} /></Field>
        </form>
      </Modal>
      {user.role === 'student' && !manage && <p className="text-xs text-faint mt-4">Only the team leader can add or remove members.</p>}
    </>
  );
}
