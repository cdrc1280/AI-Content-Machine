import { NotificationsTab } from "@/features/notifications/notifications-tab";
import { Page } from "@/shared/components/page";
import { QueryState } from "@/shared/components/query-state";
import { Tabs } from "@/shared/components/tabs";
import { useProfile } from "./api";
import { DetailsGhost, DetailsTab } from "./details-tab";
import { SecurityTab } from "./security-tab";

const TABS = [
  { id: "details", to: "/profile", label: "Details" },
  { id: "notifications", to: "/profile/notifications", label: "Notifications" },
  { id: "security", to: "/profile/security", label: "Security" },
] as const;

export function ProfilePage({ tab }: Readonly<{ tab: (typeof TABS)[number]["id"] }>) {
  const profile = useProfile();
  return (
    <Page title="Profile">
      <Tabs label="Profile sections" tabs={TABS.map((t) => ({ ...t, current: t.id === tab }))} />
      {tab === "details" && (
        <QueryState query={profile} remember="profile" skeleton={<DetailsGhost />}>
          {(saved) => <DetailsTab saved={saved} />}
        </QueryState>
      )}
      {tab === "notifications" && <NotificationsTab />}
      {tab === "security" && <SecurityTab />}
    </Page>
  );
}
