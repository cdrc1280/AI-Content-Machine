import { type FormEvent, useState } from "react";
import { toast } from "sonner";
import type { Schemas } from "@/shared/api/client";
import { Field } from "@/shared/components/field";
import { Section } from "@/shared/components/page";
import { SaveBar } from "@/shared/components/save-bar";
import { Input, Textarea } from "@/shared/kit/input";
import { useVideoAction } from "./api";

/** The text each platform gets. Chapters, sources and credits are added by the server. */
export function PostText({ id, script }: Readonly<{ id: number; script: Schemas["Script"] }>) {
  const saved = {
    title: script.title,
    description: script.description,
    tags: script.tags.join(", "),
    tiktok_caption: script.tiktok_caption,
    facebook_caption: script.facebook_caption,
  };
  const [form, setForm] = useState(saved);
  const act = useVideoAction();
  const changed = JSON.stringify(form) !== JSON.stringify(saved);
  const set = (patch: Partial<typeof form>) => setForm({ ...form, ...patch });

  function submit(event: FormEvent) {
    event.preventDefault();
    const tags = form.tags
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
    act.mutate({ do: "text", id, text: { ...form, tags } }, { onSuccess: () => toast.success("Post text saved") });
  }

  return (
    <Section title="Post text" intro="Chapters, sources and credits are added by themselves.">
      <form onSubmit={submit} className="grid gap-5">
        <Field label="Title">
          {(f) => <Input id={f} required maxLength={100} value={form.title} onChange={(e) => set({ title: e.target.value })} />}
        </Field>
        <Field label="YouTube description">
          {(f) => (
            <Textarea id={f} maxLength={4000} value={form.description} onChange={(e) => set({ description: e.target.value })} />
          )}
        </Field>
        <Field label="YouTube tags" hint="Separate with commas.">
          {(f) => <Input id={f} value={form.tags} onChange={(e) => set({ tags: e.target.value })} />}
        </Field>
        <Field label="TikTok caption">
          {(f) => (
            <Textarea
              id={f}
              maxLength={2200}
              value={form.tiktok_caption}
              onChange={(e) => set({ tiktok_caption: e.target.value })}
            />
          )}
        </Field>
        <Field label="Facebook text">
          {(f) => (
            <Textarea
              id={f}
              maxLength={5000}
              value={form.facebook_caption}
              onChange={(e) => set({ facebook_caption: e.target.value })}
            />
          )}
        </Field>
        {changed && <SaveBar label="Save post text" saving={act.isPending} onUndo={() => setForm(saved)} />}
      </form>
    </Section>
  );
}
