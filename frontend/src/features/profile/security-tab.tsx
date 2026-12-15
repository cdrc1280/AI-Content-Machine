import { useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { toast } from "sonner";
import { useChangePassword, useSignOut } from "@/features/auth/api";
import { Field } from "@/shared/components/field";
import { Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { RelativeTime } from "@/shared/components/relative-time";
import { Button } from "@/shared/kit/button";
import { Input } from "@/shared/kit/input";
import { SkeletonRows } from "@/shared/kit/skeleton";
import { useDevices, useSignOutDevices } from "./api";

export const SecurityTab = () => (
  <div className="grid gap-5">
    <ChangePassword />
    <Devices />
  </div>
);

function ChangePassword() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const change = useChangePassword();
  const client = useQueryClient();

  function submit(event: FormEvent) {
    event.preventDefault();
    change.mutate(
      { current, new: next },
      {
        onSuccess: () => {
          setCurrent("");
          setNext("");
          void client.invalidateQueries({ queryKey: ["devices"] });
          toast.success("Password changed. Other sessions were signed out.");
        },
      },
    );
  }

  return (
    <Section split title="Password" intro="Changing it signs out every other browser.">
      <form onSubmit={submit} className="grid gap-5 sm:grid-cols-2">
        <Field label="Current password">
          {(id) => (
            <Input
              id={id}
              type="password"
              required
              autoComplete="current-password"
              value={current}
              onChange={(e) => setCurrent(e.target.value)}
            />
          )}
        </Field>
        <Field label="New password" hint="At least 10 characters.">
          {(id) => (
            <Input
              id={id}
              type="password"
              required
              minLength={10}
              autoComplete="new-password"
              value={next}
              onChange={(e) => setNext(e.target.value)}
            />
          )}
        </Field>
        <Button look="outline" className="justify-self-start" busy={change.isPending}>
          Change password
        </Button>
      </form>
    </Section>
  );
}

function Devices() {
  const devices = useDevices();
  const signOutDevices = useSignOutDevices();
  const signOut = useSignOut();
  return (
    <Section split title="Signed-in devices" intro="A device is signed out by itself after 14 days.">
      <QueryState query={devices} remember="devices" skeleton={<SkeletonRows rows={1} />}>
        {(list) => (
          <>
            <ul className="divide-y">
              {list.map((device) => (
                <li key={device.id} className="flex flex-wrap items-center justify-between gap-3 py-4 first:pt-0">
                  <div>
                    <p className="font-semibold">
                      {device.name}
                      {device.current && <span className="text-live ml-2 text-sm">This device</span>}
                    </p>
                    <p className="text-soft text-sm">
                      {device.last_seen_at && (
                        <>
                          Active <RelativeTime iso={device.last_seen_at} />
                        </>
                      )}
                      {device.signed_in_at && (
                        <>
                          , signed in <RelativeTime iso={device.signed_in_at} />
                        </>
                      )}
                    </p>
                  </div>
                  <Button
                    type="button"
                    look="outline"
                    size="sm"
                    disabled={signOutDevices.isPending || signOut.isPending}
                    onClick={() => (device.current ? signOut.mutate() : signOutDevices.mutate(device.id))}
                  >
                    Sign out
                  </Button>
                </li>
              ))}
            </ul>
            {list.length > 1 && (
              <Button
                type="button"
                look="danger"
                className="mt-4"
                disabled={signOutDevices.isPending}
                onClick={() =>
                  signOutDevices.mutate("others", { onSuccess: () => toast.success("Other devices were signed out") })
                }
              >
                Sign out all other devices
              </Button>
            )}
          </>
        )}
      </QueryState>
    </Section>
  );
}
