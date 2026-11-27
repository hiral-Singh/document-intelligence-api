import { AlertCircle, CheckCircle2, LoaderCircle, Mail } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { getErrorMessage } from "../api/errors";
import { useAuth } from "../auth/AuthContext";
import { PasswordField } from "../components/auth/PasswordField";
import { PageShell } from "../components/layout/PageShell";

interface LoginLocationState {
  from?: {
    pathname: string;
    search?: string;
    hash?: string;
  };
  message?: string;
}

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login, sessionMessage, clearSessionMessage } = useAuth();
  const locationState = location.state as LoginLocationState | null;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [emailError, setEmailError] = useState<string>();
  const [passwordError, setPasswordError] = useState<string>();
  const [requestError, setRequestError] = useState<string>();
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (isSubmitting) {
      return;
    }

    const normalizedEmail = email.trim();
    const nextEmailError = !normalizedEmail
      ? "Email is required."
      : !EMAIL_PATTERN.test(normalizedEmail)
        ? "Enter a valid email address."
        : undefined;
    const nextPasswordError = password ? undefined : "Password is required.";

    setEmailError(nextEmailError);
    setPasswordError(nextPasswordError);
    setRequestError(undefined);
    clearSessionMessage();

    if (nextEmailError || nextPasswordError) {
      return;
    }

    setIsSubmitting(true);

    try {
      await login({ email: normalizedEmail, password });
      navigate(locationState?.from ?? "/app", { replace: true });
    } catch (error) {
      setRequestError(getErrorMessage(error));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <PageShell
      eyebrow="Welcome back"
      title="Sign in to your workspace"
      description="Continue to your private document intelligence workspace."
    >
      {locationState?.message && (
        <div
          className="mb-6 flex gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800"
          role="status"
        >
          <CheckCircle2 className="mt-0.5 shrink-0" aria-hidden="true" size={18} />
          <span>{locationState.message}</span>
        </div>
      )}

      {sessionMessage && (
        <div
          className="mb-6 flex gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"
          role="status"
        >
          <AlertCircle className="mt-0.5 shrink-0" aria-hidden="true" size={18} />
          <span>{sessionMessage}</span>
        </div>
      )}

      {requestError && (
        <div
          className="mb-6 flex gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
          role="alert"
        >
          <AlertCircle className="mt-0.5 shrink-0" aria-hidden="true" size={18} />
          <span>{requestError}</span>
        </div>
      )}

      <form className="space-y-5" noValidate onSubmit={handleSubmit}>
        <div>
          <label className="mb-2 block text-sm font-medium text-slate-700" htmlFor="email">
            Email address
          </label>
          <div className="relative">
            <Mail
              aria-hidden="true"
              className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
              size={18}
            />
            <input
              id="email"
              type="email"
              value={email}
              autoComplete="email"
              required
              disabled={isSubmitting}
              aria-invalid={Boolean(emailError)}
              aria-describedby={emailError ? "email-error" : undefined}
              onChange={(event) => {
                setEmail(event.target.value);
                setEmailError(undefined);
              }}
              className="w-full rounded-xl border border-slate-300 bg-white py-3 pl-11 pr-4 text-sm text-slate-950 outline-none transition placeholder:text-slate-400 focus:border-indigo-500 focus:ring-4 focus:ring-indigo-100 disabled:cursor-not-allowed disabled:bg-slate-100"
              placeholder="you@example.com"
            />
          </div>
          {emailError && (
            <p id="email-error" className="mt-1.5 text-sm text-rose-600">
              {emailError}
            </p>
          )}
        </div>

        <PasswordField
          id="password"
          label="Password"
          value={password}
          autoComplete="current-password"
          error={passwordError}
          disabled={isSubmitting}
          onChange={(value) => {
            setPassword(value);
            setPasswordError(undefined);
          }}
        />

        <button
          type="submit"
          disabled={isSubmitting}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 focus:outline-none focus:ring-4 focus:ring-indigo-200 disabled:cursor-not-allowed disabled:bg-indigo-400"
        >
          {isSubmitting && <LoaderCircle className="animate-spin" aria-hidden="true" size={18} />}
          {isSubmitting ? "Signing in…" : "Sign in"}
        </button>
      </form>

      <p className="mt-7 text-center text-sm text-slate-600">
        New to Document Intelligence?{" "}
        <Link className="font-semibold text-indigo-600 hover:text-indigo-700" to="/register">
          Create an account
        </Link>
      </p>
    </PageShell>
  );
}