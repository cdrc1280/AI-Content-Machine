import { type FocusEvent, type PointerEvent, type ReactNode, useEffect, useRef } from "react";

const DELAY_MS = 350;
const GAP = 8;

type Props = Readonly<{
  label: ReactNode;
  side?: "top" | "right";
  /** Shows the tip only when the child's text is cut off. */
  whenCut?: boolean;
  children: ReactNode;
}>;

/**
 * A visual hint on hover and keyboard focus. Screen readers skip it, so an icon-only child still needs its own
 * `aria-label`, and nothing important may live only here: touch screens never show it.
 */
export function Tooltip({ label, side = "top", whenCut, children }: Props) {
  const tip = useRef<HTMLSpanElement>(null);
  const timer = useRef(0);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && hide();
    window.addEventListener("keydown", onKey);
    window.addEventListener("scroll", hide, true);
    return () => {
      window.clearTimeout(timer.current);
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("scroll", hide, true);
    };
  }, []);

  function hide() {
    window.clearTimeout(timer.current);
    if (tip.current?.matches(":popover-open")) tip.current.hidePopover();
  }

  function show(wrapper: Element, delay: number) {
    const target = wrapper.firstElementChild;
    if (!target || (whenCut && target.scrollWidth <= target.clientWidth && target.scrollHeight <= target.clientHeight + 1))
      return;
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      if (!tip.current || !target.isConnected || tip.current.matches(":popover-open")) return;
      tip.current.showPopover();
      place(tip.current, target.getBoundingClientRect(), side);
    }, delay);
  }

  return (
    <span
      className="contents"
      onPointerEnter={(e: PointerEvent) => e.pointerType !== "touch" && show(e.currentTarget, DELAY_MS)}
      onPointerLeave={hide}
      onPointerDown={hide}
      onFocus={(e: FocusEvent) => e.target.matches(":focus-visible") && show(e.currentTarget, 0)}
      onBlur={hide}
    >
      {children}
      <span
        ref={tip}
        popover="manual"
        aria-hidden
        className="bg-ink text-canvas rounded-control shadow-float pointer-events-none fixed inset-auto m-0 max-w-72 border-0 px-2.5 py-1.5 text-left text-sm leading-snug font-medium text-wrap whitespace-normal"
      >
        {label}
      </span>
    </span>
  );
}

function place(tip: HTMLElement, target: DOMRect, side: "top" | "right") {
  const { width, height } = tip.getBoundingClientRect();
  let left = target.left + (target.width - width) / 2;
  let top = target.top - height - GAP;
  if (side === "right") {
    left = target.right + GAP;
    top = target.top + (target.height - height) / 2;
  } else if (top < GAP) {
    top = target.bottom + GAP;
  }
  const within = (value: number, size: number, room: number) => Math.max(GAP, Math.min(value, room - size - GAP));
  tip.style.left = `${within(left, width, document.documentElement.clientWidth)}px`;
  tip.style.top = `${within(top, height, window.innerHeight)}px`;
}
