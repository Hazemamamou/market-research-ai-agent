
export type ResearchRequest = {
  industry: string;
  region: string;
  objective: string;
  max_competitors: number;
  max_sources: number;
};

export type EvidenceSource = {
  source_id: string;
  title: string;
  url: string;
  excerpt: string;
  snippet: string;
  evidence_type: "page_extract" | "search_snippet";
  retrieved_at: string;
  published_date: string | null;
};

export type ResearchResult = {
  status: "evidence_collected" | "no_evidence";

  research_plan: {
    research_questions: string[];
    source_types: string[];
    analysis_steps: string[];
    limitations: string[];
  };

  evidence: {
    query: string;
    sources: EvidenceSource[];
    warnings: string[];
  };

  analysis: {
    source_count: number;
    extracted_count: number;
    snippet_only_count: number;
    distinct_domains: number;
    source_ids: string[];
  } | null;

  report_markdown: string;

  // Optional Phase 7 additions
  indexed_chunks?: number;
  retrieved_chunks?: Array<{
    source_id: string;
    title: string;
    url: string;
    text: string;
    score: number;
    chunk_index: number;
  }>;
};
