export type HealthResponse = {
  status: string;
  service: string;
  environment: string;
  database: boolean;
  request_id?: string | null;
};

export type ItemSummary = {
  id: string;
  identifier: string | null;
  title: string;
  description: string | null;
  item_kind: string;
  normalized_status: string;
  jurisdiction: string;
  effective_at: string | null;
  source_url: string | null;
};

export type CitationChunk = {
  id: string;
  chunk_index: number;
  heading_path: string[];
  section_identifier: string | null;
  text: string;
  token_count: number | null;
  metadata: Record<string, unknown>;
};

export type ItemDocument = {
  id: string;
  document_kind: string;
  title: string;
  version: string | null;
  legal_status: string;
  published_at: string | null;
  effective_at: string | null;
  source_url: string;
  extraction_status: string;
  chunks: CitationChunk[];
};

export type ItemDetail = ItemSummary & {
  introduced_at: string | null;
  passed_at: string | null;
  documents: ItemDocument[];
};

export type MeetingItemSummary = {
  id: string;
  legal_item_id: string | null;
  agenda_number: string | null;
  title: string;
  disposition: string | null;
};

export type MeetingSummary = {
  id: string;
  external_id: string;
  jurisdiction: string;
  body_name: string | null;
  meeting_type: string | null;
  starts_at: string;
  location: string | null;
  agenda_url: string | null;
  items: MeetingItemSummary[];
};

export type AskStatus = {
  label: string;
  effective_date: string | null;
};

export type AskCitation = {
  citation_id: string;
  title: string;
  section: string | null;
  source_url: string;
  supporting_excerpt: string;
};

export type ImportantDate = {
  label: string;
  date: string;
};

export type AskResponse = {
  answer: string;
  summary: string;
  jurisdictions: string[];
  statuses: AskStatus[];
  citations: AskCitation[];
  important_dates: ImportantDate[];
  caveats: string[];
  confidence: "high" | "medium" | "low";
  not_legal_advice: boolean;
  request_id: string;
  debug_url: string | null;
  model_provider: string;
  model_name: string | null;
};

export type PersonalizationPreferences = {
  topics: string[];
  audience: string;
  statuses: string[];
  days: number;
};

export type PersonalizedSummarySource = {
  id: string;
  title: string;
  identifier: string | null;
  status: string;
  item_kind: string;
  jurisdiction: string;
  source_url: string | null;
  relevant_date: string | null;
  excerpt: string;
};

export type PersonalizedSummaryResponse = {
  summary: string;
  highlights: string[];
  preferences: PersonalizationPreferences;
  sources: PersonalizedSummarySource[];
  caveats: string[];
  model_provider: string;
  model_name: string | null;
  generated_at: string | null;
  cached: boolean;
  not_legal_advice: boolean;
};

const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";

export async function getHealth(): Promise<HealthResponse | null> {
  try {
    const response = await fetch(`${apiBaseUrl}/health`, { cache: "no-store" });
    if (!response.ok) {
      return null;
    }
    return (await response.json()) as HealthResponse;
  } catch {
    return null;
  }
}

export async function getItems(): Promise<ItemSummary[]> {
  try {
    const response = await fetch(`${apiBaseUrl}/items`, { cache: "no-store" });
    if (!response.ok) {
      return [];
    }
    const body = (await response.json()) as { items: ItemSummary[] };
    return body.items;
  } catch {
    return [];
  }
}

export async function getItem(id: string): Promise<ItemDetail | null> {
  try {
    const response = await fetch(`${apiBaseUrl}/items/${id}`, { cache: "no-store" });
    if (!response.ok) {
      return null;
    }
    return (await response.json()) as ItemDetail;
  } catch {
    return null;
  }
}

export async function getUpcomingMeetings(fromDate?: string, limit = 50): Promise<MeetingSummary[]> {
  try {
    const params = new URLSearchParams({ limit: String(limit) });
    if (fromDate) {
      params.set("from_date", fromDate);
    }
    const response = await fetch(`${apiBaseUrl}/meetings/upcoming?${params}`, { cache: "no-store" });
    if (!response.ok) {
      return [];
    }
    const body = (await response.json()) as { meetings: MeetingSummary[] };
    return body.meetings;
  } catch {
    return [];
  }
}

export function warmupAsk(): void {
  // Fire-and-forget: preload the local model so the first question is fast.
  fetch(`${apiBaseUrl}/ask/warmup`, { method: "POST" }).catch(() => undefined);
}

export function providerLabel(provider: string): string {
  if (provider === "ollama") {
    return "Local model";
  }
  if (provider === "extractive") {
    return "Source excerpts";
  }
  return provider;
}

export function confidenceTone(confidence: string): string {
  if (confidence === "high") {
    return "border-emerald-200 bg-emerald-50 text-emerald-800";
  }
  if (confidence === "medium") {
    return "border-amber-200 bg-amber-50 text-amber-800";
  }
  return "border-slate-200 bg-slate-50 text-slate-700";
}

export async function askQuestion(question: string): Promise<AskResponse> {
  const response = await fetch(`${apiBaseUrl}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!response.ok) {
    throw new Error(`Ask request failed with status ${response.status}`);
  }
  return (await response.json()) as AskResponse;
}

export async function getPersonalizedSummary(
  preferences: PersonalizationPreferences,
): Promise<PersonalizedSummaryResponse> {
  const response = await fetch(`${apiBaseUrl}/personalized-summary`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ preferences, limit: 5 }),
  });
  if (!response.ok) {
    throw new Error(`Personalized summary failed with status ${response.status}`);
  }
  return (await response.json()) as PersonalizedSummaryResponse;
}

export function statusLabel(status: string): string {
  return status.replaceAll("_", " ");
}

export function sourceLabel(item: Pick<ItemSummary, "item_kind" | "source_url">): string {
  if (item.item_kind === "code_section") {
    return "Austin City Code";
  }
  if (item.source_url?.includes("legistar.com")) {
    return "Austin Legistar";
  }
  return "Primary-source record";
}

export function statusTone(status: string): string {
  if (status === "effective") {
    return "border-emerald-200 bg-emerald-50 text-emerald-800";
  }
  if (status === "proposed") {
    return "border-blue-200 bg-blue-50 text-blue-800";
  }
  if (status === "agenda") {
    return "border-amber-200 bg-amber-50 text-amber-800";
  }
  if (status === "passed_not_effective") {
    return "border-violet-200 bg-violet-50 text-violet-800";
  }
  return "border-slate-200 bg-slate-50 text-slate-700";
}

export function documentKindLabel(kind: string): string {
  return kind.replaceAll("_", " ");
}

export function extractionLabel(status: string): string {
  if (status === "extracted") {
    return "Text extracted";
  }
  if (status === "not_extracted") {
    return "Metadata only";
  }
  if (status === "failed") {
    return "Extraction failed";
  }
  return status.replaceAll("_", " ");
}

export function shortDate(value: string | null): string {
  if (!value) {
    return "Date unavailable";
  }
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "America/Chicago",
  }).format(new Date(value));
}

export function plainDate(value: string | null): string {
  if (!value) {
    return "Not provided";
  }
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeZone: "America/Chicago",
  }).format(new Date(value));
}
