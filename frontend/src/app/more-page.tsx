import { ChevronRight } from "lucide-react";
import { Link } from "react-router";
import { Page } from "@/shared/components/page";
import { NAV } from "./nav";

/** The pages that do not fit the tab bar on phones. */
export const MorePage = () => (
  <Page title="More">
    <ul className="surface divide-y">
      {NAV.slice(1)
        .flatMap((group) => group.links)
        .map(({ to, label, hint, icon: Icon }) => (
          <li key={to}>
            <Link to={to} className="flex items-center gap-4 p-4">
              <Icon aria-hidden className="text-accent size-5 shrink-0" />
              <span className="flex-1">
                <span className="block font-semibold">{label}</span>
                <span className="text-soft text-sm">{hint}</span>
              </span>
              <ChevronRight aria-hidden className="text-soft size-4" />
            </Link>
          </li>
        ))}
    </ul>
  </Page>
);
