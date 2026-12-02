import { createServer } from "node:http";

const host = "127.0.0.1";
const port = 18000;

function sendJson(response, status, payload) {
  response.writeHead(status, {
    "Content-Type": "application/json",
    "Cache-Control": "no-store",
  });
  response.end(JSON.stringify(payload));
}

const server = createServer((request, response) => {
  if (request.method === "GET" && request.url === "/health") {
    sendJson(response, 200, { status: "healthy" });
    return;
  }

  if (
    request.method !== "POST" ||
    request.url !== "/api/v1/research/run"
  ) {
    sendJson(response, 404, { detail: "Not found" });
    return;
  }

  let body = "";

  request.on("data", (chunk) => {
    body += chunk;

    if (body.length > 1_000_000) {
      request.destroy();
    }
  });

  request.on("end", () => {
    let researchRequest;

    try {
      researchRequest = JSON.parse(body);
    } catch {
      sendJson(response, 400, { detail: "Invalid JSON request" });
      return;
    }

    if (researchRequest.objective === "Trigger backend error") {
      sendJson(response, 503, {
        detail: "The research vector store is unavailable. Please try again.",
        code: "vector_store_unavailable",
      });
      return;
    }

    const sendSuccess = () =>
      sendJson(response, 200, {
        status: "evidence_collected",
        research_job_id: "e2e-job",
        research_plan: {
          research_questions: [
            "Who are the major competitors?",
            "What products do they offer?",
            "What market trends exist?",
          ],
          source_types: ["Official websites"],
          analysis_steps: ["Compare sources"],
          limitations: ["Incomplete public data"],
        },
        evidence: {
          query: `${researchRequest.industry} ${researchRequest.region}`,
          sources: [
            {
              source_id: "S1",
              title: "Sample Market Report",
              url: "https://example.org/research",
              snippet: "Example snippet",
              excerpt: "Example extracted evidence",
              evidence_type: "page_extract",
              retrieved_at: "2026-12-02T12:00:00Z",
              published_date: null,
            },
          ],
          warnings: [],
        },
        indexed_chunks: 1,
        retrieved_chunks: [],
        analysis: {
          source_count: 1,
          extracted_count: 1,
          snippet_only_count: 0,
          distinct_domains: 1,
          source_ids: ["S1"],
        },
        report_markdown: `# Market Research Report\n\n${researchRequest.objective}`,
      });

    if (researchRequest.objective === "Slow research request") {
      setTimeout(sendSuccess, 5_000);
    } else {
      sendSuccess();
    }
  });
});

server.listen(port, host, () => {
  console.log(`Mock research backend listening on http://${host}:${port}`);
});
