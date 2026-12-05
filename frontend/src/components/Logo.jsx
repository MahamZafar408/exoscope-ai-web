export default function Logo({ size = 34 }) {
  return (
    <svg className="brand__logo" width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <radialGradient id="lg" cx="40%" cy="35%"><stop offset="0" stopColor="#bfdbfe" /><stop offset="1" stopColor="#1d4ed8" /></radialGradient>
      </defs>
      <circle cx="32" cy="32" r="19" fill="url(#lg)" />
      <ellipse cx="32" cy="32" rx="30" ry="9" fill="none" stroke="#22d3ee" strokeWidth="3" transform="rotate(-20 32 32)" />
      <circle cx="55" cy="22" r="3.5" fill="#22d3ee" />
    </svg>
  );
}
