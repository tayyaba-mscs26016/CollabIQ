import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, getToken, setToken } from '../services/api.js';
import { makeT, setDomLang } from '../lib/i18n.js';

const Ctx = createContext(null);
export const useApp = () => useContext(Ctx);

const read = (k, d) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return d; } };
const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* storage unavailable */ } };

export function AppProvider({ children }) {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(true);
  const [theme, setTheme] = useState(() => read('tv-theme2', 'light'));
  const [lang, setLang] = useState(() => read('tv-lang', 'en'));
  const [toasts, setToasts] = useState([]);
  const [ai, setAi] = useState(null);

  useEffect(() => { document.documentElement.classList.toggle('dark', theme === 'dark'); write('tv-theme2', theme); }, [theme]);
  useEffect(() => { write('tv-lang', lang); setDomLang(lang); }, [lang]);

  const toast = useCallback((message, kind = 'success') => {
    const id = Math.random().toString(36).slice(2);
    setToasts((t) => [...t, { id, message, kind }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4500);
  }, []);

  useEffect(() => {
    if (!getToken()) { setBooting(false); return; }
    api.get('/api/auth/me').then(setUser).catch(() => setToken(null)).finally(() => setBooting(false));
  }, []);
  useEffect(() => {
    const out = () => setUser(null);
    window.addEventListener('tv-logout', out);
    return () => window.removeEventListener('tv-logout', out);
  }, []);
  const refreshAi = useCallback(() => api.get('/api/ai/status').then(setAi).catch(() => setAi(null)), []);
  useEffect(() => { if (user) refreshAi(); }, [user, refreshAi]);

  const login = (res) => { setToken(res.access_token); setUser(res.user); window.location.hash = '#/'; };
  const logout = () => { setToken(null); setUser(null); window.location.hash = ''; };
  const t = useMemo(() => makeT(lang), [lang]);

  const value = useMemo(() => ({ user, setUser, booting, theme, setTheme, lang, setLang, t, toast, toasts, login, logout, ai, setAi, refreshAi }),
    [user, booting, theme, lang, t, toast, toasts, ai, refreshAi]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useFetch(path, deps = [], { poll } = {}) {
  const [state, setState] = useState({ data: null, loading: !!path, error: null });
  const load = useCallback(async (silent = false) => {
    if (!path) return;
    if (!silent) setState((s) => ({ ...s, loading: true, error: null }));
    try { const data = await api.get(path); setState({ data, loading: false, error: null }); }
    catch (e) { setState((s) => ({ data: silent ? s.data : null, loading: false, error: e.message })); }
  }, [path]);
  useEffect(() => { load(); }, [load, ...deps]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!poll) return undefined; const t = setInterval(() => load(true), poll); return () => clearInterval(t); }, [load, poll]);
  return { ...state, reload: load, setData: (d) => setState((s) => ({ ...s, data: typeof d === 'function' ? d(s.data) : d })) };
}
