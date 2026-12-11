import { useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar, Button, Card, ErrorState, Field, Modal, PageHeader, Pill, Skeleton, fmtDay } from '../components/ui.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';
import { api } from '../services/api.js';

const COLS = [['todo', 'To do', 'var(--faint)'], ['doing', 'Doing', 'var(--c-blue)'], ['done', 'Done', 'var(--s-live)']];
const SRC = { chat: ['From chat', 'chat'], planner: ['AI plan', 'sparkles'], teacher: ['Teacher', 'cap'], meeting: ['From meeting', 'meeting'] };

function TaskForm({ project, initial, onSaved, onClose }) {
  const { toast } = useApp();
  const [f, setF] = useState({ title: initial?.title || '', description: initial?.description || '', assignee_id: initial?.assignee_id || '', due_date: initial?.due_date || '', status: initial?.status || 'todo' });
  const [busy, setBusy] = useState(false);
  const save = async (e) => {
    e.preventDefault(); setBusy(true);
    try {
      const body = { title: f.title, description: f.description || null, assignee_id: f.assignee_id ? +f.assignee_id : null, status: f.status };
      if (initial) await api.patch(`/api/projects/${project.id}/tasks/${initial.id}`, { ...body, due_date: f.due_date || null, clear_due: !f.due_date });
      else await api.post(`/api/projects/${project.id}/tasks`, { ...body, due_date: f.due_date || null });
      toast(initial ? 'Task updated' : 'Task added'); onSaved(); onClose();
    } catch (x) { toast(x.message, 'error'); } finally { setBusy(false); }
  };
  return (
    <form id="task-f" onSubmit={save} className="space-y-4">
      <Field label="Task"><input className="input" required minLength={2} maxLength={140} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
      <Field label="Details (optional)"><textarea className="input" rows={2} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
      <div className="grid grid-cols-3 gap-3">
        <Field label="Assigned to"><select className="select" value={f.assignee_id} onChange={(e) => setF({ ...f, assignee_id: e.target.value })}><option value="">Nobody</option>{project.members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select></Field>
        <Field label="Due date"><input className="input" type="date" value={f.due_date} onChange={(e) => setF({ ...f, due_date: e.target.value })} /></Field>
        <Field label="Status"><select className="select" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>{COLS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></Field>
      </div>
      <div className="flex justify-end gap-2 pt-1"><Button type="button" variant="ghost" onClick={onClose}>Cancel</Button><Button loading={busy}>{initial ? 'Save' : 'Add task'}</Button></div>
    </form>
  );
}

function Planner({ project, onApplied, onClose }) {
  const { toast } = useApp();
  const [desc, setDesc] = useState(project.description || '');
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const preview = async () => {
    setBusy(true);
    try { setPlan(await api.post(`/api/projects/${project.id}/plan`, { description: desc })); } catch (x) { toast(x.message, 'error'); } finally { setBusy(false); }
  };
  const apply = async () => {
    setBusy(true);
    try {
      const r = await api.post(`/api/projects/${project.id}/plan`, { apply: true, tasks: plan.tasks.filter((t) => t.keep !== false).map(({ title, assignee_id, due_date }) => ({ title, assignee_id, due_date })) });
      toast(`${r.added} tasks added to the board`); onApplied(); onClose();
    } catch (x) { toast(x.message, 'error'); } finally { setBusy(false); }
  };
  const upd = (i, k, v) => setPlan((p) => ({ ...p, tasks: p.tasks.map((t, j) => (j === i ? { ...t, [k]: v } : t)) }));
  return (
    <div className="space-y-4">
      <Field label="What are you building?" hint="The AI breaks it into tasks and assigns each one by skills (from the Team page) and workload.">
        <textarea className="input" rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} />
      </Field>
      <Button variant="ghost" icon="sparkles" loading={busy && !plan} onClick={preview}>{plan ? 'Plan again' : 'Suggest a plan'}</Button>
      {plan && (
        <div>
          <div className="text-xs text-faint mb-2">Method: {plan.method === 'gemini' ? 'Gemini AI' : 'built-in template planner'}{plan.note ? ` · ${plan.note}` : ''}. Untick or reassign anything before adding.</div>
          <div className="space-y-2 max-h-80 overflow-y-auto scroll-thin pr-1">
            {plan.tasks.map((t, i) => (
              <div key={i} className={`grid grid-cols-[20px_1fr_140px_130px] gap-2 items-center ${t.keep === false ? 'opacity-40' : ''}`}>
                <input type="checkbox" checked={t.keep !== false} onChange={(e) => upd(i, 'keep', e.target.checked)} aria-label="Keep task" />
                <div className="min-w-0"><input className="input !h-8 !text-xs" value={t.title} onChange={(e) => upd(i, 'title', e.target.value)} /><div className="text-[10.5px] text-faint mt-0.5 truncate">{t.why}</div></div>
                <select className="select !h-8 !text-xs" value={t.assignee_id || ''} onChange={(e) => upd(i, 'assignee_id', e.target.value ? +e.target.value : null)}><option value="">Nobody</option>{project.members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}</select>
                <input type="date" className="input !h-8 !text-xs" value={t.due_date || ''} onChange={(e) => upd(i, 'due_date', e.target.value || null)} />
              </div>
            ))}
          </div>
          <div className="flex justify-end mt-4"><Button icon="check" loading={busy} onClick={apply}>Add {plan.tasks.filter((t) => t.keep !== false).length} tasks</Button></div>
        </div>
      )}
    </div>
  );
}

export default function Tasks({ project }) {
  const { t, toast, user } = useApp();
  const list = useFetch(`/api/projects/${project.id}/tasks`);
  const [who, setWho] = useState('all');
  const [modal, setModal] = useState(null);
  const [drag, setDrag] = useState(null);
  const [hot, setHot] = useState(null);
  const canPlan = project.is_leader || project.is_teacher;

  const move = async (task, status) => {
    if (task.status === status) return;
    list.setData((d) => d.map((x) => (x.id === task.id ? { ...x, status } : x)));
    try { await api.patch(`/api/projects/${project.id}/tasks/${task.id}`, { status }); list.reload(true); }
    catch (x) { toast(x.message, 'error'); list.reload(true); }
  };
  const remove = async (task) => {
    try { await api.del(`/api/projects/${project.id}/tasks/${task.id}`); toast('Task deleted', 'info'); list.reload(true); } catch (x) { toast(x.message, 'error'); }
  };
  const tasks = (list.data || []).filter((x) => who === 'all' || (who === 'me' ? x.assignee_id === project.my_member_id : who === 'none' ? !x.assignee_id : x.assignee_id === +who));

  return (
    <>
      <PageHeader title={t('Task Board')} subtitle="Drag cards between columns. Finishing tasks on time counts towards each member’s delivery score."
        actions={<>
          <select className="select !w-auto !h-10" value={who} onChange={(e) => setWho(e.target.value)} aria-label="Filter by member">
            <option value="all">Everyone</option>{project.my_member_id && <option value="me">My tasks</option>}<option value="none">Unassigned</option>
            {project.members.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
          {canPlan && <Button variant="ghost" icon="sparkles" onClick={() => setModal({ plan: true })}>AI planner</Button>}
          {(project.my_member_id || user.role === 'teacher') && <Button icon="plus" onClick={() => setModal({ task: null })}>{t('Add task')}</Button>}
        </>} />
      {list.error && <Card><ErrorState message={list.error} onRetry={list.reload} /></Card>}
      <div className="grid md:grid-cols-3 gap-4">
        {COLS.map(([st, label, color]) => {
          const col = tasks.filter((x) => x.status === st);
          return (
            <div key={st} className={`card p-3 kcol ${hot === st ? 'drop-hot' : ''}`} onDragOver={(e) => { e.preventDefault(); setHot(st); }} onDragLeave={() => setHot(null)}
              onDrop={(e) => { e.preventDefault(); setHot(null); if (drag) move(drag, st); setDrag(null); }}>
              <div className="flex items-center gap-2 px-2 pb-3"><span className="w-2 h-2 rounded-full" style={{ background: color }} /><span className="font-semibold text-sm">{t(label)}</span><span className="chip !h-5 ml-auto">{col.length}</span></div>
              <div className="space-y-2">
                {!list.data && <Skeleton className="h-20" />}
                {col.map((x) => (
                  <div key={x.id} draggable onDragStart={() => setDrag(x)} onDragEnd={() => setDrag(null)}
                    className="rounded-xl border border-c p-3 cursor-grab active:cursor-grabbing hover:border-[var(--border-strong)] transition-all" style={{ background: 'var(--surface-solid)' }}>
                    <div className="flex items-start gap-2">
                      <button className="text-left text-sm font-medium flex-1 leading-snug" onClick={() => setModal({ task: x })}>{x.title}</button>
                      <button className="text-faint hover:text-[var(--danger)]" onClick={() => remove(x)} aria-label="Delete task"><Icon name="trash" size={14} /></button>
                    </div>
                    <div className="flex items-center gap-2 mt-2.5 flex-wrap">
                      {x.assignee_name ? <span className="flex items-center gap-1.5 text-xs text-muted"><Avatar name={x.assignee_name} size={20} />{x.assignee_name.split(' ')[0]}</span> : <span className="text-xs text-faint">Unassigned</span>}
                      {x.due_date && <span className="text-[11px] text-faint flex items-center gap-1"><Icon name="clock" size={11} />{fmtDay(x.due_date)}</span>}
                      {x.overdue && <Pill level="high">Overdue</Pill>}
                      {x.late && <Pill level="medium">Done late</Pill>}
                      {SRC[x.source] && <span className="ml-auto text-[10.5px] text-faint flex items-center gap-1"><Icon name={SRC[x.source][1]} size={11} />{SRC[x.source][0]}</span>}
                    </div>
                    <div className="flex gap-1 mt-2 md:hidden">
                      {COLS.filter(([s]) => s !== st).map(([s, l]) => <button key={s} className="chip chip-btn !h-6" onClick={() => move(x, s)}>→ {l}</button>)}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
      <Modal open={!!modal && 'task' in modal} onClose={() => setModal(null)} title={modal?.task ? 'Edit task' : 'New task'}>
        {modal && 'task' in modal && <TaskForm project={project} initial={modal.task} onSaved={() => list.reload(true)} onClose={() => setModal(null)} />}
      </Modal>
      <Modal open={!!modal?.plan} onClose={() => setModal(null)} title="AI project planner" subtitle="Breaks the project into tasks and suggests who should do each one" width="max-w-3xl">
        {modal?.plan && <Planner project={project} onApplied={() => list.reload(true)} onClose={() => setModal(null)} />}
      </Modal>
    </>
  );
}
