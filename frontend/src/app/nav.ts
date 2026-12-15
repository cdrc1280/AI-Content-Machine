import { CalendarClock, ChartNoAxesColumn, Clapperboard, Film, Layers, LayoutDashboard, type LucideIcon, Palette, Plug, Settings } from "lucide-react";

/** The first group is the tab bar on phones, where `short` replaces a label that does not fit. `hint` is for the More page, which lists what does not fit the tab bar on phones. */
type Link = { to: string; label: string; icon: LucideIcon; hint?: string; short?: string };

export const NAV: { label: string; links: Link[] }[] = [
  {
    label: "Make",
    links: [
      { to: "/", label: "Dashboard", short: "Home", icon: LayoutDashboard },
      { to: "/studio", label: "Studio", icon: Clapperboard },
      { to: "/videos", label: "Videos", icon: Film },
      { to: "/series", label: "Series", icon: Layers },
      { to: "/schedule", label: "Schedule", icon: CalendarClock },
    ],
  },
  {
    label: "Set up",
    links: [
      { to: "/library", label: "Library", icon: Palette, hint: "Art styles, narrators, voices and music" },
      { to: "/channel", label: "Channel", icon: ChartNoAxesColumn, hint: "Views, earning goals and costs" },
      { to: "/connections", label: "Connections", icon: Plug, hint: "Platforms and keys" },
      { to: "/settings", label: "Settings", icon: Settings, hint: "Voice, limits and publishing" },
    ],
  },
];

