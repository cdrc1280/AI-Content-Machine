import { type FormEvent, useState } from "react";
import type { Schemas } from "@/shared/api/client";
import { ConfirmButton } from "@/shared/components/confirm-button";
import { Field } from "@/shared/components/field";
import { Section } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { SectionSkeleton } from "@/shared/components/section-skeleton";
import { formatDateTime } from "@/shared/lib/format";
import { Button } from "@/shared/kit/button";
import { Input } from "@/shared/kit/input";
import { Segmented } from "@/shared/kit/segmented";
import { useAddVoice, useDeleteVoice, useUploadVoiceFile, useVoices } from "./api";

const OWNERS = [
  { value: "me", label: "My voice" },
  { value: "someone_else", label: "Someone else's" },
] as const;

export function VoicesTab() {
  const voices = useVoices();
  return (
    <div className="grid gap-5">
      <p className="bg-caution/12 border-caution/40 rounded-panel border p-4">
        No voice cloning service is set up yet. You can store recordings and consent now; videos use the built-in voices.
      </p>
      <AddVoice />
      <QueryState query={voices} remember="voices-tab-voices" skeleton={<SectionSkeleton rows={1} />}>
        {(data) => (
          <div className="grid gap-5">
            {data.voices.map((voice) => (
              <VoiceCard key={voice.id} voice={voice} />
            ))}
            {data.audit.length > 0 && (
              <Section title="Audit trail" intro="Who and what is recorded here cannot be edited.">
                <ol className="max-h-72 space-y-1.5 overflow-y-auto text-sm">
                  {data.audit.map((line, i) => (
                    <li key={`${line.at}-${i}`} className="flex flex-wrap gap-x-3">
                      <time className="text-soft tabular-nums">{formatDateTime(line.at)}</time>
                      <strong>{line.voice_name}</strong>
                      {line.action}
                    </li>
                  ))}
                </ol>
              </Section>
            )}
          </div>
        )}
      </QueryState>
    </div>
  );
}

function AddVoice() {
  const [name, setName] = useState("");
  const [owner, setOwner] = useState<Schemas["VoiceOwner"]>("me");
  const add = useAddVoice();

  function submit(event: FormEvent) {
    event.preventDefault();
    add.mutate({ name, owner }, { onSuccess: () => setName("") });
  }

  return (
    <Section title="Add a voice" intro="Files are encrypted on this computer.">
      <form onSubmit={submit} className="grid items-end gap-4 sm:grid-cols-[minmax(0,1fr)_18rem_auto]">
        <Field label="Name">
          {(id) => <Input id={id} required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />}
        </Field>
        <Segmented label="Whose voice" value={owner} options={OWNERS} onChange={setOwner} />
        <Button busy={add.isPending}>Add voice</Button>
      </form>
    </Section>
  );
}

function VoiceCard({ voice }: Readonly<{ voice: Schemas["Voice"] }>) {
  const remove = useDeleteVoice();
  return (
    <Section
      title={voice.name}
      intro={voice.blocked ?? "Cleared for cloning."}
      aside={
        <ConfirmButton
          look="danger"
          title={`Delete ${voice.name}?`}
          description="The recording and the consent record are deleted. The audit trail stays."
          confirm="Delete voice"
          disabled={remove.isPending}
          onConfirm={() => remove.mutate(voice.id)}
        >
          Delete
        </ConfirmButton>
      }
    >
      <div className="grid gap-5 sm:grid-cols-2">
        <Upload voice={voice} kind="sample" label="Recording" accept="audio/*" saved={voice.has_sample} />
        {voice.owner === "someone_else" && (
          <Upload
            voice={voice}
            kind="consent"
            label="Signed consent (PDF or photo)"
            accept="application/pdf,image/png,image/jpeg"
            saved={voice.has_consent}
          />
        )}
      </div>
    </Section>
  );
}

type UploadProps = Readonly<{
  voice: Schemas["Voice"];
  kind: "sample" | "consent";
  label: string;
  accept: string;
  saved: boolean;
}>;

function Upload({ voice, kind, label, accept, saved }: UploadProps) {
  const upload = useUploadVoiceFile();
  return (
    <Field
      label={label}
      hint={upload.isPending ? "Uploading…" : saved ? "Saved. Choose a file to replace it." : "Not added yet."}
    >
      {(id) => (
        <input
          id={id}
          type="file"
          accept={accept}
          disabled={upload.isPending}
          className="file:border-edge file:rounded-control text-sm file:mr-3 file:border file:bg-transparent file:px-3 file:py-2 file:font-semibold"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) upload.mutate({ id: voice.id, kind, file });
          }}
        />
      )}
    </Field>
  );
}
