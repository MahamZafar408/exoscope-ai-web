/** "?" tooltip for jargon; works on hover and keyboard focus. */
export default function Help({ children, label = 'More info' }) {
  return (
    <span className="help">
      <button type="button" className="help__btn" aria-label={label}>?</button>
      <span className="help__pop" role="tooltip">{children}</span>
    </span>
  );
}
