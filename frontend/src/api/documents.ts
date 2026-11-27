import { apiClient } from "./client";
import type { DocumentSummary, UploadResponse } from "../types/api";

const DOCUMENT_UPLOAD_TIMEOUT_MS = 5 * 60 * 1000;

export async function uploadDocument(file: File): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await apiClient.post<UploadResponse>(
    "/documents/upload",
    formData,
    { timeout: DOCUMENT_UPLOAD_TIMEOUT_MS },
  );

  return response.data;
}

export async function listDocuments(): Promise<DocumentSummary[]> {
  const response = await apiClient.get<DocumentSummary[]>("/documents");
  return response.data;
}
