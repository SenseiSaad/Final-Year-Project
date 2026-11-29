"use client";

import { useSearchParams } from "next/navigation";
import { useId, useState, type FormEvent, type ReactNode } from "react";

import { useTransitionRouter } from "@/components/motion/TransitionProvider";
import { Button } from "@/components/ui/Button";
import { Field, Input } from "@/components/ui/Field";
import { acceptInvite, changePassword, forgotPassword, login, resetPassword, signup } from "@/lib/auth";
import { errorMessage } from "@/lib/workspace-api";

import { AuthLink, AuthShell } from "./AuthShell";

const RULE = "At least 10 characters";

/* Shared submit handling: busy flag and one error line */
function useAction(run: () => Promise<unknown>, done: () => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      await run();
      done();
    } catch (failure) {
      setError(errorMessage(failure));
      setBusy(false);
    }
  }
  return { busy, error, submit };
}

function Form({ onSubmit, error, children, busy, label }: { onSubmit: (e: FormEvent) => void; error?: string; children: ReactNode; busy: boolean; label: string }) {
  return (
    <form onSubmit={onSubmit} className="grid gap-5" noValidate>
      {children}
      {error && <p role="alert" className="text-[14px] text-danger">{error}</p>}
      <Button type="submit" size="lg" loading={busy} className="w-full">{label}</Button>
    </form>
  );
}

export function LoginForm() {
  const { go } = useTransitionRouter();
  const id = useId();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, submit } = useAction(
    () => login(email, password).then((session) => (session.user.must_change_password ? go("/change-password", { replace: true }) : go("/workspace", { replace: true, mark: true }))),
    () => undefined,
  );
  return (
    <AuthShell
      title="Sign in"
      intro="Use the email and password for your workspace."
      footer={<>New here? <AuthLink href="/signup">Create a workspace</AuthLink></>}
    >
      <Form onSubmit={submit} error={error} busy={busy} label="Sign in">
        <Field htmlFor={`${id}-email`} label="Email">
          <Input id={`${id}-email`} type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field htmlFor={`${id}-pw`} label="Password">
          <Input id={`${id}-pw`} type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <p className="text-[14px]"><AuthLink href="/forgot-password">Forgot your password?</AuthLink></p>
      </Form>
    </AuthShell>
  );
}

export function SignupForm() {
  const { go } = useTransitionRouter();
  const id = useId();
  const [v, setV] = useState({ display_name: "", workspace_name: "", email: "", password: "" });
  const set = (key: keyof typeof v) => (e: { target: { value: string } }) => setV({ ...v, [key]: e.target.value });
  const { busy, error, submit } = useAction(() => signup(v), () => go("/workspace", { replace: true, mark: true }));
  return (
    <AuthShell
      title="Create your workspace"
      intro="You become its Owner. People join later by invitation."
      footer={<>Already have an account? <AuthLink href="/login">Sign in</AuthLink></>}
    >
      <Form onSubmit={submit} error={error} busy={busy} label="Create workspace">
        <Field htmlFor={`${id}-name`} label="Your name">
          <Input id={`${id}-name`} autoComplete="name" required value={v.display_name} onChange={set("display_name")} />
        </Field>
        <Field htmlFor={`${id}-ws`} label="Workspace name" hint="Optional">
          <Input id={`${id}-ws`} value={v.workspace_name} onChange={set("workspace_name")} />
        </Field>
        <Field htmlFor={`${id}-email`} label="Email">
          <Input id={`${id}-email`} type="email" autoComplete="username" required value={v.email} onChange={set("email")} />
        </Field>
        <Field htmlFor={`${id}-pw`} label="Password" hint={RULE}>
          <Input id={`${id}-pw`} type="password" autoComplete="new-password" required value={v.password} onChange={set("password")} />
        </Field>
      </Form>
    </AuthShell>
  );
}

export function ForgotForm() {
  const id = useId();
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const { busy, error, submit } = useAction(() => forgotPassword(email), () => setSent(true));
  return (
    <AuthShell title="Reset your password" intro="Enter your email. If an account exists, we send a link that works for one hour." footer={<AuthLink href="/login">Back to sign in</AuthLink>}>
      {sent ? (
        <p role="status" className="text-[15px] leading-[24px] text-ink-2">If that email has an account, a reset link is on its way.</p>
      ) : (
        <Form onSubmit={submit} error={error} busy={busy} label="Send reset link">
          <Field htmlFor={`${id}-email`} label="Email">
            <Input id={`${id}-email`} type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
        </Form>
      )}
    </AuthShell>
  );
}

export function ResetForm() {
  const token = useSearchParams().get("token") ?? "";
  const { go } = useTransitionRouter();
  const id = useId();
  const [password, setPassword] = useState("");
  const { busy, error, submit } = useAction(() => resetPassword(token, password), () => go("/login", { replace: true }));
  return (
    <AuthShell title="Choose a new password" footer={<AuthLink href="/login">Back to sign in</AuthLink>}>
      <Form onSubmit={submit} error={error ?? (token ? undefined : "This link is missing its token.")} busy={busy} label="Save password">
        <Field htmlFor={`${id}-pw`} label="New password" hint={RULE}>
          <Input id={`${id}-pw`} type="password" autoComplete="new-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
      </Form>
    </AuthShell>
  );
}

export function AcceptInviteForm() {
  const token = useSearchParams().get("token") ?? "";
  const { go } = useTransitionRouter();
  const id = useId();
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, submit } = useAction(() => acceptInvite(token, name, password), () => go("/workspace", { replace: true, mark: true }));
  return (
    <AuthShell title="Join the workspace" intro="Choose a name and a password to accept your invitation.">
      <Form onSubmit={submit} error={error ?? (token ? undefined : "This link is missing its token.")} busy={busy} label="Join workspace">
        <Field htmlFor={`${id}-name`} label="Your name">
          <Input id={`${id}-name`} autoComplete="name" required value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field htmlFor={`${id}-pw`} label="Password" hint={RULE}>
          <Input id={`${id}-pw`} type="password" autoComplete="new-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
      </Form>
    </AuthShell>
  );
}

export function ChangePasswordForm() {
  const { go } = useTransitionRouter();
  const id = useId();
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const { busy, error, submit } = useAction(() => changePassword(current, password), () => go("/workspace", { replace: true, mark: true }));
  return (
    <AuthShell title="Change your password" intro="Your account was created with a temporary password. Choose your own to continue.">
      <Form onSubmit={submit} error={error} busy={busy} label="Save password">
        <Field htmlFor={`${id}-cur`} label="Temporary password">
          <Input id={`${id}-cur`} type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} />
        </Field>
        <Field htmlFor={`${id}-pw`} label="New password" hint={RULE}>
          <Input id={`${id}-pw`} type="password" autoComplete="new-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
      </Form>
    </AuthShell>
  );
}
