import { Check, ChevronDown } from "lucide-react";
import { type FormEvent, type ReactNode, useId, useState } from "react";
import { useSearchParams } from "react-router";
import { toast } from "sonner";
import type { Schemas } from "@/shared/api/client";
import { Field } from "@/shared/components/field";
import { Out } from "@/shared/components/out";
import { Page } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { Button } from "@/shared/kit/button";
import { Input } from "@/shared/kit/input";
import { Skeleton } from "@/shared/kit/skeleton";
import { hasStockKey, type Service, useConnections, useFinish, useStartConsent, useTestConnection } from "./api";

type State = Schemas["Connections"];

export function ConnectionsPage() {
  const connections = useConnections();
  const [params] = useSearchParams();
  return (
    <Page title="Connections" intro={
        <>
          Keys live in the <code>.env</code> file on this computer, never in the browser. After changing it, run{" "}
          <code>docker compose up -d</code>.
        </>
      }>
      {params.get("error") && (
        <p role="alert" className="bg-danger/10 text-danger rounded-panel mb-5 p-4">
          YouTube was not connected because the request was declined. You can try again.
        </p>
      )}
      <QueryState
        query={connections}
        remember="connections"
        skeleton={
          <div className="grid gap-10">
            <GroupSkeleton rows={2} />
            <GroupSkeleton rows={3} />
          </div>
        }
      >
        {(state) => (
          <div className="grid gap-10">
            <Group title="Stock footage" intro="You need at least one. With both, Pixabay fills in when Pexels has no match.">
              <StockSource
                state={state}
                service="pexels"
                name="Pexels"
                envKey="PEXELS_API_KEY"
                href="https://www.pexels.com/api/"
              />
              <StockSource
                state={state}
                service="pixabay"
                name="Pixabay"
                envKey="PIXABAY_API_KEY"
                href="https://pixabay.com/api/docs/"
              />
            </Group>
            <Group title="Where videos are posted" intro="Connect only the ones you use. Choose what gets posted in Settings.">
              <YouTube state={state} />
              <Facebook state={state} />
              <TikTok state={state} />
            </Group>
          </div>
        )}
      </QueryState>
    </Page>
  );
}

type GroupProps = Readonly<{ title: string; intro: string; children: ReactNode }>;

const Group = ({ title, intro, children }: GroupProps) => (
  <section>
    <h2 className="text-base font-bold">{title}</h2>
    <p className="text-soft mt-0.5 mb-4">{intro}</p>
    <div className="surface divide-y">{children}</div>
  </section>
);

const GroupSkeleton = ({ rows }: Readonly<{ rows: number }>) => (
  <div>
    <Skeleton className="my-1 h-5 w-40" />
    <Skeleton className="mt-1.5 mb-5 h-4 w-80 max-w-full" />
    <div className="surface divide-y">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex h-18 items-center justify-between px-5 md:px-6">
          <Skeleton className="h-4 w-48" />
          <Skeleton className="h-8 w-20" />
        </div>
      ))}
    </div>
  </div>
);

type ServiceRowProps = Readonly<{
  service: Service;
  name: string;
  ready: boolean;
  readyLabel?: string;
  startOpen?: boolean;
  children: ReactNode;
}>;

/** One service per row. The keys stay folded away until they are needed. */
function ServiceRow({ service, name, ready, readyLabel = "Connected", startOpen = false, children }: ServiceRowProps) {
  const [open, setOpen] = useState(startOpen);
  const id = useId();
  return (
    <div className="p-5 md:px-6">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <div className="mr-auto sm:flex sm:items-center">
          <h3 className="font-bold sm:w-36">{name}</h3>
          <p className={`flex items-center gap-1.5 text-sm font-semibold ${ready ? "text-live" : "text-soft"}`}>
            {ready && <Check aria-hidden className="size-4" />}
            {ready ? readyLabel : "Not connected"}
          </p>
        </div>
        <div className="flex gap-2">
          <Test service={service} ready={ready} />
          <Button
            type="button"
            look="quiet"
            size="sm"
            aria-expanded={open}
            aria-controls={id}
            aria-label={`${ready ? "Details" : "Set up"} ${name}`}
            onClick={() => setOpen(!open)}
          >
            {ready ? "Details" : "Set up"}
            <ChevronDown aria-hidden className={`transition-transform ${open ? "rotate-180" : ""}`} />
          </Button>
        </div>
      </div>
      <div id={id} hidden={!open} className="mt-5">
        <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-2">{children}</div>
      </div>
    </div>
  );
}

type StockSourceProps = Readonly<{ state: State; service: Service; name: string; envKey: Schemas["EnvKey"]; href: string }>;

const StockSource = ({ state, service, name, envKey, href }: StockSourceProps) => (
  <ServiceRow service={service} name={name} ready={has(state, envKey)} readyLabel="Key set" startOpen={!hasStockKey(state)}>
    <EnvKey state={state} name={envKey} label={`${name} API key`} hint={<Out href={href}>Get a free key</Out>} />
  </ServiceRow>
);

