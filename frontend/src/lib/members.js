import { SERIES } from '../charts/charts.jsx';

// Colour follows the member (project order), never their rank. 5th+ members share a neutral colour.
export const colorOf = (project, memberId) => {
  const i = (project?.members || []).findIndex((m) => m.id === memberId);
  return i >= 0 && i < SERIES.length ? SERIES[i] : 'var(--s-na)';
};
export const levelTone = (level) => ({ Leading: 'info', 'Fair share': 'good', 'Below share': 'medium', 'Free-rider risk': 'high' }[level] || 'info');
export const crossTone = (c) => (c?.level === 'good' ? 'good' : c?.level === 'high' ? 'high' : c?.level === 'medium' ? 'medium' : 'info');
