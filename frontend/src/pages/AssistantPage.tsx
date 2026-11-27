import {
  CheckCircle2,
  FileText,
  Files,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  ShieldCheck,
  UploadCloud,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { listDocuments } from "../api/documents";
import { getErrorMessage } from "../api/errors";
import { useAuth } from "../auth/AuthContext";
import { DocumentUpload } from "../components/documents/DocumentUpload";
import { ChatInterface } from "../components/chat/ChatInterface";
import type { DocumentSummary, UploadResponse } from "../types/api";

interface SidebarProps {
  mobile?: boolean;
  onNavigate?: () => void;
  onLogout: () => void;
}

const navigation = [
  { label: "Dashboard", href: "#overview", icon: LayoutDashboard },
  { label: "Documents", href: "#documents", icon: Files },
  { label: "Chat", href: "#chat", icon: MessageSquare },
];

function Sidebar({ mobile = false, onNavigate, onLogout }: SidebarProps) {
  return (
    <aside
      className={`flex h-full w-72 flex-col border-r border-slate-200 bg-white ${
        mobile ? "shadow-xl" : ""
      }`}
    >
      <div className="flex h-20 items-center gap-3 border-b border-slate-100 px-6">
        <span className="flex size-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
          <FileText aria-hidden="true" size={20} />
        </span>
        <div>
          <p className="text-sm font-bold tracking-tight text-slate-950">
            Document Intelligence
          </p>
          <p className="text-xs text-slate-500">RAG workspace</p>
        </div>
      </div>

      <nav className="flex-1 space-y-1 px-4 py-6" aria-label="Application navigation">
        {navigation.map(({ label, href, icon: Icon }, index) => (
          <a
            key={label}
            href={href}
            onClick={onNavigate}
            className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
              index === 0
                ? "bg-indigo-50 text-indigo-700"
                : "text-slate-600 hover:bg-slate-50 hover:text-slate-950"
            }`}
          >
            <Icon aria-hidden="true" size={18} />
            <span>{label}</span>

          </a>
        ))}
      </nav>

      <div className="border-t border-slate-100 p-4">
        <div className="mb-3 flex items-center gap-3 rounded-xl bg-slate-50 p-3">
          <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-indigo-100 text-indigo-700">
            <ShieldCheck aria-hidden="true" size={18} />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-semibold text-slate-800">Authenticated session</p>
            <p className="truncate text-xs text-slate-500">Private user workspace</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onLogout}
          className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-600 transition hover:bg-rose-50 hover:text-rose-700 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        >
          <LogOut aria-hidden="true" size={18} />
          Sign out
        </button>
      </div>
    </aside>
  );
}

export function AssistantPage() {
  const { logout } = useAuth();
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState<string | null>(null);
  const [isLoadingDocuments, setIsLoadingDocuments] = useState(true);
  const [documentsError, setDocumentsError] = useState<string | null>(null);
  const [scopeNotice, setScopeNotice] = useState<string | null>(null);

  const refreshDocuments = useCallback(async () => {
    setIsLoadingDocuments(true);
    setDocumentsError(null);

    try {
      const persistentDocuments = await listDocuments();
      setDocuments(persistentDocuments);
      setSelectedDocumentId((currentSelection) => {
        if (
          currentSelection &&
          !persistentDocuments.some(
            (document) => document.document_id === currentSelection,
          )
        ) {
          setScopeNotice(
            "The selected document is no longer available. Search scope was reset to all documents.",
          );
          return null;
        }
        return currentSelection;
      });
    } catch (error) {
      setDocumentsError(getErrorMessage(error));
    } finally {
      setIsLoadingDocuments(false);
    }
  }, []);

  useEffect(() => {
    void refreshDocuments();
  }, [refreshDocuments]);

  function handleUploadComplete(_document: UploadResponse) {
    void refreshDocuments();
  }

  function selectScope(documentId: string | null) {
    setSelectedDocumentId(documentId);
    setScopeNotice(null);
  }

  function handleLogout() {
    setDocuments([]);
    setSelectedDocumentId(null);
    setDocumentsError(null);
    setScopeNotice(null);
    logout();
  }

  const selectedDocument =
    documents.find((document) => document.document_id === selectedDocumentId) ?? null;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-950">
      <div className="fixed inset-y-0 left-0 z-30 hidden lg:block">
        <Sidebar onLogout={handleLogout} />
      </div>

      {isMenuOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            className="absolute inset-0 bg-slate-950/35"
            onClick={() => setIsMenuOpen(false)}
            aria-label="Close navigation"
          />
          <div className="relative h-full w-72">
            <Sidebar
              mobile
              onLogout={handleLogout}
              onNavigate={() => setIsMenuOpen(false)}
            />
            <button
              type="button"
              onClick={() => setIsMenuOpen(false)}
              className="absolute right-3 top-5 flex size-9 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
              aria-label="Close navigation menu"
            >
              <X aria-hidden="true" size={20} />
            </button>
          </div>
        </div>
      )}

      <header className="sticky top-0 z-20 flex h-16 items-center border-b border-slate-200 bg-white/95 px-4 backdrop-blur lg:hidden">
        <button
          type="button"
          onClick={() => setIsMenuOpen(true)}
          className="flex size-10 items-center justify-center rounded-xl text-slate-600 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          aria-label="Open navigation menu"
          aria-expanded={isMenuOpen}
        >
          <Menu aria-hidden="true" size={21} />
        </button>
        <div className="ml-3 flex items-center gap-2.5">
          <span className="flex size-8 items-center justify-center rounded-lg bg-indigo-600 text-white">
            <FileText aria-hidden="true" size={17} />
          </span>
          <span className="text-sm font-bold">Document Intelligence</span>
        </div>
      </header>

      <main className="lg:pl-72">
        <div className="mx-auto max-w-6xl px-5 py-8 sm:px-8 lg:px-10 lg:py-12">
          <section id="overview" className="scroll-mt-24">
            <p className="text-sm font-semibold uppercase tracking-[0.16em] text-indigo-600">
              Dashboard
            </p>
            <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">
              Welcome to your document workspace
            </h1>
            <p className="mt-3 max-w-2xl text-base leading-7 text-slate-600">
              Upload private PDF or text documents and prepare them for grounded,
              source-aware questions.
            </p>

            <div className="mt-8 grid gap-4 sm:grid-cols-2">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-slate-500">Indexed documents</p>
                    <p className="mt-2 text-3xl font-semibold text-slate-950">
                      {isLoadingDocuments ? "—" : documents.length}
                    </p>
                  </div>
                  <span className="flex size-11 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                    <Files aria-hidden="true" size={22} />
                  </span>
                </div>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-slate-500">Supported formats</p>
                    <p className="mt-2 text-lg font-semibold text-slate-950">PDF and TXT</p>
                  </div>
                  <span className="flex size-11 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
                    <ShieldCheck aria-hidden="true" size={22} />
                  </span>
                </div>
              </div>
            </div>
          </section>

          <section id="documents" className="mt-10 scroll-mt-24">
            <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
              <div className="mb-6 flex items-start gap-3">
                <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                  <UploadCloud aria-hidden="true" size={20} />
                </span>
                <div>
                  <h2 className="text-lg font-semibold text-slate-950">Upload a document</h2>
                  <p className="mt-1 text-sm leading-6 text-slate-500">
                    The backend extracts, chunks, embeds, and indexes the document before responding.
                  </p>
                </div>
              </div>
              <DocumentUpload onUploadComplete={handleUploadComplete} />
            </div>

            <div className="mt-8">
              <div className="flex items-end justify-between gap-4">
                <div>
                  <h2 className="text-xl font-semibold text-slate-950">Uploaded documents</h2>
                  <p className="mt-1 text-sm text-slate-500">
                    Documents indexed for your authenticated account.
                  </p>
                </div>
                <span className="rounded-full bg-slate-200 px-3 py-1 text-xs font-semibold text-slate-600">
                  {documents.length} {documents.length === 1 ? "document" : "documents"}
                </span>
              </div>

              <div className="mt-5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Search scope
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => selectScope(null)}
                    aria-pressed={selectedDocumentId === null}
                    className={`rounded-full border px-3 py-2 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-indigo-500 ${
                      selectedDocumentId === null
                        ? "border-indigo-600 bg-indigo-600 text-white"
                        : "border-slate-300 bg-white text-slate-600 hover:border-indigo-300"
                    }`}
                  >
                    All documents
                  </button>
                  {documents.map((document) => (
                    <button
                      key={document.document_id}
                      type="button"
                      onClick={() => selectScope(document.document_id)}
                      aria-pressed={selectedDocumentId === document.document_id}
                      className={`max-w-full truncate rounded-full border px-3 py-2 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-indigo-500 ${
                        selectedDocumentId === document.document_id
                          ? "border-indigo-600 bg-indigo-600 text-white"
                          : "border-slate-300 bg-white text-slate-600 hover:border-indigo-300"
                      }`}
                    >
                      {document.filename} · {document.document_id.slice(0, 8)}
                    </button>
                  ))}
                </div>
                <p className="mt-3 text-sm text-slate-600" role="status">
                  Searching: {selectedDocument ? selectedDocument.filename : "All documents"}
                </p>
              </div>

              {scopeNotice && (
                <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800" role="status">
                  {scopeNotice}
                </div>
              )}

              {documentsError && (
                <div className="mt-4 flex items-center justify-between gap-4 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800" role="alert">
                  <span>{documentsError}</span>
                  <button type="button" onClick={() => void refreshDocuments()} className="font-semibold underline">
                    Retry
                  </button>
                </div>
              )}

              {isLoadingDocuments ? (
                <div className="mt-5 rounded-3xl border border-slate-200 bg-white px-6 py-12 text-center text-sm text-slate-500" role="status">
                  Loading documents...
                </div>
              ) : documents.length === 0 && !documentsError ? (
                <div className="mt-5 rounded-3xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
                  <span className="mx-auto flex size-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-500">
                    <Files aria-hidden="true" size={23} />
                  </span>
                  <h3 className="mt-4 text-sm font-semibold text-slate-900">No documents uploaded yet</h3>
                  <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">
                    Upload a PDF or TXT document to begin searching your private collection.
                  </p>
                </div>
              ) : (
                <div className="mt-5 space-y-3">
                  {documents.map((document) => (
                    <article
                      key={document.document_id}
                      className="flex flex-col gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:flex-row sm:items-center"
                    >
                      <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                        <FileText aria-hidden="true" size={21} />
                      </span>
                      <div className="min-w-0 flex-1">
                        <h3 className="truncate text-sm font-semibold text-slate-950">
                          {document.filename}
                        </h3>
                        <p className="mt-1 text-sm leading-6 text-slate-500">
                          Indexed {new Date(document.created_at).toLocaleString()}
                        </p>
                      </div>
                      <div className="flex items-center gap-2 sm:ml-4">
                        <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold uppercase text-slate-600">
                          {document.file_type}
                        </span>
                        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-700">
                          <CheckCircle2 aria-hidden="true" size={15} />
                          Indexed
                        </span>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </div>
          </section>

          <section id="chat" className="mt-10 scroll-mt-24">
            <ChatInterface selectedDocument={selectedDocument} />
          </section>
        </div>
      </main>
    </div>
  );
}
