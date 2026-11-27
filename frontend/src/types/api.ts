export interface LoginRequest {
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
}

export interface RegisterResponse {
  message: string;
  user_id: string;
  email: string;
}

export interface UploadResponse {
  document_id: string;
  filename: string;
  file_type: string;
  message: string;
}

export interface AskRequest {
  question: string;
  document_id?: string;
}

export interface DocumentSummary {
  document_id: string;
  filename: string;
  file_type: string;
  created_at: string;
}

export interface Source {
  source: string | null;
  file_type: string | null;
  page: number | null;
  page_label: string | null;
  content: string;
}

export interface AskResponse {
  question: string;
  answer: string;
  sources: Source[];
}
