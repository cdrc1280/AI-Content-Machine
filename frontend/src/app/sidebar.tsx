import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { useEffect } from "react";
import { Link, NavLink } from "react-router";
import { Bell } from "@/features/notifications/bell";
import { useVideos } from "@/features/videos/api";
import { Button } from "@/shared/kit/button";
import { Logo } from "@/shared/kit/logo";
import { Tooltip } from "@/shared/kit/tooltip";
import { NAV } from "./nav";
import { NowMaking } from "./now-making";
import { ProfileMenu } from "./profile-menu";

type Props = Readonly<{ rail: boolean; onToggle?: () => void }>;

/** Wide, or a narrow rail of icons with tooltips. `onToggle` is missing when the screen only has room for the rail. */
export function Sidebar({ rail, onToggle }: Props) {
  const ready = useVideos("ready", 0).data?.total ?? 0;

  useEffect(() => {
    if (!onToggle) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key.toLowerCase() === "b" && (event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey) {
        event.preventDefault();
        onToggle();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onToggle]);

  return (
    <aside
      className={`bg-panel sticky top-0 flex h-dvh flex-col overflow-x-hidden overflow-y-auto border-r py-4 max-md:hidden ${rail ? "items-center px-2" : "px-3"}`}
    >
      {/* Collapsed, the button takes the logo's place, so the links below never move. */}
      <div className={`mb-5 flex h-9 shrink-0 items-center ${rail ? "justify-center" : "pl-2"}`}>
        {!(rail && onToggle) && (
          <Link to="/" aria-label="Offcam Studio" className={`flex items-center gap-2.5 font-bold ${rail ? "" : "mr-auto"}`}>
            <Logo className="h-5 shrink-0" />
            {!rail && <span className="whitespace-nowrap">Offcam Studio</span>}
          </Link>
        )}
        {onToggle && (
          <Tooltip side="right" label={`${rail ? "Open" : "Close"} sidebar (Ctrl+B)`}>
            <Button
              type="button"
              look="quiet"
              size="icon"
              aria-label={rail ? "Open sidebar" : "Close sidebar"}
              aria-expanded={!rail}
              onClick={onToggle}
            >
              {rail ? <PanelLeftOpen aria-hidden /> : <PanelLeftClose aria-hidden />}
            </Button>
          </Tooltip>
        )}
      </div>

      <nav aria-label="Main" className={`grid gap-5 ${rail ? "" : "w-full"}`}>
        {NAV.map((group) => (
          <div key={group.label} className="group/links">
            <h2 className="text-soft relative mb-1 h-5 px-2.5 text-xs leading-5 font-semibold tracking-normal">
              <span className={rail ? "sr-only" : ""}>{group.label}</span>
              {rail && <span className="absolute inset-x-2 top-1/2 border-t group-first/links:hidden" />}
            </h2>
            <ul className="grid gap-0.5">
              {group.links.map(({ to, label, icon: Icon }) => {
                const count = to === "/videos" ? ready : 0;
                const link = (
                  <NavLink
                    to={to}
                    end={to === "/"}
                    className={`text-soft hover:bg-hover hover:text-ink aria-[current=page]:bg-accent/10 aria-[current=page]:text-accent rounded-control relative flex h-9 items-center font-medium -outline-offset-2 transition-colors aria-[current=page]:font-semibold ${rail ? "w-10 justify-center" : "gap-3 px-2.5"}`}
                  >
                    <Icon className="size-[1.125rem] shrink-0" aria-hidden />
                    <span className={rail ? "sr-only" : ""}>{label}</span>
                    {count > 0 && (
                      <>
                        <span
                          aria-hidden
                          className={
                            rail
                              ? "bg-accent ring-panel absolute top-1 right-1.5 size-2 rounded-full ring-2"
                              : "bg-accent/12 text-accent ml-auto min-w-5 rounded-[4px] px-1.5 text-center text-xs leading-5 font-semibold tabular-nums"
                          }
                        >
                          {rail ? "" : count}
                        </span>
                        <span className="sr-only">, {count} ready for review</span>
                      </>
                    )}
                  </NavLink>
                );
                const hint = count > 0 ? `${count} ready for review` : label;
                return (
                  <li key={to}>
                    {rail || count > 0 ? (
                      <Tooltip side="right" label={rail && count > 0 ? `${label}: ${hint}` : hint}>
                        {link}
                      </Tooltip>
                    ) : (
                      link
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <div className={`mt-auto grid w-full grid-cols-1 gap-1 pt-6 ${rail ? "justify-items-center" : ""}`}>
        <NowMaking rail={rail} />
        <Bell look={rail ? "icon" : "row"} />
        <ProfileMenu rail={rail} />
      </div>
    </aside>
  );
}
