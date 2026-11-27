import {
  AlertCircle,
  CheckCircle2,
  FileText,
  LoaderCircle,
  UploadCloud,
  X,
} from "lucide-react";
import {
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
  useRef,
  useState,
} from "react";

import { uploadDocument } from "../../api/documents";
import { getErrorMessage } from "../../api/errors";
import type { UploadResponse } from "../../types/api";

const MAX_UPLOAD_SIZE = 10 * 1024 * 1024;
const SUPPORTED_EXTENSIONS = new Set(["pdf", "txt"]);

interface DocumentUploadProps {
  onUploadComplete: (document: UploadResponse) => void;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function validateFile(file: File): string | null {
  const extension = file.name.split(".").pop()?.toLowerCase();

  if (!extension || !SUPPORTED_EXTENSIONS.has(extension)) {
    return "Choose a PDF or TXT document.";
  }

  if (file.size === 0) {
    return "The selected file is empty.";
  }

  if (file.size > MAX_UPLOAD_SIZE) {
    return "The selected file is too large. The maximum size is 10 MB.";
  }

  return null;
}

export function DocumentUpload({ onUploadComplete }: DocumentUploadProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  function selectFile(file: File) {
    const validationError = validateFile(file);

    setErrorMessage(validationError);
    setSuccessMessage(null);
    setSelectedFile(validationError ? null : file);

    if (validationError && inputRef.current) {
      inputRef.current.value = "";
    }
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];

    if (file) {
      selectFile(file);
    }
  }

  function handleDragOver(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();

    if (!isUploading) {
      setIsDragging(true);
    }
  }

  function handleDragLeave(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);

    if (isUploading) {
      return;
    }

    const file = event.dataTransfer.files[0];

    if (file) {
      selectFile(file);
    }
  }

  function clearSelection() {
    if (isUploading) {
      return;
    }

    setSelectedFile(null);
    setErrorMessage(null);
    setSuccessMessage(null);

    if (inputRef.current) {
      inputRef.current.value = "";
    }
  }

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (!selectedFile || isUploading) {
      return;
    }

    setIsUploading(true);
    setErrorMessage(null);
    setSuccessMessage(null);

    try {
      const response = await uploadDocument(selectedFile);
      onUploadComplete(response);
      setSuccessMessage(response.message);
      setSelectedFile(null);

      if (inputRef.current) {
        inputRef.current.value = "";
      }
    } catch (error) {
      setErrorMessage(getErrorMessage(error));
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <form onSubmit={handleUpload}>
      <div
        className={`rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors ${
          isDragging
            ? "border-indigo-500 bg-indigo-50"
            : "border-slate-300 bg-slate-50 hover:border-slate-400"
        } ${isUploading ? "cursor-wait opacity-75" : ""}`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        <input
          ref={inputRef}
          id="document-file"
          type="file"
          accept=".pdf,.txt,application/pdf,text/plain"
          disabled={isUploading}
          onChange={handleFileChange}
          className="sr-only"
        />
        <span className="mx-auto flex size-12 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-600">
          <UploadCloud aria-hidden="true" size={24} />
        </span>
        <p className="mt-4 text-sm font-semibold text-slate-900">
          Drop your document here or{" "}
          <label
            htmlFor="document-file"
            className="cursor-pointer text-indigo-600 hover:text-indigo-700"
          >
            browse files
          </label>
        </p>
        <p className="mt-2 text-xs leading-5 text-slate-500">
          PDF or TXT, up to 10 MB. Documents are indexed before the request completes.
        </p>
      </div>

      {selectedFile && (
        <div className="mt-4 flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-4">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-slate-600">
            <FileText aria-hidden="true" size={20} />
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-slate-900">
              {selectedFile.name}
            </p>
            <p className="mt-0.5 text-xs text-slate-500">
              {formatFileSize(selectedFile.size)}
            </p>
          </div>
          <button
            type="button"
            onClick={clearSelection}
            disabled={isUploading}
            className="flex size-9 items-center justify-center rounded-lg text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:cursor-not-allowed"
            aria-label="Remove selected document"
          >
            <X aria-hidden="true" size={18} />
          </button>
        </div>
      )}

      {isUploading && (
        <div className="mt-4 flex gap-3 rounded-xl border border-indigo-200 bg-indigo-50 p-4 text-sm text-indigo-900" role="status">
          <LoaderCircle className="mt-0.5 shrink-0 animate-spin" aria-hidden="true" size={18} />
          <div>
            <p className="font-semibold">Uploading and indexing your document...</p>
            <p className="mt-1 text-indigo-700">This may take a moment. Keep this page open.</p>
          </div>
        </div>
      )}

      {successMessage && !isUploading && (
        <div className="mt-4 flex gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800" role="status">
          <CheckCircle2 className="mt-0.5 shrink-0" aria-hidden="true" size={18} />
          <span>{successMessage}</span>
        </div>
      )}

      {errorMessage && !isUploading && (
        <div className="mt-4 flex gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800" role="alert">
          <AlertCircle className="mt-0.5 shrink-0" aria-hidden="true" size={18} />
          <span>{errorMessage}</span>
        </div>
      )}

      <div className="mt-5 flex justify-end">
        <button
          type="submit"
          disabled={!selectedFile || isUploading}
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 focus:outline-none focus:ring-4 focus:ring-indigo-200 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {isUploading ? (
            <LoaderCircle className="animate-spin" aria-hidden="true" size={18} />
          ) : (
            <UploadCloud aria-hidden="true" size={18} />
          )}
          {isUploading ? "Indexing document..." : "Upload document"}
        </button>
      </div>
    </form>
  );
}