import { type FormEvent, useState } from "react";
import { toast } from "sonner";
import { ALL_TARGETS, targetName } from "@/features/videos/status";
import type { Schemas } from "@/shared/api/client";
import { Choice } from "@/shared/components/choice";
import { Field } from "@/shared/components/field";
import { Page, Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { SaveBar } from "@/shared/components/save-bar";
import { formatBytes } from "@/shared/lib/format";
import { Button } from "@/shared/kit/button";
import { Input } from "@/shared/kit/input";
import { Segmented } from "@/shared/kit/segmented";
import { Ghost } from "@/shared/kit/skeleton";
import { Switch } from "@/shared/kit/switch";
import { LANGUAGES, VOICES } from "./voices";
import { useClearCache, useSaveSettings, useSettings, useSystem } from "./api";
import { BLANK_SETTINGS } from "./blank";

type Settings = Required<Schemas["AppSettings"]>;
type System = Schemas["SystemState"];

export function SettingsPage() {
  const settings = useSettings();
  return (
    <Page title="Settings" intro="Changes apply to videos that have not started yet.">
      <div className="grid gap-5">
        <QueryState
          query={settings}
          skeleton={
            <Ghost>
              <SettingsForm saved={BLANK_SETTINGS} />
            </Ghost>
          }
        >
          {(data) => <SettingsForm saved={data as Settings} />}
        </QueryState>
        <Storage />
      </div>
    </Page>
  );
}

const MODELS: Record<Settings["claude_model"], string> = {
  haiku: "Haiku (lightest on your plan)",
  sonnet: "Sonnet (best balance)",
  opus: "Opus (best writing, uses most of your plan)",
};

const PRIVACY = [
  { value: "public", label: "Public" },
  { value: "unlisted", label: "Unlisted" },
  { value: "private", label: "Private" },
] as const;

// Edited on the Schedule page, so this form always keeps their latest saved values.
const SCHEDULE_KEYS = new Set<keyof Settings>(["schedule_enabled", "create_when_empty", "timezone"]);

function SettingsForm({ saved }: Readonly<{ saved: Settings }>) {
  const [form, setForm] = useState(saved);
  const save = useSaveSettings();
  const changed = (Object.keys(form) as (keyof Settings)[]).some(
    (key) => !SCHEDULE_KEYS.has(key) && JSON.stringify(form[key]) !== JSON.stringify(saved[key]),
  );
  const set = (patch: Partial<Settings>) => setForm({ ...form, ...patch });

  function submit(event: FormEvent) {
    event.preventDefault();
    const { schedule_enabled, create_when_empty, timezone } = saved;
    save.mutate({ ...form, schedule_enabled, create_when_empty, timezone }, { onSuccess: () => toast.success("Settings saved") });
  }

  return (
    <form onSubmit={submit} className="grid gap-5">
      <Section split title="Writing and voice">
        <div className="grid gap-5 sm:grid-cols-2">
          <Choice
            label="Claude model for scripts and drawings"
            hint="Research, checks and post text use the lighter models set in the agents folder."
            value={form.claude_model}
            options={MODELS}
            onChange={(claude_model) => set({ claude_model })}
          />
          <Segmented
            label="Narration language"
            value={form.language}
            options={LANGUAGES}
            onChange={(language) => set({ language })}
          />
          <Choice label="Voice" value={form.voice} options={VOICES} onChange={(voice) => set({ voice })} />
          <Field
            label={
              <>
                Music volume: <span data-value="">{Math.round(form.music_volume * 100)}%</span>
              </>
            }
            hint="Put tracks in the music folder, then save their license in the Library."
          >
            {(id) => (
              <input
                id={id}
                type="range"
                min={0}
                max={0.5}
                step={0.01}
                value={form.music_volume}
                onChange={(e) => set({ music_volume: Number(e.target.value) })}
                className="accent-accent h-10 w-full"
              />
            )}
          </Field>
        </div>
      </Section>
      <Section split title="Publishing" intro="Every upload is labelled as AI-made content, as the platforms require.">
        <fieldset>
          <legend className="mb-3 text-sm font-semibold">Post to</legend>
          <div className="grid gap-x-5 gap-y-3.5 sm:grid-cols-2 2xl:grid-cols-5">
            {ALL_TARGETS.map((target) => (
              <Switch
                key={target}
                checked={form.targets.includes(target)}
                onChange={(on) => set({ targets: ALL_TARGETS.filter((t) => (t === target ? on : form.targets.includes(t))) })}
              >
                {targetName(target)}
              </Switch>
            ))}
          </div>
        </fieldset>
        <div className="mt-6 grid items-start gap-6 border-t pt-6 sm:grid-cols-2">
          <Segmented
            label="Who can see YouTube and TikTok posts"
            value={form.youtube_privacy}
            options={PRIVACY}
            onChange={(youtube_privacy) => set({ youtube_privacy })}
          />
          <Switch
            checked={form.delete_after_publish}
            hint="Frees disk space. The history stays."
            onChange={(delete_after_publish) => set({ delete_after_publish })}
          >
            Delete files once every upload is live
          </Switch>
          <Switch
            checked={form.review_first_videos}
            hint="Scheduled and automatic videos wait for you until 5 are live."
            onChange={(review_first_videos) => set({ review_first_videos })}
          >
            Review my first 5 videos
          </Switch>
          <Switch
            checked={form.burn_captions}
            hint="Subtitle files are saved either way."
            onChange={(burn_captions) => set({ burn_captions })}
          >
            Show captions in the picture
          </Switch>
        </div>
      </Section>
      <Section split title="Limits" intro="Your Claude plan pays for the work. These stop one video from using too much of it.">
        <div className="grid items-start gap-5 sm:grid-cols-3">
          <NumberField
            label="Tokens per video"
            hint="For research, writing and checks."
            min={20_000}
            max={5_000_000}
            step={1_000}
            value={form.token_budget}
            onChange={(token_budget) => set({ token_budget })}
          />
          <NumberField
            label="Plan use per video (in dollars)"
            hint="A limit on how much of your plan one video may use. You are not charged."
            min={0.1}
            max={500}
            step={0.1}
            value={form.budget_cap_usd}
            onChange={(budget_cap_usd) => set({ budget_cap_usd })}
          />
          <NumberField
            label="Keep work files (days)"
            hint="Used to continue after a problem. Finished videos stay."
            min={0}
            max={90}
            step={1}
            value={form.keep_work_days}
            onChange={(keep_work_days) => set({ keep_work_days })}
          />
        </div>
      </Section>
      {changed && <SaveBar label="Save settings" saving={save.isPending} onUndo={() => setForm(saved)} />}
    </form>
  );
}

type NumberFieldProps = Readonly<{
  label: string;
  hint: string;
  min: number;
  max: number;
  step: number;
  value: number;
  onChange: (value: number) => void;
}>;

const NumberField = ({ label, hint, value, onChange, ...limits }: NumberFieldProps) => (
  <Field label={label} hint={hint}>
    {(id) => (
      <Input id={id} type="number" required {...limits} value={value} onChange={(e) => onChange(e.target.valueAsNumber || 0)} />
    )}
  </Field>
);

const BLANK_SYSTEM: System = {
  worker_running: true,
  counts: {},
  videos_bytes: 0,
  cache_bytes: 0,
  free_bytes: 0,
  claude_calls_7d: 0,
  claude_tokens_7d: 0,
};

function Storage() {
  const system = useSystem();
  return (
    <Section split title="Storage and usage">
      <QueryState
        query={system}
        skeleton={
          <Ghost>
            <Usage system={BLANK_SYSTEM} />
          </Ghost>
        }
      >
        {(data) => <Usage system={data} />}
      </QueryState>
    </Section>
  );
}

function Usage({ system }: Readonly<{ system: System }>) {
  const clear = useClearCache();
  return (
    <>
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <Stat label="Videos" value={formatBytes(system.videos_bytes)} />
        <Stat label="Clip cache" value={formatBytes(system.cache_bytes)} />
        <Stat label="Free disk space" value={formatBytes(system.free_bytes)} />
        <Stat label="Claude tokens, 7 days" value={system.claude_tokens_7d.toLocaleString()} />
      </dl>
      <Button
        type="button"
        look="outline"
        className="mt-6"
        disabled={clear.isPending || system.cache_bytes === 0}
        onClick={() => clear.mutate(undefined, { onSuccess: (r) => toast.success(`Freed ${formatBytes(r.bytes)}`) })}
      >
        Clear clip cache
      </Button>
    </>
  );
}

const Stat = ({ label, value }: Readonly<{ label: string; value: string }>) => (
  <div>
    <dt className="text-soft text-sm">{label}</dt>
    <dd data-value="" className="text-xl font-bold tabular-nums">
      {value}
    </dd>
  </div>
);
