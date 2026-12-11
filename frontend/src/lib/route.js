import { useEffect, useState } from 'react';

// Tiny hash router: #/projects/3/chat -> ['projects', '3', 'chat']
export function useRoute() {
  const parse = () => window.location.hash.replace(/^#\/?/, '').split('?')[0].split('/').filter(Boolean);
  const [parts, setParts] = useState(parse);
  useEffect(() => {
    const on = () => setParts(parse());
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);
  return parts;
}
export const go = (path) => { window.location.hash = path.startsWith('#') ? path : `#${path}`; };
