export interface ChatResponse {
  answer: string;
  query_type: string;
  facts: Record<string, unknown>;
}
