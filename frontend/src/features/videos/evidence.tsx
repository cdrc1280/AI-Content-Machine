import type { Schemas } from "@/shared/api/client";
import { Out } from "@/shared/components/out";
import { Section } from "@/shared/components/page";
import { formatCount } from "@/shared/lib/format";

type Video = Schemas["VideoDetail"];

/** Where the facts and the material come from, what a machine made, and what it took. */
export function Evidence({ video }: Readonly<{ video: Video }>) {
  const supported = video.claims.filter((c) => c.status === "supported");
  const { cost } = video;
  return (
    <>
      {supported.length > 0 && (
        <Section title="Checked claims">
          <ul className="divide-y">
            {supported.map((claim) => {
              const source = video.sources.find((s) => s.id === claim.source_id);
              return (
                <li key={claim.id} className="py-3 first:pt-0 last:pb-0">
                  <p>{claim.text}</p>
                  {source && (
                    <p className="mt-0.5 text-sm break-words">
                      <Out href={source.url}>{source.title}</Out>
                      {source.published_at && <span className="text-soft"> {source.published_at}</span>}
                      {source.added_by === "owner" && <span className="text-soft"> added by you</span>}
                    </p>
                  )}
                  {source?.excerpt && (
                    <blockquote className="text-soft mt-1 border-l-2 pl-3 text-sm">{source.excerpt}</blockquote>
                  )}
                </li>
              );
            })}
          </ul>
        </Section>
      )}
      <Section title="Made with">
        <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
          {video.angle && <Row label="Angle" value={video.angle} />}
          {video.ai_use && <Row label="Written by" value={video.ai_use.script} />}
          {video.ai_use && <Row label="Voice" value={video.ai_use.voice} />}
          {video.ai_use && <Row label="Pictures" value={video.ai_use.pictures ?? "Stock footage"} />}
          {video.ai_use?.narrator && <Row label="Narrator" value={video.ai_use.narrator} />}
          <Row label="Claude use" value={`${formatCount(cost.tokens)} tokens, covered by your plan`} />
        </dl>
        {video.assets.length > 0 && (
          <details className="mt-5">
            <summary className="cursor-pointer font-semibold">Licenses ({video.assets.length})</summary>
            <ul className="mt-3 space-y-2 text-sm">
              {video.assets.map((asset) => (
                <li key={`${asset.kind}-${asset.key}`} className="break-words">
                  <span className="font-semibold">{asset.kind}</span> {asset.key}: {asset.license}
                  {asset.author && `, by ${asset.author}`}{" "}
                  {asset.source?.startsWith("http") && <Out href={asset.source}>Source</Out>}
                </li>
              ))}
            </ul>
          </details>
        )}
      </Section>
    </>
  );
}

const Row = ({ label, value }: Readonly<{ label: string; value: string }>) => (
  <div>
    <dt className="text-soft text-sm">{label}</dt>
    <dd className="font-medium">{value}</dd>
  </div>
);
