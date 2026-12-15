import { ChevronsUpDown, LogOut, ShieldCheck, UserRound } from "lucide-react";
import { useId, useRef } from "react";
import { Link } from "react-router";
import { useSignOut } from "@/features/auth/api";
import { useProfile } from "@/features/profile/api";
import { Avatar } from "@/features/profile/avatar";
import { ThemeSwitch } from "@/shared/components/theme-switch";
import { Tooltip } from "@/shared/kit/tooltip";

const ITEM =
  "hover:bg-hover rounded-control flex h-9 w-full items-center gap-3 px-2.5 font-medium -outline-offset-2 [&_svg]:size-4 [&_svg]:text-soft";

export function ProfileMenu({ rail }: Readonly<{ rail: boolean }>) {
  const profile = useProfile().data;
  const signOut = useSignOut();
  const menu = useRef<HTMLDivElement>(null);
  const id = useId();
  const close = () => menu.current?.hidePopover();
  const name = profile?.name || "Your profile";

  const button = (
    <button
      type="button"
      popoverTarget={id}
      aria-label={`Account: ${name}`}
      className={`hover:bg-hover rounded-control flex items-center gap-2.5 text-left transition-colors ${rail ? "p-1" : "w-full p-1.5"}`}
    >
      <Avatar name={profile?.name} photoVersion={profile?.photo_version} className="size-8 text-sm" />
      {!rail && (
        <>
          <span className="min-w-0 flex-1 leading-tight">
            <span className="block truncate font-semibold">{name}</span>
            {profile?.channel_name && <span className="text-soft block truncate text-xs">{profile.channel_name}</span>}
          </span>
          <ChevronsUpDown aria-hidden className="text-soft size-4 shrink-0" />
        </>
      )}
    </button>
  );

  return (
    <>
      {rail ? (
        <Tooltip side="right" label={name}>
          {button}
        </Tooltip>
      ) : (
        button
      )}
      <div
        ref={menu}
        id={id}
        popover="auto"
        aria-label="Account"
        className="bg-panel text-ink rounded-panel shadow-float fixed inset-auto bottom-4 left-[calc(var(--sidebar)+0.5rem)] m-0 w-64 border p-1.5"
      >
        <Link to="/profile" onClick={close} className={ITEM}>
          <UserRound aria-hidden />
          Profile
        </Link>
        <Link to="/profile/security" onClick={close} className={ITEM}>
          <ShieldCheck aria-hidden />
          Password and devices
        </Link>
        <div className="my-1.5 border-y px-1 py-2.5">
          <ThemeSwitch />
        </div>
        <button type="button" disabled={signOut.isPending} onClick={() => signOut.mutate()} className={ITEM}>
          <LogOut aria-hidden />
          Sign out
        </button>
      </div>
    </>
  );
}
