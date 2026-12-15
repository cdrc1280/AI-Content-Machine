import { Page } from "@/shared/components/page";
import { Tabs } from "@/shared/components/tabs";
import { MusicTab } from "./music-tab";
import { NarratorsTab } from "./narrators-tab";
import { StylesTab } from "./styles-tab";
import { VoicesTab } from "./voices-tab";

const TABS = [
  { id: "styles", to: "/library", label: "Art styles" },
  { id: "narrators", to: "/library/narrators", label: "Narrators" },
  { id: "voices", to: "/library/voices", label: "Recorded voices" },
  { id: "music", to: "/library/music", label: "Music" },
] as const;

export const LibraryPage = ({ tab }: Readonly<{ tab: (typeof TABS)[number]["id"] }>) => (
  <Page title="Library" intro="What your videos are made with. Reuse it across videos and series.">
    <Tabs label="Library sections" tabs={TABS.map((t) => ({ ...t, current: t.id === tab }))} />
    {tab === "styles" && <StylesTab />}
    {tab === "narrators" && <NarratorsTab />}
    {tab === "voices" && <VoicesTab />}
    {tab === "music" && <MusicTab />}
  </Page>
);
