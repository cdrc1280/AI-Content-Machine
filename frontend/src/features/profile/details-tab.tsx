import { type ChangeEvent, type ComponentProps, type FormEvent, useRef, useState } from "react";
import { toast } from "sonner";
import type { Schemas } from "@/shared/api/client";
import { Field } from "@/shared/components/field";
import { Section } from "@/shared/components/page";
import { SaveBar } from "@/shared/components/save-bar";
import { ThemeSwitch } from "@/shared/components/theme-switch";
import { Button } from "@/shared/kit/button";
import { Input, Textarea } from "@/shared/kit/input";
import { Ghost } from "@/shared/kit/skeleton";
import { useSavePhoto, useSaveProfile } from "./api";
import { Avatar } from "./avatar";

type Profile = Schemas["Profile"];
type Form = Required<Schemas["ProfileForm"]>;

function toForm(profile: Profile): Form {
  const form = { ...profile };
  delete form.photo_version;
  return form as Form;
}

const BLANK: Profile = {
  name: "",
  email: "",
  phone: "",
  location: "",
  bio: "",
  channel_name: "",
  niche: "",
  audience: "",
  tone: "",
  website: "",
  youtube: "",
  facebook: "",
  tiktok: "",
  instagram: "",
  photo_version: null,
};

export const DetailsGhost = () => (
  <Ghost>
    <DetailsTab saved={BLANK} />
  </Ghost>
);

export function DetailsTab({ saved }: Readonly<{ saved: Profile }>) {
  const [form, setForm] = useState(() => toForm(saved));
  const save = useSaveProfile();
  const changed = JSON.stringify(form) !== JSON.stringify(toForm(saved));

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate(form, {
      onSuccess: (result) => {
        setForm(toForm(result)); // the server completes links with https://
        toast.success("Profile saved");
      },
    });
  }

  const line =
    (key: keyof Form, props: ComponentProps<"input"> = {}) =>
    (id: string) => (
      <Input id={id} maxLength={120} value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })} {...props} />
    );
  const link = (key: keyof Form, placeholder: string) =>
    line(key, { placeholder, maxLength: 300, inputMode: "url", autoCapitalize: "none" });

  return (
    <div className="grid gap-5">
      <Photo profile={saved} />
      <form onSubmit={submit} className="grid gap-5">
        <Section split title="About you" intro="Only shown in this studio. Never sent to Claude or posted.">
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Name">{line("name", { autoComplete: "name" })}</Field>
            <Field label="Email">{line("email", { type: "email", autoComplete: "email" })}</Field>
            <Field label="Phone">{line("phone", { type: "tel", autoComplete: "tel" })}</Field>
            <Field label="Location">{line("location", { placeholder: "City, country" })}</Field>
            <div className="sm:col-span-2">
              <Field label="Bio" hint={<span data-value="">{form.bio.length} of 600 characters</span>}>
                {(id) => (
                  <Textarea
                    id={id}
                    className="min-h-24"
                    rows={3}
                    maxLength={600}
                    value={form.bio}
                    onChange={(e) => setForm({ ...form, bio: e.target.value })}
                  />
                )}
              </Field>
            </div>
          </div>
        </Section>
        <Section split title="Your channel" intro="Claude uses these four when it picks topics and writes scripts.">
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Channel name">{line("channel_name")}</Field>
            <Field label="What it is about">{line("niche", { placeholder: "Strange true stories from nature" })}</Field>
            <Field label="Who watches it">{line("audience", { placeholder: "Curious teens and young adults" })}</Field>
            <Field label="Tone">{line("tone", { placeholder: "Calm, warm, a little mysterious" })}</Field>
          </div>
        </Section>
        <Section split title="Links" intro="Your public pages, kept in one place.">
          <div className="grid gap-5 sm:grid-cols-2">
            <Field label="Website">{link("website", "yoursite.com")}</Field>
            <Field label="YouTube channel">{link("youtube", "youtube.com/@yourchannel")}</Field>
            <Field label="Facebook Page link">{link("facebook", "facebook.com/yourpage")}</Field>
            <Field label="TikTok profile">{link("tiktok", "tiktok.com/@yourname")}</Field>
            <Field label="Instagram">{link("instagram", "instagram.com/yourname")}</Field>
          </div>
        </Section>
        {changed && <SaveBar label="Save profile" saving={save.isPending} onUndo={() => setForm(toForm(saved))} />}
      </form>
      <Section split title="Appearance" intro="Remembered in this browser.">
        <div className="max-w-52">
          <ThemeSwitch />
        </div>
      </Section>
    </div>
  );
}

function Photo({ profile }: Readonly<{ profile: Profile }>) {
  const input = useRef<HTMLInputElement>(null);
  const save = useSavePhoto();

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // lets the same file be chosen again
    if (file) save.mutate(file);
  }

  return (
    <section aria-label="Photo" className="surface flex flex-wrap items-center gap-5 p-5 md:p-6">
      <Avatar name={profile.name} photoVersion={profile.photo_version} className="size-24 text-3xl" />
      <div className="min-w-0">
        <p data-value="" className="text-xl font-bold break-words">
          {profile.name || "Add your name"}
        </p>
        <p data-value="" className="text-soft break-words">
          {profile.channel_name || "Add your channel name"}
        </p>
        <div className="mt-3 flex gap-2">
          <input
            ref={input}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            aria-label="Photo file"
            className="hidden"
            onChange={choose}
          />
          <Button type="button" look="outline" size="sm" disabled={save.isPending} onClick={() => input.current?.click()}>
            {profile.photo_version ? "Change photo" : "Add photo"}
          </Button>
          {profile.photo_version && (
            <Button type="button" look="quiet" size="sm" disabled={save.isPending} onClick={() => save.mutate(null)}>
              Remove photo
            </Button>
          )}
        </div>
      </div>
    </section>
  );
}
