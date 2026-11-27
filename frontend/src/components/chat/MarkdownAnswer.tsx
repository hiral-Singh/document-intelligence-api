import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

interface MarkdownAnswerProps {
  children: string;
}

function normalizeSafeBreakTags(markdown: string): string {
  return markdown.replace(/<br\s*\/?\s*>/gi, "  \n");
}

export function MarkdownAnswer({ children }: MarkdownAnswerProps) {
  return (
    <div className="min-w-0 text-sm leading-7 text-slate-700">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children: content }) => (
            <h1 className="mb-3 mt-5 text-xl font-semibold text-slate-950 first:mt-0">
              {content}
            </h1>
          ),
          h2: ({ children: content }) => (
            <h2 className="mb-3 mt-5 text-lg font-semibold text-slate-950 first:mt-0">
              {content}
            </h2>
          ),
          h3: ({ children: content }) => (
            <h3 className="mb-2 mt-4 text-base font-semibold text-slate-900 first:mt-0">
              {content}
            </h3>
          ),
          h4: ({ children: content }) => (
            <h4 className="mb-2 mt-4 text-sm font-semibold text-slate-900 first:mt-0">
              {content}
            </h4>
          ),
          p: ({ children: content }) => (
            <p className="my-3 whitespace-pre-wrap first:mt-0 last:mb-0">{content}</p>
          ),
          strong: ({ children: content }) => (
            <strong className="font-semibold text-slate-900">{content}</strong>
          ),
          em: ({ children: content }) => <em className="italic">{content}</em>,
          ul: ({ children: content }) => (
            <ul className="my-3 list-disc space-y-1 pl-6">{content}</ul>
          ),
          ol: ({ children: content }) => (
            <ol className="my-3 list-decimal space-y-1 pl-6">{content}</ol>
          ),
          li: ({ children: content }) => <li className="pl-1">{content}</li>,
          blockquote: ({ children: content }) => (
            <blockquote className="my-4 border-l-4 border-indigo-200 bg-indigo-50/60 px-4 py-2 text-slate-600">
              {content}
            </blockquote>
          ),
          a: ({ children: content, href }) => (
            <a
              href={href}
              target="_blank"
              rel="noreferrer"
              className="font-medium text-indigo-600 underline decoration-indigo-300 underline-offset-2 hover:text-indigo-700"
            >
              {content}
            </a>
          ),
          table: ({ children: content }) => (
            <div className="my-4 max-w-full overflow-x-auto rounded-xl border border-slate-200">
              <table className="min-w-full border-collapse text-left text-sm">
                {content}
              </table>
            </div>
          ),
          thead: ({ children: content }) => (
            <thead className="bg-slate-100 text-slate-900">{content}</thead>
          ),
          th: ({ children: content }) => (
            <th className="whitespace-nowrap border-b border-slate-200 px-4 py-2 font-semibold">
              {content}
            </th>
          ),
          td: ({ children: content }) => (
            <td className="border-b border-slate-100 px-4 py-2 align-top last:border-b-0">
              {content}
            </td>
          ),
          pre: ({ children: content }) => (
            <pre className="my-4 max-w-full overflow-x-auto rounded-xl bg-slate-950 p-4 text-xs leading-6 text-slate-100">
              {content}
            </pre>
          ),
          code: ({ children: content, className }) => {
            const isBlock = Boolean(className) || String(content).includes("\n");
            return (
              <code
                className={
                  isBlock
                    ? `block min-w-max font-mono ${className ?? ""}`
                    : "rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[0.9em] text-slate-800"
                }
              >
                {content}
              </code>
            );
          },
        }}
      >
        {normalizeSafeBreakTags(children)}
      </ReactMarkdown>
    </div>
  );
}
