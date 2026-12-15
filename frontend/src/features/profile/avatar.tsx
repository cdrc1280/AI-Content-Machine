import { User } from "lucide-react";
import { photoUrl } from "./api";

type Props = Readonly<{ name?: string; photoVersion?: string | null; className: string }>;

const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => word[0]?.toUpperCase())
    .filter((_, i, all) => i === 0 || i === all.length - 1)
    .join("");

export const Avatar = ({ name = "", photoVersion, className }: Props) => (
  <span
    aria-hidden
    data-value=""
    className={`bg-accent text-on-accent rounded-control grid shrink-0 place-items-center overflow-hidden font-bold ${className}`}
  >
    {photoVersion ? (
      <img src={photoUrl(photoVersion)} alt="" className="size-full object-cover" />
    ) : (
      initials(name) || <User className="size-1/2" />
    )}
  </span>
);
