import type { UseQueryResult } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { useNavigate } from "react-router";
import { useChannel, useCosts } from "@/features/channel/api";
import { useConnections } from "@/features/connections/api";
import { useSchedule } from "@/features/schedule/api";
import { useSeriesList } from "@/features/series/api";
import { useSettings, useSystem } from "@/features/settings/api";
import { useVideos } from "@/features/videos/api";
import { Page } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { Button } from "@/shared/kit/button";
import { Input } from "@/shared/kit/input";
import { Skeleton } from "@/shared/kit/skeleton";
import { AttentionTile } from "./attention-tile";
import { BaseTile } from "./base-tile";
import { CostTile } from "./cost-tile";
import { GoalTile } from "./goal-tile";
import { MakingTile } from "./making-tile";
import { ReviewTile } from "./review-tile";
import { SeriesTile } from "./series-tile";
import { SlateTile } from "./slate-tile";
import type { Place } from "./tile";
import { ViewsTile } from "./views-tile";

const PLACES: Place[] = ["need", "make", "pick", "plan", "view", "goal", "show", "cost", "base"];

export function DashboardPage() {
  return (
    <Page title="Dashboard" action={<NextTopic />}>
      <div className="@container">
        <Bento />
      </div>
    </Page>
  );
}

/** Appears in one piece, so no tile moves when another one's numbers arrive. */
function Bento() {
  const videos = useVideos(undefined, 0);
  const ready = useVideos("ready", 0);
  const review = useVideos("needs_review", 0);
  const partial = useVideos("partial", 0);
  const failed = useVideos("failed", 0);
  const schedule = useSchedule();
  const settings = useSettings();
  const channel = useChannel();
  const costs = useCosts();
  const series = useSeriesList();
  const connections = useConnections();
  const system = useSystem();

  const all: UseQueryResult[] = [videos, ready, review, partial, failed, schedule, settings, channel, costs, series, connections, system];
  const broken = all.find((query) => query.isError && query.data === undefined);

  return (
    <QueryState
      query={broken ?? videos}
      remember="dashboard"
      waitFor={all.some((query) => query.data === undefined)}
      skeleton={<BentoSkeleton />}
    >
      {() =>
        videos.data &&
        ready.data &&
        review.data &&
        partial.data &&
        failed.data &&
        schedule.data &&
        settings.data &&
        channel.data &&
        costs.data &&
        series.data &&
        connections.data &&
        system.data && (
          <div className="bento">
            <AttentionTile
              stopped={[partial.data, review.data, failed.data]}
              batches={videos.data.pending_batches}
              connected={connections.data.connected}
              problems={channel.data.problems}
            />
            <MakingTile page={videos.data} system={system.data} />
            <ReviewTile page={ready.data} />
            <SlateTile schedule={schedule.data} settings={settings.data} />
            <ViewsTile channel={channel.data} />
            <GoalTile channel={channel.data} />
            <SeriesTile series={series.data} />
            <CostTile system={system.data} costs={costs.data} />
            <BaseTile connections={connections.data} system={system.data} />
          </div>
        )
      }
    </QueryState>
  );
}

const BentoSkeleton = () => (
  <div className="bento">
    {PLACES.map((place) => (
      <div key={place} style={{ gridArea: place }} className="surface min-h-40 p-5">
        <Skeleton className="h-4 w-28" />
      </div>
    ))}
  </div>
);

/** Starts a video from here; the Studio asks for the rest. */
function NextTopic() {
  const navigate = useNavigate();
  const [topic, setTopic] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    void navigate(topic.trim() ? `/studio?${new URLSearchParams({ topic: topic.trim() }).toString()}` : "/studio");
  }
  return (
    <form onSubmit={submit} className="flex w-full gap-2 md:w-auto md:min-w-96 xl:min-w-[32rem]">
      <Input
        aria-label="Topic of the next video"
        placeholder="Next video topic"
        maxLength={1000}
        value={topic}
        onChange={(e) => setTopic(e.target.value)}
      />
      <Button>New video</Button>
    </form>
  );
}
