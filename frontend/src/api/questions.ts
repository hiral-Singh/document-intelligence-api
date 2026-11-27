import { apiClient } from "./client";
import type { AskRequest, AskResponse } from "../types/api";

const QUESTION_TIMEOUT_MS = 2 * 60 * 1000;

export async function submitQuestion(
  question: string,
  documentId?: string,
): Promise<AskResponse> {
  const request: AskRequest = documentId
    ? { question, document_id: documentId }
    : { question };
  const response = await apiClient.post<AskResponse>("/ask", request, {
    timeout: QUESTION_TIMEOUT_MS,
  });

  return response.data;
}
