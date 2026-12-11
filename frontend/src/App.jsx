import { useEffect, useRef, useState } from 'react';
import { AppProvider, useApp, useFetch } from './context/AppContext.jsx';
import AppShell from './layouts/AppShell.jsx';
import Icon from './components/icons.jsx';
import { ErrorState, Skeleton } from './components/ui.jsx';
import { go, useRoute } from './lib/route.js';
import { clearPendingInvite, pendingInvite, savePendingInvite } from './lib/invite.js';
import { api } from './services/api.js';
import Login from './pages/Login.jsx';
import Projects from './pages/Projects.jsx';
import Supervisor from './pages/Supervisor.jsx';
import Overview from './pages/Overview.jsx';
import Chat from './pages/Chat.jsx';
import Tasks from './pages/Tasks.jsx';
import Files from './pages/Files.jsx';
import Contribution from './pages/Contribution.jsx';
import Viva from './pages/Viva.jsx';
import Copilot from './pages/Copilot.jsx';
import Milestones from './pages/Milestones.jsx';
import Grading from './pages/Grading.jsx';
import Team from './pages/Team.jsx';
import Originality from './pages/Originality.jsx';
import Report from './pages/Report.jsx';
import AISettings from './pages/AISettings.jsx';
import Timeline from './pages/Timeline.jsx';
import Meetings from './pages/Meetings.jsx';
import Predictions from './pages/Predictions.jsx';
import WorkLog from './pages/WorkLog.jsx';

function Toasts() {
  const { toasts } = useApp();
  return (
    <div className="fixed bottom-5 right-5 z-[2000] flex flex-col gap-2 w-[min(380px,calc(100vw-40px))]" aria-live="polite">
      {toasts.map((t) => {
        const c = t.kind === 'error' ? 'var(--danger)' : t.kind === 'info' ? 'var(--series-1)' : 'var(--s-live)';
        return (
          <div key={t.id} className="card toast-in px-4 py-3 flex items-start gap-3 shadow-2xl" style={{ background: 'var(--surface-solid)', borderColor: `color-mix(in srgb, ${c} 40%, transparent)` }}>
            <Icon name={t.kind === 'error' ? 'alert' : 'check'} size={17} style={{ color: c, marginTop: 1 }} />
            <span className="text-sm">{t.message}</span>
          </div>
        );
      })}
    </div>
  );
}

function Boot() {
  return (
    <div className="min-h-screen grid place-items-center app-bg">
      <div className="flex flex-col items-center gap-4">
        <div className="w-14 h-14 rounded-2xl grid place-items-center shadow-xl pulse-soft" style={{ background: 'var(--grad)' }}><Icon name="logo" size={26} className="text-white" strokeWidth={2.1} /></div>
        <Skeleton className="h-3 w-40" />
      </div>
    </div>
  );
}

const PAGES = { overview: Overview, chat: Chat, tasks: Tasks, files: Files, contribution: Contribution, viva: Viva, copilot: Copilot,
  milestones: Milestones, grading: Grading, team: Team, originality: Originality, report: Report,
  timeline: Timeline, meetings: Meetings, predictions: Predictions, worklog: WorkLog };

function ProjectRoutes({ pid, page }) {
  const proj = useFetch(`/api/projects/${pid}`, [pid]);
  const Page = PAGES[page] || Overview;
  useEffect(() => { if (proj.data) document.title = `${proj.data.title.split(' - ')[0]} · CollabIQ`; }, [proj.data]);
  if (proj.error) return <AppShell page={page}><ErrorState message={proj.error} onRetry={() => go('/')} /></AppShell>;
  if (!proj.data) return <AppShell page={page}><div className="grid grid-cols-2 xl:grid-cols-4 gap-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-28" />)}<Skeleton className="h-80 col-span-2 xl:col-span-4" /></div></AppShell>;
  return (
    <AppShell project={proj.data} page={PAGES[page] ? page : 'overview'}>
      <div key={page} className="fade-in"><Page project={proj.data} reloadProject={proj.reload} /></div>
    </AppShell>
  );
}

// Opened an invite link and now signed in: join the project, then open it.
function JoinPending({ code, onDone }) {
  const { toast } = useApp();
  const ran = useRef(false);
  useEffect(() => {
    if (ran.current) return; ran.current = true;
    (async () => {
      try {
        const p = await api.post('/api/projects/join', { code });
        clearPendingInvite(); toast(`You joined ${p.title}`); go(`/p/${p.id}/overview`);
      } catch (e) { clearPendingInvite(); toast(e.message, 'error'); go('/'); }
      onDone();
    })();
  }, [code, onDone, toast]);
  return <Boot />;
}

function Routes() {
  const { user, booting } = useApp();
  const parts = useRoute();
  const [, bump] = useState(0);
  const isJoin = parts[0] === 'join' && parts[1];
  useEffect(() => { if (isJoin) { savePendingInvite(parts[1]); go('/'); } }, [isJoin, parts]);
  if (booting || isJoin) return <Boot />;
  if (!user) return <Login />;
  const invite = pendingInvite();
  if (invite) return <JoinPending code={invite} onDone={() => bump((x) => x + 1)} />;
  if (parts[0] === 'p' && parts[1]) return <ProjectRoutes pid={parts[1]} page={parts[2] || 'overview'} />;
  if (parts[0] === 'ai') return <AppShell page="ai"><div className="fade-in"><AISettings /></div></AppShell>;
  if (parts[0] === 'supervisor' && user.role === 'teacher') return <AppShell page="supervisor"><div className="fade-in"><Supervisor /></div></AppShell>;
  return <AppShell page="projects"><div className="fade-in"><Projects /></div></AppShell>;
}

export default function App() {
  return <AppProvider><Routes /><Toasts /></AppProvider>;
}
