import { Ellipsis } from "lucide-react";
import { Link, NavLink, useLocation } from "react-router";
import { Bell } from "@/features/notifications/bell";
import { useProfile } from "@/features/profile/api";
import { Avatar } from "@/features/profile/avatar";
import { Logo } from "@/shared/kit/logo";
import { NAV } from "./nav";

/** Theme and sign-out are on the Profile page on phones. */
export function PhoneTopBar() {
  const profile = useProfile().data;
  return (
    <header className="bg-panel sticky top-0 z-20 flex h-14 items-center gap-1 border-b px-4 md:hidden">
      <Link to="/" className="mr-auto flex items-center gap-2.5 font-bold">
        <Logo className="h-5 shrink-0" />
        Offcam Studio
      </Link>
      <Bell look="icon" />
      <Link to="/profile" aria-label="Profile" className="rounded-control p-1.5">
        <Avatar name={profile?.name} photoVersion={profile?.photo_version} className="size-8 text-sm" />
      </Link>
    </header>
  );
}

/** More is also lit on the pages listed under it. */
export function PhoneTabBar() {
  const { pathname } = useLocation();
  const inMore = NAV.slice(1).some((group) => group.links.some((link) => pathname.startsWith(link.to)));
  return (
    <nav
      aria-label="Main"
      className="bg-panel fixed inset-x-0 bottom-0 z-20 grid grid-cols-6 border-t pb-[env(safe-area-inset-bottom)] md:hidden"
    >
      {[...(NAV[0]?.links ?? []), { to: "/more", label: "More", short: undefined, icon: Ellipsis }].map(({ to, label, short, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          end={to === "/"}
          className={`aria-[current=page]:text-accent flex h-16 flex-col items-center justify-center gap-1 text-[0.6875rem] font-semibold -outline-offset-2 ${to === "/more" && inMore ? "text-accent" : "text-soft"}`}
        >
          <Icon className="size-5" aria-hidden />
          {short ?? label}
        </NavLink>
      ))}
    </nav>
  );
}
