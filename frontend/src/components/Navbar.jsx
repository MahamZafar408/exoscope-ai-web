import { useState } from 'react';
import { Menu, X } from 'lucide-react';
import Logo from './Logo';

const LINKS = [
  ['analyze', 'Analyze'],
  ['guide', 'How it works'],
  ['model', 'Model card'],
  ['limits', 'Limitations'],
];

export default function Navbar({ route }) {
  const [open, setOpen] = useState(false);
  return (
    <header className="nav">
      <div className="container nav__inner">
        <a className="brand" href="#/analyze" aria-label="ExoScope AI home">
          <Logo />
          <span>ExoScope AI<small>PLANET-CANDIDATE VETTING</small></span>
        </a>
        <button className="nav__toggle" type="button" aria-label="Toggle menu" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? <X size={20} /> : <Menu size={20} />}
        </button>
        <nav className={`nav__links${open ? ' nav__links--open' : ''}`} aria-label="Main">
          {LINKS.map(([key, label]) => (
            <a key={key} href={`#/${key}`} className={`nav__link${route === key ? ' nav__link--active' : ''}`} onClick={() => setOpen(false)}>
              {label}
            </a>
          ))}
        </nav>
      </div>
    </header>
  );
}
