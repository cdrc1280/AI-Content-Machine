import { Plus, X } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useSaveSettings, useSettings } from "@/features/settings/api";
import { BLANK_SETTINGS } from "@/features/settings/blank";
import type { Schemas } from "@/shared/api/client";
import { Field } from "@/shared/components/field";
import { Page, Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { formatDateTime } from "@/shared/lib/format";
import { Button } from "@/shared/kit/button";
import { Input } from "@/shared/kit/input";
import { Select } from "@/shared/kit/select";
import { Ghost } from "@/shared/kit/skeleton";
import { Switch } from "@/shared/kit/switch";
import { Tooltip } from "@/shared/kit/tooltip";
import { useSaveSlots, useSchedule } from "./api";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const TIMEZONES = Intl.supportedValuesOf("timeZone");

const OptionsGhost = () => (
  <Ghost>
    <Options saved={BLANK_SETTINGS} next="2026-01-01T12:00:00Z" />
  </Ghost>
);

const WeekGhost = () => (
  <Ghost>
    <Week slots={[]} />
  </Ghost>
);

export function SchedulePage() {
  const schedule = useSchedule();
  const settings = useSettings();
  return (
    <Page title="Schedule" intro="At each slot the oldest scheduled video is published. This computer must be on at that time.">
      <div className="grid gap-5">
        <QueryState query={settings} waitFor={schedule.isPending} skeleton={<OptionsGhost />}>
          {(saved) => <Options saved={saved} next={schedule.data?.next_slot} waiting={schedule.data?.waiting} />}
        </QueryState>
        <QueryState query={schedule} remember="week" skeleton={<WeekGhost />}>
          {(data) => <Week slots={data.slots} />}
        </QueryState>
      </div>
    </Page>
  );
}

type OptionsProps = Readonly<{ saved: Schemas["AppSettings"]; next?: string | null; waiting?: number }>;

function Options({ saved, next, waiting = 0 }: OptionsProps) {
  const save = useSaveSettings();
  const zones = TIMEZONES.includes(saved.timezone ?? "") ? TIMEZONES : [saved.timezone ?? "", ...TIMEZONES];
  return (
    <Section title={<span data-value="">{saved.schedule_enabled ? "Schedule is on" : "Schedule is off"}</span>}>
      <p data-value="" className="text-soft mb-5">
        {waiting === 1 ? "1 video is waiting" : `${waiting} videos are waiting`}
        {next ? (
          <>
            . Next slot: <strong className="text-ink">{formatDateTime(next)}</strong>.
          </>
        ) : (
          "."
        )}
      </p>
      <div className="grid gap-6 sm:grid-cols-[minmax(0,1fr)_16rem]">
        <div className="grid content-start gap-4">
          <Switch
            checked={saved.schedule_enabled}
            disabled={save.isPending}
            onChange={(schedule_enabled) => save.mutate({ ...saved, schedule_enabled })}
          >
            Publish scheduled videos automatically
          </Switch>
          <Switch
            checked={saved.create_when_empty}
            disabled={save.isPending}
            hint="Goes live without your review."
            onChange={(create_when_empty) => save.mutate({ ...saved, create_when_empty })}
          >
            Make a new video when none is waiting
          </Switch>
        </div>
        <Field label="Timezone">
          {(id) => (
            <Select
              id={id}
              value={saved.timezone}
              disabled={save.isPending}
              onChange={(e) => save.mutate({ ...saved, timezone: e.target.value })}
            >
              {zones.map((z) => (
                <option key={z} value={z}>
                  {z.replaceAll("_", " ")}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </div>
    </Section>
  );
}

function Week({ slots }: Readonly<{ slots: Schemas["Slot"][] }>) {
  const save = useSaveSlots();
  return (
    <Section title="Weekly slots">
      <ul className="grid gap-px max-xl:divide-y xl:grid-cols-7 xl:gap-2">
        {DAYS.map((day, weekday) => (
          <li
            key={day}
            className="xl:bg-well xl:rounded-control flex flex-wrap items-center gap-2 py-3 xl:flex-col xl:flex-nowrap xl:items-stretch xl:p-2.5"
          >
            <h3 className="w-24 text-sm font-bold xl:mb-1 xl:w-auto">{day}</h3>
            {slots
              .filter((s) => s.weekday === weekday)
              .sort((a, b) => a.time.localeCompare(b.time))
              .map((slot) => (
                <span
                  key={slot.time}
                  className="bg-accent/12 rounded-control flex items-center justify-between pl-2.5 font-semibold tabular-nums"
                >
                  {slot.time}
                  <Tooltip label={`Remove ${slot.time}`}>
                    <Button
                      type="button"
                      look="quiet"
                      size="icon"
                      aria-label={`Remove ${day} ${slot.time}`}
                      disabled={save.isPending}
                      onClick={() => save.mutate(slots.filter((s) => s !== slot))}
                    >
                      <X aria-hidden />
                    </Button>
                  </Tooltip>
                </span>
              ))}
            <AddSlot day={day} disabled={save.isPending} onAdd={(time) => save.mutate([...slots, { weekday, time }])} />
          </li>
        ))}
      </ul>
    </Section>
  );
}

type AddSlotProps = Readonly<{ day: string; disabled: boolean; onAdd: (time: string) => void }>;

function AddSlot({ day, disabled, onAdd }: AddSlotProps) {
  const [open, setOpen] = useState(false);
  const [time, setTime] = useState("");

  function close() {
    setOpen(false);
    setTime("");
  }
  function submit(event: FormEvent) {
    event.preventDefault();
    onAdd(time);
    close();
  }

  if (!open) {
    return (
      <Button type="button" look="quiet" size="sm" aria-label={`Add ${day} time`} onClick={() => setOpen(true)}>
        <Plus aria-hidden />
        Add
      </Button>
    );
  }
  return (
    <form onSubmit={submit} onKeyDown={(e) => e.key === "Escape" && close()} className="flex flex-wrap items-center gap-1.5">
      <Input
        type="time"
        required
        autoFocus
        aria-label={`New ${day} time`}
        value={time}
        onChange={(e) => setTime(e.target.value)}
        className="w-32! px-2! xl:w-full! xl:[&::-webkit-calendar-picker-indicator]:hidden"
      />
      <Button size="sm" className="xl:flex-1" disabled={disabled || !time}>
        Add
      </Button>
      <Tooltip label="Cancel (Esc)">
        <Button type="button" look="quiet" size="icon" aria-label="Cancel" onClick={close}>
          <X aria-hidden />
        </Button>
      </Tooltip>
    </form>
  );
}
