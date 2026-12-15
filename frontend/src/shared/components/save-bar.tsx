import { Button } from "@/shared/kit/button";

type Props = Readonly<{ label: string; saving: boolean; onUndo: () => void }>;

/** Sits at the bottom of a form while it has unsaved changes. Its main button submits the form. */
export const SaveBar = ({ label, saving, onUndo }: Props) => (
  <div className="bg-ink text-canvas rounded-panel shadow-float sticky bottom-[calc(4.75rem+env(safe-area-inset-bottom))] z-10 flex items-center justify-between gap-3 py-3 pr-3 pl-5 md:bottom-5">
    <p className="font-semibold">Unsaved changes</p>
    <div className="flex gap-2">
      <Button type="button" look="quiet" className="text-canvas! enabled:hover:bg-canvas/15!" onClick={onUndo}>
        Undo
      </Button>
      <Button className="bg-canvas! text-ink!" busy={saving}>
        {label}
      </Button>
    </div>
  </div>
);