function YouTube({ state }: Readonly<{ state: State }>) {
  const consent = useStartConsent();
  const keysReady = has(state, "YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET");
  const connected = state.connected.includes("youtube") && keysReady;
  return (
    <ServiceRow service="youtube" name="YouTube" ready={connected}>
      <EnvKey
        state={state}
        name="YOUTUBE_CLIENT_ID"
        label="OAuth client ID"
        hint={
          <>
            In <Out href="https://console.cloud.google.com/apis/credentials">Google Cloud</Out>, create a Web application client
            with this redirect address: <code className="break-all">{state.youtube_redirect_uri}</code>
          </>
        }
      />
      <EnvKey state={state} name="YOUTUBE_CLIENT_SECRET" label="OAuth client secret" />
      <Button
        type="button"
        className="justify-self-start"
        disabled={consent.isPending || !keysReady}
        onClick={() => consent.mutate("youtube")}
      >
        {connected ? "Reconnect YouTube" : "Connect YouTube"}
      </Button>
    </ServiceRow>
  );
}

function Facebook({ state }: Readonly<{ state: State }>) {
  const connected = state.connected.includes("facebook");
  return (
    <ServiceRow service="facebook" name="Facebook Page" ready={connected}>
      <EnvKey state={state} name="FACEBOOK_APP_ID" label="App ID" />
      <EnvKey state={state} name="FACEBOOK_APP_SECRET" label="App secret" />
      <EnvKey state={state} name="FACEBOOK_PAGE_ID" label="Page ID" optional hint="Only needed if you manage more than one Page." />
      <FinishField
        platform="facebook"
        label="User token"
        button="Connect Page"
        disabled={!has(state, "FACEBOOK_APP_ID", "FACEBOOK_APP_SECRET")}
        hint={
          <>
            From the <Out href="https://developers.facebook.com/tools/explorer/">Graph API Explorer</Out>, with pages_show_list,
            pages_read_engagement and pages_manage_posts.
          </>
        }
      />
    </ServiceRow>
  );
}

function TikTok({ state }: Readonly<{ state: State }>) {
  const consent = useStartConsent();
  const keysReady = has(state, "TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REDIRECT_URI");
  const connected = state.connected.includes("tiktok") && keysReady;
  return (
    <ServiceRow service="tiktok" name="TikTok" ready={connected}>
      <EnvKey state={state} name="TIKTOK_CLIENT_KEY" label="Client key" />
      <EnvKey state={state} name="TIKTOK_CLIENT_SECRET" label="Client secret" />
      <EnvKey
        state={state}
        name="TIKTOK_REDIRECT_URI"
        label="Redirect address"
        hint="An https address you own, exactly as set in your TikTok app."
      />
      <Button
        type="button"
        look="outline"
        className="justify-self-start"
        disabled={consent.isPending || !keysReady}
        onClick={() => consent.mutate("tiktok")}
      >
        1. Approve on TikTok
      </Button>
      <FinishField
        platform="tiktok"
        label="2. Paste the address TikTok sent you to"
        button="Finish connecting"
        hint="TikTok keeps posts private until it has audited your app."
      />
    </ServiceRow>
  );
}

const has = (state: State, ...names: Schemas["EnvKey"][]) => names.every((n) => state.keys_set.includes(n));

type EnvKeyProps = Readonly<{ state: State; name: Schemas["EnvKey"]; label: string; hint?: ReactNode; optional?: boolean }>;

/** Shows whether a key is in .env. Keys are never typed into the browser. */
function EnvKey({ state, name, label, hint, optional = false }: EnvKeyProps) {
  const set = has(state, name);
  return (
    <div className="min-w-0">
      <p className="text-sm font-semibold">{label}</p>
      <p className="mt-1 flex flex-wrap items-center gap-x-3">
        <code className="break-all">{name}</code>
        <span className={`flex items-center gap-1 text-sm font-semibold ${set ? "text-live" : "text-soft"}`}>
          {set && <Check aria-hidden className="size-4" />}
          {set ? "Set" : optional ? "Not set (optional)" : "Not set"}
        </span>
      </p>
      {hint && <p className="text-soft mt-1.5 text-sm">{hint}</p>}
    </div>
  );
}

type FinishFieldProps = Readonly<{
  platform: "facebook" | "tiktok";
  label: string;
  button: string;
  hint: ReactNode;
  disabled?: boolean;
}>;

function FinishField({ platform, label, button, hint, disabled }: FinishFieldProps) {
  const [value, setValue] = useState("");
  const finish = useFinish();

  function submit(event: FormEvent) {
    event.preventDefault();
    finish.mutate(
      { platform, value },
      {
        onSuccess: ({ message }) => {
          setValue("");
          toast.success(message);
        },
      },
    );
  }

  return (
    <form onSubmit={submit}>
      <Field label={label} hint={hint}>
        {(id) => (
          <div className="flex flex-wrap gap-2">
            <Input
              id={id}
              type="password"
              className="w-auto! flex-1 basis-48"
              autoComplete="off"
              required
              value={value}
              onChange={(e) => setValue(e.target.value)}
            />
            <Button disabled={disabled || finish.isPending || !value.trim()}>{button}</Button>
          </div>
        )}
      </Field>
    </form>
  );
}

function Test({ service, ready }: Readonly<{ service: Service; ready: boolean }>) {
  const test = useTestConnection();
  if (!ready) return null;
  return (
    <Button
      type="button"
      look="outline"
      size="sm"
      busy={test.isPending}
      onClick={() => test.mutate(service, { onSuccess: ({ message }) => toast.success(message) })}
    >
      Test
    </Button>
  );
}
