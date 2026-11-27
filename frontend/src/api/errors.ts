import axios from "axios";

interface ValidationIssue {
  msg?: string;
}

interface FastApiError {
  detail?: string | ValidationIssue[];
}

const DEFAULT_ERROR_MESSAGE = "Something went wrong. Please try again.";

export function getErrorMessage(error: unknown): string {
  if (!axios.isAxiosError<FastApiError>(error)) {
    return DEFAULT_ERROR_MESSAGE;
  }

  if (!error.response) {
    return "Unable to reach the server. Check your connection and try again.";
  }

  const { status, data } = error.response;
  const detail = data?.detail;

  if (status === 401) {
    return typeof detail === "string"
      ? detail
      : "Your session has expired. Please sign in again.";
  }

  if (status === 413) {
    return "The selected file is too large. The maximum size is 10 MB.";
  }

  if (Array.isArray(detail)) {
    const messages = detail
      .map((issue) => issue.msg)
      .filter((message): message is string => Boolean(message));

    return messages.length > 0 ? messages.join(" ") : DEFAULT_ERROR_MESSAGE;
  }

  if (status === 409 && typeof detail === "string") {
    return detail;
  }

  if (status >= 500) {
    return "The server could not complete the request. Please try again.";
  }

  return typeof detail === "string" ? detail : DEFAULT_ERROR_MESSAGE;
}