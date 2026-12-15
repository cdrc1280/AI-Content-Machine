import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, Navigate, RouterProvider } from "react-router";
import { Toaster } from "sonner";
import { Layout } from "@/app/layout";
import { MorePage } from "@/app/more-page";
import { useAuth } from "@/features/auth/api";
import { SignInPage } from "@/features/auth/sign-in-page";
import { ChannelPage } from "@/features/channel/channel-page";
import { ConnectionsPage } from "@/features/connections/connections-page";
import { DashboardPage } from "@/features/dashboard/dashboard-page";
import { LibraryPage } from "@/features/library/library-page";
import { ProfilePage } from "@/features/profile/profile-page";
import { SchedulePage } from "@/features/schedule/schedule-page";
import { SeriesDetailPage } from "@/features/series/series-detail-page";
import { SeriesPage } from "@/features/series/series-page";
import { SettingsPage } from "@/features/settings/settings-page";
import { StudioPage } from "@/features/studio/studio-page";
import { VideoPage } from "@/features/videos/video-page";
import { VideosPage } from "@/features/videos/videos-page";
import { queryClient } from "@/shared/api/query-client";
import { Logo } from "@/shared/kit/logo";
import { QueryState } from "@/shared/components/query-state";
import "./index.css";

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: "/", element: <DashboardPage /> },
      { path: "/studio", element: <StudioPage /> },
      { path: "/videos", element: <VideosPage /> },
      { path: "/videos/:id", element: <VideoPage /> },
      { path: "/series", element: <SeriesPage /> },
      { path: "/series/:id", element: <SeriesDetailPage /> },
      { path: "/library", element: <LibraryPage tab="styles" /> },
      { path: "/library/narrators", element: <LibraryPage tab="narrators" /> },
      { path: "/library/voices", element: <LibraryPage tab="voices" /> },
      { path: "/library/music", element: <LibraryPage tab="music" /> },
      { path: "/channel", element: <ChannelPage /> },
      { path: "/more", element: <MorePage /> },
      { path: "/schedule", element: <SchedulePage /> },
      { path: "/connections", element: <ConnectionsPage /> },
      { path: "/settings", element: <SettingsPage /> },
      { path: "/profile", element: <ProfilePage tab="details" /> },
      { path: "/profile/notifications", element: <ProfilePage tab="notifications" /> },
      { path: "/profile/security", element: <ProfilePage tab="security" /> },
      { path: "*", element: <Navigate to="/" replace /> },
    ],
  },
]);

function App() {
  const auth = useAuth();
  return (
    <QueryState
      query={auth}
      skeleton={
        <div className="grid min-h-dvh place-items-center">
          <Logo className="h-8 animate-pulse" />
        </div>
      }
    >
      {(state) => (state.signed_in ? <RouterProvider router={router} /> : <SignInPage needsSetup={state.needs_setup} />)}
    </QueryState>
  );
}

const root = document.getElementById("root");
if (!root) throw new Error("Missing #root");
createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
      <Toaster
        position="top-right"
        mobileOffset={{ top: 64 }}
        toastOptions={{
          unstyled: true,
          classNames: {
            toast:
              "font-sans! text-[0.9375rem]! bg-ink text-canvas rounded-panel shadow-float flex w-full items-center gap-3 px-4 py-3 font-medium",
            icon: "shrink-0",
          },
        }}
      />
    </QueryClientProvider>
  </StrictMode>,
);
