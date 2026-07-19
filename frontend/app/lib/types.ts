export type AnswerStatus =
  | "answered"
  | "clarification_needed"
  | "conflicting_evidence"
  | "insufficient_evidence"
  | "out_of_scope"
  | "legal_advice_refused";

export interface EvidenceExcerpt {
  label: string;
  text: string;
}

export interface RenderedClaim {
  text: string;
  citations: string[];
  evidence: EvidenceExcerpt[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  status?: AnswerStatus;
  message?: string;
  claims?: RenderedClaim[];
}

export interface CorpusInfo {
  documentCount: number;
  chunkCount: number;
  signature: string;
  suggestedQuestions: string[];
}

export interface ApiError {
  error_code: string;
  message: string;
  retryable: boolean;
}
