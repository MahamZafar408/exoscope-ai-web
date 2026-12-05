import { CircleAlert, CircleCheck, Info, TriangleAlert } from 'lucide-react';

const ICONS = { error: CircleAlert, warn: TriangleAlert, info: Info, ok: CircleCheck };

export default function Alert({ kind = 'info', children, title }) {
  const Icon = ICONS[kind];
  return (
    <div className={`alert alert--${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      <Icon size={20} />
      <div>
        {title && <strong style={{ display: 'block', marginBottom: 2 }}>{title}</strong>}
        <p>{children}</p>
      </div>
    </div>
  );
}
