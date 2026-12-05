import { TriangleAlert } from 'lucide-react';

/** Permanent (not dismissible) banner while the placeholder model is active. */
export default function DemoBanner({ text }) {
  if (!text) return null;
  return (
    <div className="demo-banner" role="alert">
      <TriangleAlert size={20} />
      <span>{text}</span>
    </div>
  );
}
