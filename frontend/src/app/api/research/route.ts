
import { NextResponse } from "next/server";

const BACKEND_URL =
  process.env.FASTAPI_URL ?? "http://127.0.0.1:8000";

export async function POST(request: Request) {
  let body: unknown;

  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { detail: "Invalid JSON request" },
      { status: 400 },
    );
  }

  // Lightweight boundary check.
  if (
    !body ||
    typeof body !== "object" ||
    Array.isArray(body)
  ) {
    return NextResponse.json(
      { detail: "Expected a JSON object" },
      { status: 400 },
    );
  }

  try {
    const response = await fetch(
      `${BACKEND_URL}/api/v1/research/run`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
        cache: "no-store",
        signal: AbortSignal.timeout(150_000),
      },
    );

    // Preserve successful responses, but normalize backend errors so
    // the client never has to parse an HTML/plain-text 500 response.
    const responseBody = await response.text();

    if (!response.ok) {
      let detail = `Research request failed (${response.status})`;
      let code = "research_backend_error";

      try {
        const errorBody = JSON.parse(responseBody) as {
          detail?: unknown;
          code?: unknown;
        };

        if (typeof errorBody.detail === "string") {
          detail = errorBody.detail;
        }

        if (typeof errorBody.code === "string") {
          code = errorBody.code;
        }
      } catch {
        // Do not forward an upstream stack trace or HTML error page.
      }

      return NextResponse.json(
        { detail, code },
        { status: response.status },
      );
    }

    return new Response(responseBody, {
      status: response.status,
      headers: {
        "Content-Type":
          response.headers.get("content-type") ??
          "application/json",
        "Cache-Control": "no-store",
      },
    });
  } catch (error) {
    const timedOut =
      error instanceof Error &&
      error.name === "TimeoutError";

    return NextResponse.json(
      {
        detail: timedOut
          ? "Research workflow timed out"
          : "Research backend is unavailable",
      },
      { status: timedOut ? 504 : 502 },
    );
  }
}
