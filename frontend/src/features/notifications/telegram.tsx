import { Check } from "lucide-react";
import { toast } from "sonner";
import type { Schemas } from "@/shared/api/client";
import { ConfirmButton } from "@/shared/components/confirm-button";
import { Out } from "@/shared/components/out";
import { Button } from "@/shared/kit/button";
import { useDisconnectTelegram, useFinishTelegram, useStartTelegram, useTestTelegram } from "./api";

export const Telegram = ({ state }: Readonly<{ state: Schemas["TelegramState"] }>) =>
  state.connected ? <Connected lastError={state.last_error} /> : <Setup tokenSet={state.token_set} />;

function Connected({ lastError }: Readonly<{ lastError: string | null }>) {
  const test = useTestTelegram();
  const disconnect = useDisconnectTelegram();
  return (
    <>
      <p className="text-live flex items-center gap-1.5 font-semibold">
        <Check aria-hidden className="size-4" />
        Connected
      </p>
      {lastError && <p className="text-danger mt-2 break-words">The last message was not delivered. {lastError}</p>}
      <div className="mt-4 flex flex-wrap gap-2">
        <Button
          type="button"
          look="outline"
          busy={test.isPending}
          onClick={() => test.mutate(undefined, { onSuccess: () => toast.success("Test sent. Check Telegram.") })}
        >
          Send a test
        </Button>
        <ConfirmButton
          look="danger"
          title="Disconnect Telegram?"
          description="Messages stop. You can connect again later. The bot token stays in .env until you remove it there."
          confirm="Disconnect"
          disabled={disconnect.isPending}
          onConfirm={() => disconnect.mutate()}
        >
          Disconnect
        </ConfirmButton>
      </div>
    </>
  );
}

function Setup({ tokenSet }: Readonly<{ tokenSet: boolean }>) {
  const start = useStartTelegram();
  const finish = useFinishTelegram();
  const link = start.data;

  return (
    <ol className="grid gap-6">
      <li>
        <h3 className="font-bold">1. Create your bot</h3>
        <p className="text-soft mt-1">
          In Telegram, open <Out href="https://t.me/BotFather">@BotFather</Out>, send <code>/newbot</code> and answer its two
          questions. It replies with a token.
        </p>
      </li>
      <li>
        <h3 className="font-bold">2. Add the token to .env</h3>
        <p className="text-soft mt-1">
          {tokenSet ? (
            <>
              <code>TELEGRAM_BOT_TOKEN</code> is set.
            </>
          ) : (
            <>
              Put it after <code>TELEGRAM_BOT_TOKEN=</code> in the <code>.env</code> file on this computer, run{" "}
              <code>docker compose up -d</code>, then reload this page. Treat it like a password.
            </>
          )}
        </p>
        <Button
          type="button"
          className="mt-3"
          look={link ? "outline" : "primary"}
          busy={start.isPending}
          disabled={!tokenSet}
          onClick={() => start.mutate()}
        >
          Next
        </Button>
      </li>
      {link && (
        <li>
          <h3 className="font-bold">3. Say hello to your bot</h3>
          <p className="text-soft mt-1">
            Open <Out href={link.url}>@{link.bot}</Out> and press Start. On another phone or app, send it this message instead:{" "}
            <code className="break-all">{link.command}</code>
          </p>
          <Button
            type="button"
            className="mt-3"
            busy={finish.isPending}
            onClick={() => finish.mutate(undefined, { onSuccess: () => toast.success("Telegram is connected") })}
          >
            I pressed Start
          </Button>
        </li>
      )}
    </ol>
  );
}
