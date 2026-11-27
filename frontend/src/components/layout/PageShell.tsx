import type { ReactNode } from "react";
import { FileText } from "lucide-react";

interface PageShellProps {
  eyebrow: string;
  title: string;
  description: string;
  children?: ReactNode;
}

export function PageShell({ eyebrow, title, description, children }: PageShellProps) {
  return (
    <main className="min-h-screen bg-slate-50 px-6 py-10 text-slate-950 sm:px-10 lg:px-16">
      <div className="mx-auto max-w-6xl">
        <header className="flex items-center gap-3">
          <span className="flex size-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <FileText aria-hidden="true" size={20} />
          </span>
          <div>
            <p className="text-sm font-semibold tracking-wide text-slate-950">
              Document Intelligence
            </p>
            <p className="text-xs text-slate-500">Grounded answers from your documents</p>
          </div>
        </header>

        <section className="mt-20 max-w-2xl rounded-3xl border border-slate-200 bg-white p-8 shadow-sm sm:p-12">
          <p className="text-sm font-semibold uppercase tracking-[0.16em] text-indigo-600">
            {eyebrow}
          </p>
          <h1 className="mt-4 text-4xl font-semibold tracking-tight text-slate-950 sm:text-5xl">
            {title}
          </h1>
          <p className="mt-5 max-w-xl text-base leading-7 text-slate-600">
            {description}
          </p>
          {children && <div className="mt-8">{children}</div>}
        </section>
      </div>
    </main>
  );
}