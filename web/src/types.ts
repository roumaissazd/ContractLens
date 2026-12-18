export type ItemType = "obligation" | "right" | "penalty" | "deadline";
export type ReviewStatus = "pending" | "accepted" | "rejected";

export interface ContractItem {
  type: ItemType;
  party: string;
  summary: string;
  quote: string;
  due_date: string | null;
  time_limit: string | null;
  amount: string | null;
  clause_id: string;
  page: number;
  verified: boolean;
  status: ReviewStatus;
}

export interface Warning {
  clause_id: string;
  kind: "prompt_injection" | "invalid_json" | "unverified_quote" | string;
  detail: string;
}

export interface ExtractionResult {
  source: string;
  model: string;
  prompt: string;
  items: ContractItem[];
  warnings: Warning[];
}

export interface Job {
  id: string;
  filename: string;
  status: "queued" | "running" | "done" | "error";
  done: number;
  total: number;
  error: string | null;
  text: string;
  result: ExtractionResult | null;
}

export interface Config {
  version: string;
  providers: string[];
  default_provider: string;
  models: Record<string, string[]>;
  prompts: string[];
  default_prompt: string;
  samples: string[];
  accepted: string[];
  max_upload_mb: number;
}
