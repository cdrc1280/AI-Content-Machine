import { Monitor, Moon, Sun } from "lucide-react";
import { Segmented } from "@/shared/kit/segmented";
import { setTheme, type Theme, useTheme } from "@/shared/lib/theme";

const THEMES: { value: Theme; label: string; icon: React.ReactNode }[] = [
  { value: "light", label: "Light", icon: <Sun aria-hidden /> },
  { value: "dark", label: "Dark", icon: <Moon aria-hidden /> },
  { value: "system", label: "Same as system", icon: <Monitor aria-hidden /> },
];

export const ThemeSwitch = () => <Segmented label="Theme" hideLabel value={useTheme()} options={THEMES} onChange={setTheme} />;
