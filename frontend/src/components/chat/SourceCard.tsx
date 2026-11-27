import { ChevronDown, FileText } from "lucide-react";

import type { Source } from "../../types/api";

interface SourceCardProps {
  source: Source;
  index: number;
}

export function getSourceFilename(sourcePath: string | null): string {
  if (!sourcePath) {
    return "Unknown document";
  }

  const segments = sourcePath.split(/[\\/]/);
  return segments.at(-1) || "Unknown document";
}

export function getSourcePageLabel(source: Source): string | null {
  if (source.page_label?.trim()) {
    return `Page ${source.page_label.trim()}`;
  }

  if (typeof source.page === "number") {
    return `Page ${source.page + 1}`;
  }

  return null;
}

export function SourceCard({ source, index }: SourceCardProps) {
  const filename = getSourceFilename(source.source);
  const pageLabel = getSourcePageLabel(source);

  return (
    <article className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
      <div className="flex items-start gap-3">
        <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-indigo-100 text-xs font-bold text-indigo-700">
          {index + 1}
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <FileText className="shrink-0 text-slate-400" aria-hidden="true" size={16} />
            <p className="max-w-full truncate text-sm font-semibold text-slate-900">
              {filename}
            </p>
            <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-slate-500 ring-1 ring-slate-200">
              {source.file_type ?? "document"}
            </span>
            {pageLabel && (
              <span className="text-xs font-medium text-slate-500">{pageLabel}</span>
            )}
          </div>

          <details className="group mt-3">
            <summary className="flex cursor-pointer list-none items-center gap-1.5 text-xs font-semibold text-indigo-700 hover:text-indigo-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500">
              View retrieved passage
              <ChevronDown
                className="transition-transform group-open:rotate-180"
                aria-hidden="true"
                size={15}
              />
            </summary>
            <p className="mt-3 whitespace-pre-wrap border-l-2 border-indigo-200 pl-3 text-sm leading-6 text-slate-600">
              {source.content}
            </p>
          </details>
        </div>
      </div>
    </article>
  );
}