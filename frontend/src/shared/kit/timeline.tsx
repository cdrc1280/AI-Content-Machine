/** Progress drawn as an editing timeline: a ruler, the finished clip and a playhead. */
export const Timeline = ({ value }: Readonly<{ value: number }>) => (
  <div role="progressbar" aria-label="Progress" aria-valuemin={0} aria-valuemax={100} aria-valuenow={value}>
    <div aria-hidden className="ruler h-1.5 opacity-50" />
    <div aria-hidden className="bg-well relative h-4 rounded-[2px]">
      <div className="bg-accent/30 h-full rounded-l-[2px] transition-[width] duration-500" style={{ width: `${value}%` }} />
      <div
        className="bg-accent absolute -top-1.5 -bottom-0.5 w-0.5 transition-[left] duration-500"
        style={{ left: `min(${value}%, 100% - 2px)` }}
      />
    </div>
  </div>
);
