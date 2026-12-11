import { useState } from 'react';
import Icon from '../components/icons.jsx';
import { Button, Card, CardHeader, PageHeader, Pill } from '../components/ui.jsx';
import { useApp, useFetch } from '../context/AppContext.jsx';
import { api } from '../services/api.js';

const USES = [
  ['mic', 'Voice notes', 'Writes down what students say in English or Roman Urdu, then finds tasks in it.'],
  ['cap', 'Viva examiner', 'Writes fresh questions from each student’s own files and marks answers like a teacher.'],
  ['bot', 'Copilot', 'Answers any question about the project in English or Roman Urdu.'],
  ['printer', 'Progress report', 'Writes the weekly summary and recommendations for the supervisor.'],
];

function ShareCard() {
  const info = useFetch('/api/server/info');
  const { toast } = useApp();
  const d = info.data;
  if (!d) return null;
  const copy = (u) => { navigator.clipboard?.writeText(u).then(() => toast('Link copied', 'success')).catch(() => {}); };
  return (
    <Card>
      <CardHeader title="Use CollabIQ on other devices" subtitle="Teammates on the same WiFi open this link on their laptop or phone" icon="globe" />
      <div className="p-5 pt-4 space-y-3 text-sm">
        {d.lan_url ? (
          <div className="flex items-center gap-2">
            <code className="flex-1 px-3 py-2.5 rounded-xl surface-2 border border-c tnum truncate">{d.lan_url}</code>
            <button className="icon-btn" onClick={() => copy(d.lan_url)} aria-label="Copy link"><Icon name="copy2" size={16} /></button>
          </div>
        ) : <p className="text-muted">This computer is not connected to a WiFi / LAN network right now.</p>}
        {d.https && <p className="text-xs text-muted leading-relaxed">The first time, the browser says the connection is “not private” (the certificate is made by this laptop, not bought). Click <b>Advanced → Continue</b>. This secure link is what lets the microphone work on other devices.</p>}
        <p className="text-xs text-faint">CollabIQ runs on this computer, so keep it on and the CollabIQ window open while others use it.</p>
      </div>
    </Card>
  );
}

