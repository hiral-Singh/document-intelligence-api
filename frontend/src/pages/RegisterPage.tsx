import { AlertCircle, LoaderCircle, Mail } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { getErrorMessage } from "../api/errors";
import { useAuth } from "../auth/AuthContext";
import { PasswordField } from "../components/auth/PasswordField";
import { PageShell } from "../components/layout/PageShell";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function RegisterPage() {
  const navigate = useNavigate();
  const { register } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [emailError, setEmailError] = useState<string>();
  const [passwordError, setPasswordError] = useState<string>();
  const [confirmPasswordError, setConfirmPasswordError] = useState<string>();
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
    const nextPasswordError = !password
      ? "Password is required."
      : password.length < 8
        ? "Password must be at least 8 characters."
        : undefined;
    const nextConfirmPasswordError = !confirmPassword
      ? "Confirm your password."
      : confirmPassword !== password
        ? "Passwords do not match."
        : undefined;

    setEmailError(nextEmailError);
    setPasswordError(nextPasswordError);
    setConfirmPasswordError(nextConfirmPasswordError);
    setRequestError(undefined);

    if (nextEmailError || nextPasswordError || nextConfirmPasswordError) {
      return;
    }

    setIsSubmitting(true);

    try {
      const response = await register({ email: normalizedEmail, password });
      navigate("/login", {
        replace: true,
        state: { message: `${response.message} Please sign in.` },
      });
    } catch (error) {
      setRequestError(getErrorMessage(error));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <PageShell
      eyebrow="Get started"
      title="Create your workspace"
      description="Create an account to upload private documents and ask grounded questions."
    >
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
          autoComplete="new-password"
          error={passwordError}
          disabled={isSubmitting}
          onChange={(value) => {
            setPassword(value);
            setPasswordError(undefined);
          }}
        />

        <PasswordField
          id="confirm-password"
          label="Confirm password"
          value={confirmPassword}
          autoComplete="new-password"
          error={confirmPasswordError}
          disabled={isSubmitting}
          onChange={(value) => {
            setConfirmPassword(value);
            setConfirmPasswordError(undefined);
          }}
        />

        <button
          type="submit"
          disabled={isSubmitting}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 focus:outline-none focus:ring-4 focus:ring-indigo-200 disabled:cursor-not-allowed disabled:bg-indigo-400"
        >
          {isSubmitting && <LoaderCircle className="animate-spin" aria-hidden="true" size={18} />}
          {isSubmitting ? "Creating account…" : "Create account"}
        </button>
      </form>

      <p className="mt-7 text-center text-sm text-slate-600">
        Already have an account?{" "}
        <Link className="font-semibold text-indigo-600 hover:text-indigo-700" to="/login">
          Sign in
        </Link>
      </p>
    </PageShell>
  );
}