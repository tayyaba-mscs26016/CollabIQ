import { useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, Empty, ErrorState, Field, Modal, PageHeader, Pill, Skeleton, ago, fmtDay } from '../components/ui.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';
import { api } from '../services/api.js';
import { Uploader } from './Files.jsx';

function Review({ project, sub, onDone }) {
  const { toast } = useApp();
  const [f, setF] = useState({ marks: sub.marks ?? '', feedback: sub.feedback || '' });
  const save = async () => {
    try { await api.put(`/api/projects/${project.id}/submissions/${sub.id}/review`, { marks: f.marks === '' ? null : +f.marks, feedback: f.feedback || null }); toast('Review saved'); onDone(); }
    catch (x) { toast(x.message, 'error'); }
  };
  return (
    <div className="grid sm:grid-cols-[100px_1fr_auto] gap-2 mt-2">
      <input className="input !h-9" type="number" min={0} step="0.5" placeholder="Marks" value={f.marks} onChange={(e) => setF({ ...f, marks: e.target.value })} aria-label="Marks" />
      <input className="input !h-9" placeholder="Feedback for the team" value={f.feedback} onChange={(e) => setF({ ...f, feedback: e.target.value })} aria-label="Feedback" />
      <Button size="sm" className="!h-9" onClick={save}>Save review</Button>
    </div>
  );
}

export default function Milestones({ project }) {
  const { toast } = useApp();
  const list = useFetch(`/api/projects/${project.id}/milestones`);
  const [modal, setModal] = useState(null);
  const [form, setForm] = useState({ title: '', description: '', due_date: '', component_key: '' });
  const [upload, setUpload] = useState(null);
  const manage = project.is_leader || project.is_teacher;
  const today = new Date().toISOString().slice(0, 10);
  const rubric = ['proposal', 'mid', 'final'];

  const save = async (e) => {
    e.preventDefault();
    const body = { ...form, due_date: form.due_date || null, component_key: form.component_key || null, description: form.description || null };
    try {
      if (modal.id) await api.patch(`/api/projects/${project.id}/milestones/${modal.id}`, body); else await api.post(`/api/projects/${project.id}/milestones`, body);
      toast('Milestone saved'); setModal(null); list.reload(true);
    } catch (x) { toast(x.message, 'error'); }
  };
  const openEdit = (m) => { setForm({ title: m?.title || '', description: m?.description || '', due_date: m?.due_date || '', component_key: m?.component_key || '' }); setModal(m || {}); };

  return (
    <>
      <PageHeader title="Milestones" subtitle="Proposal, mid and final submissions. Teacher marks here pre-fill the matching rubric items in Grading."
        actions={manage && <Button icon="plus" onClick={() => openEdit(null)}>Add milestone</Button>} />
      {list.error && <Card><ErrorState message={list.error} onRetry={list.reload} /></Card>}
      {!list.data && !list.error && <Skeleton className="h-64" />}
      {list.data?.length === 0 && <Card><Empty icon="flag" title="No milestones" /></Card>}
      <div className="relative pl-6 space-y-4">
        {list.data?.length > 0 && <div className="absolute left-[9px] top-3 bottom-3 w-px" style={{ background: 'var(--border-strong)' }} />}
        {list.data?.map((m) => {
          const past = m.due_date && m.due_date < today;
          const reviewed = m.submissions.some((s) => s.status === 'reviewed');
          const color = reviewed ? 'var(--s-live)' : past ? 'var(--s-comm)' : 'var(--c-blue)';
          return (
            <div key={m.id} className="relative">
              <span className="absolute -left-6 top-5 w-[19px] h-[19px] rounded-full border-4" style={{ borderColor: 'var(--bg)', background: color }} />
              <Card className="p-5">
                <div className="flex items-start gap-3 flex-wrap">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap"><h3 className="font-display font-semibold">{m.title}</h3>
                      {m.component_key && <span className="chip">Rubric: {m.component_key}</span>}
                      <Pill level={reviewed ? 'good' : past ? 'medium' : 'info'}>{reviewed ? 'Reviewed' : m.submissions.length ? 'Submitted' : past ? 'Past due' : 'Upcoming'}</Pill></div>
                    <p className="text-xs text-faint mt-1">{m.due_date ? `Due ${fmtDay(m.due_date)}` : 'No due date'}{m.description ? ` · ${m.description}` : ''}</p>
                  </div>
                  {project.my_member_id && <Button size="sm" variant="ghost" icon="upload" onClick={() => setUpload(m)}>Submit</Button>}
                  {manage && <button className="icon-btn !w-8 !h-8" onClick={() => openEdit(m)} aria-label="Edit milestone"><Icon name="edit" size={14} /></button>}
                </div>
                {m.submissions.length > 0 && (
                  <div className="mt-4 space-y-3">
                    {m.submissions.map((s) => (
                      <div key={s.id} className="rounded-xl surface-2 border border-c p-3">
                        <div className="flex items-center gap-2 text-sm flex-wrap">
                          <Icon name="file" size={15} className="text-faint" /><span className="font-medium">{s.filename || s.note || 'Submission'}</span>
                          {s.member_name && <span className="text-xs text-faint flex items-center gap-1"><Avatar name={s.member_name} size={16} />{s.member_name} · {ago(s.submitted_at)}</span>}
                          {s.marks != null && <span className="ml-auto font-display font-semibold tnum">{s.marks} marks</span>}
                        </div>
                        {s.feedback && <p className="text-xs text-muted mt-1.5 flex gap-1.5"><Icon name="cap" size={13} />{s.feedback}{s.reviewer ? ` - ${s.reviewer}` : ''}</p>}
                        {project.is_teacher && <Review project={project} sub={s} onDone={() => list.reload(true)} />}
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          );
        })}
      </div>
      <Modal open={!!modal} onClose={() => setModal(null)} title={modal?.id ? 'Edit milestone' : 'New milestone'}
        footer={<><Button variant="ghost" onClick={() => setModal(null)}>Cancel</Button><Button form="ms-f">Save</Button></>}>
        <form id="ms-f" onSubmit={save} className="space-y-4">
          <Field label="Title"><input className="input" required minLength={2} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
          <Field label="Description"><input className="input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Due date"><input className="input" type="date" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} /></Field>
            <Field label="Feeds rubric item" hint="Marks pre-fill this grading column"><select className="select" value={form.component_key} onChange={(e) => setForm({ ...form, component_key: e.target.value })}><option value="">None</option>{rubric.map((r) => <option key={r}>{r}</option>)}</select></Field>
          </div>
        </form>
      </Modal>
      <Modal open={!!upload} onClose={() => setUpload(null)} title={`Submit: ${upload?.title}`} subtitle="The file is also added to Files, so the viva can use it.">
        {upload && <Uploader project={project} milestoneId={upload.id} compact onDone={() => { setUpload(null); list.reload(true); }} />}
      </Modal>
    </>
  );
}
