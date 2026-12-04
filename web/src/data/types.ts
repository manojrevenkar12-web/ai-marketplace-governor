export type Design = "quarterly_review" | "deploy_gate" | "governor_no_gateway" | "governor";

export interface DesignSummary {
  label: string;
  issues: number;
  exposure_days: number;
  exposure_days_per_issue: number;
  never_caught: number;
  end_user_rows_without_consent: number;
  pii_items_to_external_models: number;
  blocked_legit_calls: number;
  false_regression_blocks: number;
  reviewer_hours: number;
  by_kind: Record<string, { issues: number; exposure_days: number }>;
}

export interface SplitReport {
  split: string;
  seeds: number[];
  apps: number;
  issues: number;
  designs: Design[];
  summary: Record<Design, DesignSummary>;
  consent_drop_share: Record<string, number>;
  pii: { items_per_prompt: number; miss_rate: number; false_hits_per_prompt: number; missed_kinds: Record<string, number> };
  grounding: { answers: number; precision: number; recall: number; false_flag_rate: number; caught_by_kind: Record<string, number> };
  tcf: { strings: number; agree: number };
  gateway: { calls: number; p50_ms: number; p99_ms: number; actions: Record<string, number> };
  tiers: Record<string, number>;
}

export interface Check { id: string; owner: string; claim: string; value: number; passed: boolean }

export interface Report {
  generated_from: string;
  heldout: SplitReport;
  dev: SplitReport;
  kind_labels: Record<string, string>;
  contract: { dev: Check[]; heldout: Check[] };
}
