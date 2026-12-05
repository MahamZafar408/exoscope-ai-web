import { useEffect, useState } from 'react';

export const ROUTES = ['analyze', 'guide', 'model', 'limits'];

const read = () => {
  const h = window.location.hash.replace(/^#\/?/, '');
  return ROUTES.includes(h) ? h : 'analyze';
};

/** Minimal hash router: #/analyze, #/guide, #/model, #/limits. */
export function useHashRoute() {
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const on = () => {
      setRoute(read());
      window.scrollTo({ top: 0 });
    };
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);
  return route;
}