export default function AISettings() {
  const { ai, setAi, toast, user } = useApp();
  const [key, setKey] = useState('');
  const [model, setModel] = useState(ai?.model || 'gemini-flash-latest');
  const [busy, setBusy] = useState(null);
  const [result, setResult] = useState(null);

  const save = async (e) => {
    e.preventDefault();
    setBusy('save'); setResult(null);
    try {
      const r = await api.put('/api/ai/key', { key: key.trim(), model });
      setAi(r); setKey(''); setResult({ ok: true, message: r.message }); toast(r.message, 'success');
    } catch (x) { setResult({ ok: false, message: x.message }); } finally { setBusy(null); }
  };
  const test = async () => {
    setBusy('test'); setResult(null);
    try { const r = await api.post('/api/ai/test'); setResult(r); } catch (x) { setResult({ ok: false, message: x.message }); } finally { setBusy(null); }
  };
  const pickModel = async (m) => {
    setModel(m);
    if (!ai?.gemini) return;
    try { setAi(await api.put('/api/ai/model', { model: m })); toast('Model changed', 'success'); } catch (x) { toast(x.message, 'error'); }
  };
  const remove = async () => {
    setBusy('remove');
    try { setAi(await api.del('/api/ai/key')); setResult(null); toast('Gemini disconnected - the built-in AI is used now', 'info'); } catch (x) { toast(x.message, 'error'); } finally { setBusy(null); }
  };

  return (
    <>
      <PageHeader eyebrow="AI engine" title="AI settings" subtitle="CollabIQ always works with its built-in models. Connect Google Gemini to make every AI feature smarter - free for student use." />
      <div className="grid xl:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] gap-4">
        <div className="space-y-4">
          <Card>
            <CardHeader title="Google Gemini" icon="sparkles"
              subtitle={ai?.gemini ? `Connected · key ${ai.key_hint}` : 'Not connected - the offline built-in AI is used'}
              action={<Pill level={ai?.gemini ? 'good' : 'medium'}>{ai?.gemini ? 'Connected' : 'Offline AI'}</Pill>} />
            <div className="p-5 pt-4 space-y-5">
              <div>
                <div className="text-xs font-semibold text-muted mb-2">Model</div>
                <div className="grid sm:grid-cols-2 gap-2">
                  {(ai?.models || []).map((m) => (
                    <button key={m.id} type="button" disabled={!ai?.can_manage} onClick={() => pickModel(m.id)}
                      className={`text-left rounded-xl border px-3.5 py-3 transition ${model === m.id ? 'border-[var(--c-cyan)]' : 'border-c hover:border-[var(--border-strong)]'}`}
                      style={model === m.id ? { background: 'color-mix(in srgb, var(--c-cyan) 8%, transparent)' } : undefined}>
                      <div className="text-sm font-semibold flex items-center gap-2">{m.label}{model === m.id && <Icon name="check" size={14} style={{ color: 'var(--c-cyan)' }} />}</div>
                      <div className="text-xs text-muted mt-0.5">{m.hint}</div>
                    </button>
                  ))}
                </div>
              </div>

              {ai?.can_manage ? (
                <form onSubmit={save} className="space-y-2">
                  <label className="text-xs font-semibold text-muted" htmlFor="gkey">{ai?.gemini ? 'Replace the API key' : 'Paste your Gemini API key'}</label>
                  <div className="flex gap-2">
                    <input id="gkey" className="input !h-11 font-mono" type="password" autoComplete="off" spellCheck={false} value={key} onChange={(e) => setKey(e.target.value)} placeholder="AQ.… or AIza…" />
                    <Button className="!h-11" icon="key" loading={busy === 'save'} disabled={key.trim().length < 20}>Connect</Button>
                  </div>
                  <p className="text-xs text-faint">The key is tested first, then saved only in <code>backend/.env</code> on this computer. It is never shown again or sent to anyone’s browser.</p>
                </form>
              ) : (
                <p className="text-sm text-muted">Only the teacher, or someone using the computer that runs CollabIQ, can connect Gemini.</p>
              )}

              {ai?.gemini && (
                <div className="flex flex-wrap gap-2">
                  <Button variant="ghost" icon="refresh" loading={busy === 'test'} onClick={test}>Test speed</Button>
                  {ai?.can_manage && <Button variant="danger" icon="trash" loading={busy === 'remove'} onClick={remove}>Disconnect</Button>}
                </div>
              )}
              {result && (
                <div className="rounded-xl px-3.5 py-2.5 text-sm flex items-start gap-2" role="status"
                  style={{ background: `color-mix(in srgb, ${result.ok ? 'var(--s-live)' : 'var(--danger)'} 10%, transparent)`, color: result.ok ? 'var(--s-live)' : 'var(--danger)' }}>
                  <Icon name={result.ok ? 'check' : 'alert'} size={16} className="mt-0.5 shrink-0" />{result.message}
                </div>
              )}
            </div>
          </Card>

          {ai?.can_manage && !ai?.gemini && (
            <Card>
              <CardHeader title="Get a free key (1 minute)" icon="key" />
              <ol className="p-5 pt-4 space-y-2.5 text-sm list-decimal pl-10">
                <li>Open <a className="font-semibold underline" href="https://aistudio.google.com/app/apikey" target="_blank" rel="noreferrer">aistudio.google.com/app/apikey</a> and sign in with your Google account.</li>
                <li>Click <b>Create API key</b> and copy it (it starts with <code>AQ.</code> or <code>AIza</code>).</li>
                <li>Paste it above and click <b>Connect</b>. CollabIQ checks it before saving.</li>
              </ol>
              <p className="px-5 pb-5 text-xs text-faint">Keep the key private: don’t post it in chat, screenshots or GitHub.</p>
            </Card>
          )}
        </div>

        <div className="space-y-4">
          <Card>
            <CardHeader title="What Gemini powers" icon="bot" />
            <div className="p-5 pt-4 space-y-3">
              {USES.map(([icon, title, text]) => (
                <div key={title} className="flex gap-3">
                  <span className="w-8 h-8 rounded-lg grid place-items-center surface-2 border border-c shrink-0" style={{ color: 'var(--c-cyan)' }}><Icon name={icon} size={15} /></span>
                  <div><div className="text-sm font-semibold">{title}</div><div className="text-xs text-muted">{text}</div></div>
                </div>
              ))}
              <p className="text-xs text-faint pt-1">If Gemini is busy or the internet is down, every feature falls back to the built-in AI automatically.</p>
            </div>
          </Card>
          {user && <ShareCard />}
        </div>
      </div>
    </>
  );
}
