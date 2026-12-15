import type { Schemas } from "@/shared/api/client";
import { Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { Switch } from "@/shared/kit/switch";
import { Ghost, SkeletonRows } from "@/shared/kit/skeleton";
import { usePreferences, useSavePreferences, useTelegram } from "./api";
import { Telegram } from "./telegram";

type Kind = Schemas["NoticeKind"];
type Preferences = Required<Schemas["Preferences"]>;

const EVENTS: { kind: Kind; name: string; hint: string }[] = [
  { kind: "ready", name: "Video finished", hint: "Ready for review, or added to the schedule" },
  { kind: "live", name: "Video is live", hint: "With the links to each post" },
  { kind: "upload_problem", name: "Upload needs you", hint: "An upload failed, could not be confirmed or could not start" },
  { kind: "failed", name: "Video failed", hint: "It stopped before it was finished" },
  { kind: "slot_empty", name: "Slot was empty", hint: "A posting time came and no video was waiting" },
];

const PLACES = [
  { key: "studio", name: "Studio" },
  { key: "telegram", name: "Telegram" },
] as const;

export function NotificationsTab() {
  const preferences = usePreferences();
  const telegram = useTelegram();
  return (
    <div className="grid gap-5">
      <Section split title="Telegram" intro="Reaches your phone even when the studio is closed on your screen.">
        <QueryState query={telegram} remember="telegram" skeleton={<SkeletonRows rows={3} />}>
          {(state) => <Telegram state={state} />}
        </QueryState>
      </Section>
      <Section split title="What to report" intro="Studio means the bell in the menu. Changes are saved right away.">
        <QueryState query={preferences} waitFor={telegram.isPending} skeleton={<EventsGhost />}>
          {(saved) => <Events saved={saved as Preferences} telegramReady={telegram.data?.connected ?? false} />}
        </QueryState>
      </Section>
    </div>
  );
}

const EventsGhost = () => (
  <Ghost>
    <Events saved={{ studio: [], telegram: [] }} telegramReady />
  </Ghost>
);

function Events({ saved, telegramReady }: Readonly<{ saved: Preferences; telegramReady: boolean }>) {
  const save = useSavePreferences();

  function set(place: keyof Preferences, kind: Kind, on: boolean) {
    const kinds = EVENTS.map((e) => e.kind).filter((k) => (k === kind ? on : saved[place].includes(k)));
    save.mutate({ ...saved, [place]: kinds });
  }

  return (
    <table className="w-full text-left">
      <thead>
        <tr className="text-sm">
          <th scope="col" className="pb-2 font-semibold">
            Event
          </th>
          {PLACES.map((place) => (
            <th key={place.key} scope="col" className="w-20 pb-2 font-semibold sm:w-28">
              {place.name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y border-t">
        {EVENTS.map((event) => (
          <tr key={event.kind}>
            <th scope="row" className="py-3.5 pr-4 font-normal">
              <span className="block font-semibold">{event.name}</span>
              <span className="text-soft text-sm">{event.hint}</span>
            </th>
            {PLACES.map((place) => (
              <td key={place.key}>
                <Switch
                  checked={saved[place.key].includes(event.kind) && (place.key === "studio" || telegramReady)}
                  disabled={save.isPending || (place.key === "telegram" && !telegramReady)}
                  onChange={(on) => set(place.key, event.kind, on)}
                >
                  <span className="sr-only">{`${event.name} in ${place.name}`}</span>
                </Switch>
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
