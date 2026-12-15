/** An open camera frame with the narrator just outside it. Files for other places are in docs/brand. */
export const Logo = ({ className = "" }: Readonly<{ className?: string }>) => (
  <svg viewBox="0 0 32 24" fill="none" aria-hidden className={className}>
    <path d="M17 2.5H5A3.5 3.5 0 0 0 1.5 6v12A3.5 3.5 0 0 0 5 21.5h12" stroke="currentColor" strokeWidth="3" />
    <circle cx="25" cy="12" r="5.5" className="fill-accent" />
  </svg>
);
