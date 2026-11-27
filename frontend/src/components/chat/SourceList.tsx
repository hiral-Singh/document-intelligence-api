import { BookOpen } from "lucide-react";

import type { Source } from "../../types/api";
import { SourceCard } from "./SourceCard";

interface SourceListProps {
  sources: Source[];
}

export function SourceList({ sources }: SourceListProps) {
  if (sources.length === 0) {
    return (
      <p className="mt-4 rounded-xl bg-slate-50 px-4 py-3 text-xs leading-5 text-slate-500">
        No source chunks were returned for this answer.
      </p>
    );
  }

  return (
    <div className="mt-5 border-t border-slate-200 pt-4">
      <div className="mb-3 flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-slate-500">
        <BookOpen aria-hidden="true" size={15} />
        Retrieved sources ({sources.length})
      </div>
      <p className="mb-3 text-xs leading-5 text-slate-500">
        These numbered passages were retrieved as context. They are not sentence-level citations.
      </p>
      <div className="space-y-3">
        {sources.map((source, index) => (
          <SourceCard
            key={`${source.source ?? "source"}-${source.page ?? "page"}-${index}`}
            source={source}
            index={index}
          />
        ))}
      </div>
    </div>
  );
}