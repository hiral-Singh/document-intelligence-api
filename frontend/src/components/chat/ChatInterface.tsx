import {
  AlertCircle,
  Bot,
  LoaderCircle,
  Send,
  ShieldCheck,
  Sparkles,
  User,
} from "lucide-react";
import {
  type FormEvent,
  type KeyboardEvent,
  useEffect,
  useRef,
  useState,
} from "react";

import { getErrorMessage } from "../../api/errors";
import { submitQuestion } from "../../api/questions";
import type { AskResponse, DocumentSummary } from "../../types/api";
import { MarkdownAnswer } from "./MarkdownAnswer";
import { SourceList } from "./SourceList";

type ExchangeStatus = "pending" | "complete" | "error";

interface ChatExchange {
  id: number;
  question: string;
  scopeLabel: string;
  status: ExchangeStatus;
  response?: AskResponse;
  errorMessage?: string;
}

interface ChatInterfaceProps {
  selectedDocument: DocumentSummary | null;
}

const EXAMPLE_QUESTIONS = [
  "Summarize the main topics covered.",
  "What are the key conclusions?",
  "List all the major points in the documents.",
];

export function ChatInterface({ selectedDocument }: ChatInterfaceProps) {
  const [question, setQuestion] = useState("");
  const [exchanges, setExchanges] = useState<ChatExchange[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const submissionLockRef = useRef(false);
  const nextIdRef = useRef(1);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const endOfMessagesRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endOfMessagesRef.current?.scrollIntoView({ block: "nearest" });
  }, [exchanges]);

  async function askQuestion() {
    const trimmedQuestion = question.trim();

    if (!trimmedQuestion || submissionLockRef.current) {
      return;
    }

    submissionLockRef.current = true;
    setIsSubmitting(true);
    setQuestion("");

    const exchangeId = nextIdRef.current;
    const submittedDocumentId = selectedDocument?.document_id;
    const submittedScopeLabel = selectedDocument?.filename ?? "All documents";
    nextIdRef.current += 1;

    setExchanges((current) => [
      ...current,
      {
        id: exchangeId,
        question: trimmedQuestion,
        scopeLabel: submittedScopeLabel,
        status: "pending",
      },
    ]);

    try {
      const response = await submitQuestion(trimmedQuestion, submittedDocumentId);
      setExchanges((current) =>
        current.map((exchange) =>
          exchange.id === exchangeId
            ? { ...exchange, status: "complete", response }
            : exchange,
        ),
      );
    } catch (error) {
      setExchanges((current) =>
        current.map((exchange) =>
          exchange.id === exchangeId
            ? {
                ...exchange,
                status: "error",
                errorMessage: getErrorMessage(error),
              }
            : exchange,
        ),
      );
    } finally {
      submissionLockRef.current = false;
      setIsSubmitting(false);
      textareaRef.current?.focus();
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void askQuestion();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void askQuestion();
    }
  }

  function chooseExample(prompt: string) {
    setQuestion(prompt);
    textareaRef.current?.focus();
  }

  return (
    <div className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
      <header className="flex flex-col gap-4 border-b border-slate-200 px-5 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-7">
        <div className="flex items-start gap-3">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-violet-50 text-violet-600">
            <Sparkles aria-hidden="true" size={20} />
          </span>
          <div>
            <h2 className="text-lg font-semibold text-slate-950">Ask your documents</h2>
            <p className="mt-1 text-sm leading-6 text-slate-500">
              Searching: {selectedDocument?.filename ?? "All documents"}
            </p>
          </div>
        </div>
        <span className="inline-flex w-fit items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700">
          <ShieldCheck aria-hidden="true" size={15} />
          Grounded in retrieved context
        </span>
      </header>

      <div className="max-h-[42rem] min-h-[28rem] overflow-y-auto bg-slate-50/60 px-4 py-6 sm:px-7" aria-live="polite">
        {exchanges.length === 0 ? (
          <div className="flex min-h-[23rem] flex-col items-center justify-center text-center">
            <span className="flex size-14 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-600">
              <Bot aria-hidden="true" size={27} />
            </span>
            <h3 className="mt-5 text-lg font-semibold text-slate-950">
              Ask questions about your uploaded documents
            </h3>
            <p className="mt-2 max-w-lg text-sm leading-6 text-slate-500">
              Answers are generated from source chunks retrieved across your private document collection.
            </p>
            <div className="mt-6 flex max-w-2xl flex-wrap justify-center gap-2">
              {EXAMPLE_QUESTIONS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => chooseExample(prompt)}
                  className="rounded-full border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-600 shadow-sm transition hover:border-indigo-300 hover:text-indigo-700 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="space-y-7">
            {exchanges.map((exchange) => (
              <div key={exchange.id} className="space-y-4">
                <div className="ml-auto flex max-w-3xl justify-end gap-3">
                  <div className="rounded-2xl rounded-tr-md bg-indigo-600 px-4 py-3 text-sm leading-6 text-white shadow-sm">
                    <p className="whitespace-pre-wrap">{exchange.question}</p>
                    <p className="mt-1 text-xs text-indigo-100">
                      Scope: {exchange.scopeLabel}
                    </p>
                  </div>
                  <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-indigo-100 text-indigo-700">
                    <User aria-hidden="true" size={17} />
                  </span>
                </div>

                <div className="flex max-w-4xl gap-3">
                  <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-violet-100 text-violet-700">
                    <Bot aria-hidden="true" size={18} />
                  </span>

                  {exchange.status === "pending" && (
                    <div className="flex items-center gap-3 rounded-2xl rounded-tl-md border border-slate-200 bg-white px-4 py-4 text-sm text-slate-600 shadow-sm" role="status">
                      <LoaderCircle className="animate-spin text-violet-600" aria-hidden="true" size={18} />
                      Retrieving context and generating an answer...
                    </div>
                  )}

                  {exchange.status === "error" && (
                    <div className="flex gap-3 rounded-2xl rounded-tl-md border border-rose-200 bg-rose-50 px-4 py-4 text-sm text-rose-800" role="alert">
                      <AlertCircle className="mt-0.5 shrink-0" aria-hidden="true" size={18} />
                      <div>
                        <p className="font-semibold">The question could not be answered.</p>
                        <p className="mt-1 leading-6">
                          {exchange.errorMessage ?? "Please try again."}
                        </p>
                      </div>
                    </div>
                  )}

                  {exchange.status === "complete" && exchange.response && (
                    <article className="min-w-0 flex-1 rounded-2xl rounded-tl-md border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
                      <MarkdownAnswer>
                        {exchange.response.answer}
                      </MarkdownAnswer>
                      <SourceList sources={exchange.response.sources} />
                    </article>
                  )}
                </div>
              </div>
            ))}
            <div ref={endOfMessagesRef} />
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="border-t border-slate-200 bg-white p-4 sm:p-6">
        <div className="rounded-2xl border border-slate-300 bg-white p-2 shadow-sm transition focus-within:border-indigo-500 focus-within:ring-4 focus-within:ring-indigo-100">
          <textarea
            ref={textareaRef}
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isSubmitting}
            rows={3}
            placeholder="Ask a question about your uploaded documents..."
            aria-label="Question"
            className="block w-full resize-none border-0 bg-transparent px-3 py-2 text-sm leading-6 text-slate-900 outline-none placeholder:text-slate-400 disabled:cursor-not-allowed disabled:text-slate-500"
          />
          <div className="flex flex-col gap-3 border-t border-slate-100 px-2 pt-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-slate-400">
              Enter to send · Shift + Enter for a new line
            </p>
            <button
              type="submit"
              disabled={!question.trim() || isSubmitting}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 focus:outline-none focus:ring-4 focus:ring-indigo-200 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {isSubmitting ? (
                <LoaderCircle className="animate-spin" aria-hidden="true" size={17} />
              ) : (
                <Send aria-hidden="true" size={17} />
              )}
              {isSubmitting ? "Answering..." : "Ask question"}
            </button>
          </div>
        </div>
        <p className="mt-3 text-center text-xs leading-5 text-slate-400">
          Responses can be incomplete. Review the retrieved passages beneath each answer.
        </p>
      </form>
    </div>
  );
}
