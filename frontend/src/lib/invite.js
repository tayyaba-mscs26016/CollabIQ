// Invite links look like  https://<host>/#/join/<CODE>. The code is kept until the visitor has signed in,
// then the app joins the project for them.
const KEY = 'tv-join';

export function pendingInvite() {
  try { return localStorage.getItem(KEY); } catch { return null; }
}
export function savePendingInvite(code) {
  try { localStorage.setItem(KEY, String(code).trim().toUpperCase().slice(0, 12)); } catch { /* storage blocked */ }
}
export function clearPendingInvite() {
  try { localStorage.removeItem(KEY); } catch { /* ignore */ }
}
export const inviteLink = (base, code) => `${base.replace(/\/+$/, '')}/#/join/${code}`;

export async function copyText(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch { /* http pages have no clipboard API */ }
  const ta = document.createElement('textarea');
  ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
  document.body.appendChild(ta); ta.select();
  let ok = false;
  try { ok = document.execCommand('copy'); } catch { ok = false; }
  ta.remove();
  return ok;
}
