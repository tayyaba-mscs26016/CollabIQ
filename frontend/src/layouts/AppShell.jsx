import { useState } from 'react';
import Icon from '../components/icons.jsx';
import { Avatar } from '../components/ui.jsx';
import Bell from '../components/Bell.jsx';
import { useApp } from '../context/AppContext.jsx';
import { go } from '../lib/route.js';

export const PROJECT_NAV = [
  ['Workspace', [['overview', 'Overview', 'home'], ['chat', 'Team Chat', 'chat'], ['tasks', 'Task Board', 'kanban'], ['timeline', 'Timeline', 'calendar'],
    ['meetings', 'Meetings', 'meeting'], ['files', 'Files & Git', 'file']]],
  ['AI insights', [['contribution', 'Contribution', 'chart'], ['predictions', 'Predictions', 'brain'], ['viva', 'Viva Room', 'mic'], ['copilot', 'Copilot', 'bot']]],
  ['Evaluation', [['milestones', 'Milestones', 'flag'], ['worklog', 'Work log', 'list'], ['grading', 'Grading', 'award'], ['originality', 'Originality', 'shield'], ['report', 'Progress report', 'printer', 'lead'], ['team', 'Team', 'users']]],
];

export default function AppShell({ project, page, children }) {
  const { user, logout, theme, setTheme, lang, setLang, t, ai } = useApp();
  const [mobile, setMobile] = useState(false);
  const [menu, setMenu] = useState(false);
  const [hideAiBanner, setHideAiBanner] = useState(() => { try { return sessionStorage.getItem('tv-ai-banner') === '1'; } catch { return false; } });
  const nav = (path) => { go(path); setMobile(false); };
  const all = PROJECT_NAV.flatMap(([, items]) => items);

  const sidebar = (
    <aside className="h-full w-[264px] flex flex-col border-r border-c" style={{ background: 'var(--surface-solid)' }}>
      <button className="h-16 flex items-center gap-3 px-5 shrink-0 text-left" onClick={() => nav('/')}>
        <div className="w-10 h-10 rounded-2xl grid place-items-center shrink-0" style={{ background: 'var(--grad)', boxShadow: '0 10px 22px -10px rgba(124,72,230,.8)' }}>
          <Icon name="logo" size={19} className="text-white" strokeWidth={2.1} />
        </div>
        <div className="leading-tight"><div className="font-display font-extrabold text-[16px]">Collab<span className="text-grad">IQ</span></div><div className="text-[10.5px] text-faint">{user.role === 'teacher' ? 'Supervisor console' : 'Team projects & vivas'}</div></div>
      </button>
      <nav className="flex-1 overflow-y-auto scroll-thin px-3 pb-4">
        <div className="mt-3">
          <a href="#/" onClick={(e) => { e.preventDefault(); nav('/'); }} className={`nav-item ${!project && page !== 'supervisor' && page !== 'ai' ? 'active' : ''}`}><Icon name="layers" size={18} />{t('My projects')}</a>
          {user.role === 'teacher' && <a href="#/supervisor" onClick={(e) => { e.preventDefault(); nav('/supervisor'); }} className={`nav-item ${page === 'supervisor' ? 'active' : ''}`}><Icon name="cap" size={18} />{t('Supervisor dashboard')}</a>}
        </div>
        {project && (
          <>
            <div className="mt-5 mx-1 p-3.5 rounded-2xl bg-grad-soft border" style={{ borderColor: 'color-mix(in srgb, var(--accent) 14%, transparent)' }}>
              <div className="text-[10.5px] font-bold uppercase tracking-[.14em]" style={{ color: 'var(--accent)' }}>Project</div>
              <div className="text-sm font-bold leading-snug mt-1 line-clamp-2">{project.title}</div>
              {project.is_demo ? <div className="text-[10.5px] mt-1 font-medium" style={{ color: 'var(--accent-2)' }}>Demo data</div> : null}
            </div>
            {PROJECT_NAV.map(([group, items]) => (
              <div key={group} className="mt-4">
                <div className="px-3 mb-1.5 text-[10.5px] font-bold uppercase tracking-[.14em] text-faint">{group}</div>
                {items.filter(([, , , who]) => !who || project.is_teacher || project.is_leader).map(([k, label, icon]) => (
                  <a key={k} href={`#/p/${project.id}/${k}`} onClick={(e) => { e.preventDefault(); nav(`/p/${project.id}/${k}`); }} className={`nav-item ${page === k ? 'active' : ''}`}>
                    <Icon name={icon} size={18} /><span className="truncate">{t(label)}</span>
                  </a>
                ))}
              </div>
            ))}
          </>
        )}
      </nav>
      <button onClick={() => nav('/ai')} title={ai?.gemini ? 'Gemini answers chat, vivas, reports and voice notes' : 'Connect Gemini for smarter vivas, voice notes and reports'} className={`m-3 px-3.5 py-3 rounded-2xl border text-xs text-left transition hover:brightness-[1.03] ${page === 'ai' ? 'border-[var(--border-strong)]' : 'border-c'}`} style={{ background: 'var(--grad-soft)' }}>
        <div className="font-semibold flex items-center gap-1.5"><Icon name="sparkles" size={13} />AI engine
          <span className="ml-auto inline-flex items-center gap-1 font-semibold" style={{ color: ai?.gemini ? 'var(--s-live)' : 'var(--s-comm)' }}><span className="w-1.5 h-1.5 rounded-full" style={{ background: 'currentColor' }} />{ai?.gemini ? 'Gemini on' : 'Offline AI'}</span></div>
        <p className="text-muted mt-0.5 truncate">{ai?.gemini ? (ai.models?.find((m) => m.id === ai.model)?.label || ai.model) : 'Connect Gemini →'}</p>
      </button>
    </aside>
  );

  const title = project ? (all.find(([k]) => k === page)?.[1] || 'Overview') : page === 'supervisor' ? 'Supervisor dashboard' : page === 'ai' ? 'AI settings' : 'My projects';
  return (
    <div className="app-bg h-full flex">
      <div className="hidden lg:block h-full shrink-0">{sidebar}</div>
      {mobile && (
        <div className="lg:hidden fixed inset-0 z-[900]">
          <div className="absolute inset-0 bg-black/50" onClick={() => setMobile(false)} />
          <div className="absolute left-0 top-0 h-full fade-in">{sidebar}</div>
        </div>
      )}
      <div className="flex-1 min-w-0 flex flex-col h-full">
        <header className="h-16 shrink-0 flex items-center gap-3 px-4 md:px-7 z-[500]" style={{ background: 'color-mix(in srgb, var(--bg) 80%, transparent)', backdropFilter: 'blur(16px)' }}>
          <div className="lg:hidden"><button className="icon-btn" onClick={() => setMobile(true)} aria-label="Open menu"><Icon name="menu" /></button></div>
          <div className="flex items-center gap-2 text-sm min-w-0">
            <span className="text-faint hidden sm:inline">{project ? project.title.split(' - ')[0].split(' (')[0] : 'CollabIQ'}</span>
            <Icon name="right" size={14} className="text-faint hidden sm:inline" />
            <span className="font-semibold truncate">{t(title)}</span>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <div className="hidden sm:flex p-1 rounded-xl border border-c" style={{ background: 'var(--surface-solid)' }} title={t('Language')}>
              {[['en', 'EN'], ['ur', 'اردو / Roman']].map(([v, l]) => (
                <button key={v} onClick={() => setLang(v)} className={`px-2.5 h-7 rounded-lg text-xs font-semibold ${lang === v ? 'text-white' : 'text-muted'}`} style={lang === v ? { background: 'var(--grad)' } : undefined}>{l}</button>
              ))}
            </div>
            <Bell />
            <button className="icon-btn" onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')} aria-label="Toggle theme"><Icon name={theme === 'dark' ? 'sun' : 'moon'} /></button>
            <div className="relative">
              <button className="flex items-center gap-2 pl-1 pr-2.5 h-10 rounded-xl border border-c" style={{ background: 'var(--surface-solid)' }} onClick={() => setMenu((m) => !m)}>
                <Avatar name={user.full_name} size={30} />
                <span className="hidden md:block text-left leading-tight"><span className="block text-[13px] font-semibold">{user.full_name}</span><span className="block text-[10.5px] text-faint capitalize">{user.role}{user.is_demo ? ' · demo' : ''}</span></span>
              </button>
              {menu && (
                <div className="absolute right-0 top-12 w-56 card p-1.5 z-50 fade-in" style={{ background: 'var(--surface-solid)' }} onMouseLeave={() => setMenu(false)}>
                  <div className="px-3 py-2 text-xs text-muted truncate">{user.email}</div>
                  <button className="w-full flex items-center gap-2.5 px-3 h-9 rounded-lg text-sm hover:bg-[var(--surface-2)] sm:hidden" onClick={() => setLang(lang === 'en' ? 'ur' : 'en')}><Icon name="globe" size={15} />{lang === 'en' ? 'Roman Urdu' : 'English'}</button>
                  <button className="w-full flex items-center gap-2.5 px-3 h-9 rounded-lg text-sm hover:bg-[var(--surface-2)]" onClick={() => { setMenu(false); nav('/ai'); }}><Icon name="sparkles" size={15} />{t('AI settings')}</button>
                  <button className="w-full flex items-center gap-2.5 px-3 h-9 rounded-lg text-sm hover:bg-[var(--surface-2)]" onClick={logout}><Icon name="logout" size={15} />{t('Sign out')}</button>
                </div>
              )}
            </div>
          </div>
        </header>
        <main className="flex-1 overflow-y-auto scroll-thin"><div className="max-w-[1400px] mx-auto px-4 md:px-8 pt-3 pb-10">
          {ai && !ai.gemini && ai.can_manage && page !== 'ai' && !hideAiBanner && (
            <div className="mb-6 rounded-2xl border px-4 py-3 flex flex-wrap items-center gap-3 no-print bg-grad-soft" style={{ borderColor: 'color-mix(in srgb, var(--accent) 20%, transparent)' }}>
              <span className="icon-tile w-9 h-9 text-white" style={{ background: 'var(--grad)' }}><Icon name="sparkles" size={17} /></span>
              <div className="flex-1 min-w-[220px] text-sm"><b>Connect Gemini</b> <span className="text-muted">- voice notes in Roman Urdu, smarter viva questions, Copilot answers and written reports. Takes one minute and is free.</span></div>
              <button className="btn btn-primary btn-sm" onClick={() => nav('/ai')}><Icon name="key" size={14} />Connect now</button>
              <button className="icon-btn" aria-label="Hide for now" onClick={() => { setHideAiBanner(true); try { sessionStorage.setItem('tv-ai-banner', '1'); } catch { /* ignore */ } }}><Icon name="x" size={16} /></button>
            </div>
          )}
          {children}
        </div></main>
      </div>
    </div>
  );
}
