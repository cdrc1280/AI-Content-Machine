import { type FormEvent, useState } from "react";
import { Field } from "@/shared/components/field";
import { ThemeSwitch } from "@/shared/components/theme-switch";
import { Button } from "@/shared/kit/button";
import { Input } from "@/shared/kit/input";
import { Logo } from "@/shared/kit/logo";
import { useSignIn } from "./api";

export function SignInPage({ needsSetup }: Readonly<{ needsSetup: boolean }>) {
  const [password, setPassword] = useState("");
  const signIn = useSignIn(needsSetup);

  function submit(event: FormEvent) {
    event.preventDefault();
    signIn.mutate(password);
  }

  return (
    <main className="relative grid min-h-dvh place-items-center p-4">
      <title>Sign in · Offcam Studio</title>
      <div className="absolute top-4 right-4">
        <ThemeSwitch />
      </div>
      <form onSubmit={submit} className="surface grid w-full max-w-sm gap-6 p-6 sm:p-8">
        <div>
          <Logo className="mb-5 h-8" />
          <h1 className="text-2xl font-bold tracking-tight">Offcam Studio</h1>
          <p className="text-soft mt-1">
            {needsSetup ? "Choose a password to protect your studio." : "Enter your studio password."}
          </p>
        </div>
        <Field label="Password" hint={needsSetup ? "At least 10 characters." : undefined}>
          {(id) => (
            <Input
              id={id}
              type="password"
              autoFocus
              required
              minLength={needsSetup ? 10 : 1}
              autoComplete={needsSetup ? "new-password" : "current-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          )}
        </Field>
        <Button size="lg" busy={signIn.isPending}>
          {needsSetup ? "Set password" : "Sign in"}
        </Button>
      </form>
    </main>
  );
}
