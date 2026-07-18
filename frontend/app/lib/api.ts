import type { AnswerStatus, CorpusInfo, RenderedClaim } from "./types";

const BASE = "/api";

export interface DocumentsIndexResponse {
  signature: string;
  document_count: number;
  chunk_count: number;
  warnings: string[];
  notices: string[];
  suggested_questions: string[];
}

export interface CorpusStatusResponse {
  has_corpus: boolean;
  signature?: string;
  document_count?: number;
  chunk_count?: number;
  suggested_questions?: string[];
}

export interface ChatResponse {
  status: AnswerStatus;
  message: string;
  claims: RenderedClaim[];
}

export interface ClearChatResponse {
  ok: boolean;
  notice: string;
}

async function request<T>(
  path: string,
  init?: RequestInit
): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    credentials: "include",
    ...init,
  });
  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    // Some server/proxy failures return plain text or an empty response.
  }
  if (!res.ok) {
    const response = isRecord(data) && isRecord(data.detail) ? data.detail : data;
    throw {
      error_code:
        isRecord(response) && typeof response.error_code === "string"
          ? response.error_code
          : "request_failed",
      message:
        isRecord(response) && typeof response.message === "string"
          ? response.message
          : "The server could not complete this request. Please try again.",
      retryable:
        isRecord(response) && typeof response.retryable === "boolean"
          ? response.retryable
          : res.status >= 500,
    };
  }
  return data as T;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function indexDocuments(files: File[]): Promise<DocumentsIndexResponse> {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  return request<DocumentsIndexResponse>("/documents", { method: "POST", body: form });
}

export function getDocumentStatus(): Promise<CorpusStatusResponse> {
  return request<CorpusStatusResponse>("/documents/status");
}

export function sendChat(question: string): Promise<ChatResponse> {
  return request<ChatResponse>("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
}

export function clearChat(): Promise<ClearChatResponse> {
  return request<ClearChatResponse>("/chat", { method: "DELETE" });
}

export function toCorpusInfo(r: CorpusStatusResponse): CorpusInfo | null {
  if (!r.has_corpus || !r.signature) return null;
  return {
    signature: r.signature,
    documentCount: r.document_count ?? 0,
    chunkCount: r.chunk_count ?? 0,
    suggestedQuestions: r.suggested_questions ?? [],
  };
}
