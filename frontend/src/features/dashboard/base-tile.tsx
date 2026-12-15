import { Link } from "react-router";
import { hasStockKey } from "@/features/connections/api";
import type { Schemas } from "@/shared/api/client";
import { formatBytes } from "@/shared/lib/format";
import { Tile } from "./tile";

const PLATFORMS = { youtube: "YouTube", facebook: "Facebook", tiktok: "TikTok" };

type Props = Readonly<{ connections: Schemas["Connections"]; system: Schemas["SystemState"] }>;

/** What the studio runs on. */
export const BaseTile = ({ connections, system }: Props) => (
  <Tile place="base" title="Connections" more={{ to: "/connections", label: "Manage" }}>
    <dl className="grid gap-2 text-sm">
      {Object.entries(PLATFORMS).map(([id, name]) => (
        <Connection key={id} name={name} ok={connections.connected.includes(id)} />
      ))}
      <Connection name="Stock footage" ok={hasStockKey(connections)} />
      <div className="mt-1 flex justify-between gap-3 border-t pt-3">
        <dt>Free disk space</dt>
        <dd className="tabular-nums">{formatBytes(system.free_bytes)}</dd>
      </div>
      <div className="flex justify-between gap-3">
        <dt>Your videos</dt>
        <dd className="tabular-nums">{formatBytes(system.videos_bytes)}</dd>
      </div>
    </dl>
  </Tile>
);

const Connection = ({ name, ok }: Readonly<{ name: string; ok: boolean }>) => (
  <div className="flex justify-between gap-3">
    <dt>{name}</dt>
    <dd className={ok ? "text-live font-semibold" : ""}>
      {ok ? (
        "Connected"
      ) : (
        <Link to="/connections" aria-label={`Connect ${name}`} className="text-accent font-semibold underline-offset-4 hover:underline">
          Connect
        </Link>
      )}
    </dd>
  </div>
);
