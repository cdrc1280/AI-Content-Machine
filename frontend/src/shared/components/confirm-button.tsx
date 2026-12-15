import { type ReactNode, useId, useRef } from "react";
import { Button, type ButtonProps } from "@/shared/kit/button";

type Props = Readonly<{
  title: string;
  description: string;
  confirm: string;
  onConfirm: () => void;
  look?: ButtonProps["look"];
  size?: ButtonProps["size"];
  disabled?: boolean;
  children: ReactNode;
}>;

export function ConfirmButton({ title, description, confirm, onConfirm, look = "outline", size, disabled, children }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  return (
    <>
      <Button type="button" look={look} size={size} disabled={disabled} onClick={() => dialog.current?.showModal()}>
        {children}
      </Button>
      <dialog
        ref={dialog}
        role="alertdialog"
        aria-labelledby={`${id}-title`}
        aria-describedby={`${id}-text`}
        className="bg-panel text-ink rounded-panel shadow-float m-auto w-[min(28rem,calc(100vw-2rem))] border p-6 backdrop:bg-black/55"
      >
        <h2 id={`${id}-title`} className="text-lg font-bold">
          {title}
        </h2>
        <p id={`${id}-text`} className="text-soft mt-2">
          {description}
        </p>
        <div className="mt-6 flex flex-wrap justify-end gap-2">
          <Button type="button" look="outline" onClick={() => dialog.current?.close()}>
            Go back
          </Button>
          <Button
            type="button"
            look={look === "danger" ? "danger" : "primary"}
            onClick={() => {
              dialog.current?.close();
              onConfirm();
            }}
          >
            {confirm}
          </Button>
        </div>
      </dialog>
    </>
  );
}
