/** Default backend origin when `NEXT_PUBLIC_API_BASE_URL` is unset. */
export const DEFAULT_API_BASE_URL = "http://localhost:8000";

/** Successful health check against `GET /health`. */
export type HealthOk = {
  ok: true;
  statusCode: number;
  detail: string;
};

/** Failed health check, including network and non-2xx responses. */
export type HealthError = {
  ok: false;
  message: string;
};

/** Outcome of a backend health request. */
export type HealthCheckResult = HealthOk | HealthError;

/**
 * Returns the public API base URL with any trailing slash removed.
 *
 * @returns Configured origin, or {@link DEFAULT_API_BASE_URL} when unset.
 */
export function getApiBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE_URL ?? DEFAULT_API_BASE_URL;
  return raw.replace(/\/$/, "");
}

/**
 * Builds a short status string from a health response body.
 *
 * @param body - Raw response text from `GET /health`.
 * @returns Human-readable detail for the placeholder page.
 */
export function summarizeHealthBody(body: string): string {
  const trimmed = body.trim();
  if (trimmed.length === 0) {
    return "Empty response";
  }

  try {
    const parsed: unknown = JSON.parse(trimmed);
    if (isRecord(parsed) && typeof parsed.status === "string" && parsed.status.length > 0) {
      return parsed.status;
    }
  } catch {
    // Non-JSON bodies are shown as truncated text.
  }

  return trimmed.length > 120 ? `${trimmed.slice(0, 117)}...` : trimmed;
}

/**
 * Fetches backend health from `GET /health`. Network failures become an error result.
 *
 * @returns Parsed health outcome. Does not throw.
 */
export async function fetchBackendHealth(): Promise<HealthCheckResult> {
  const url = `${getApiBaseUrl()}/health`;

  try {
    const response = await fetch(url, { method: "GET", cache: "no-store" });
    const text = await response.text();

    if (!response.ok) {
      return { ok: false, message: `HTTP ${response.status}` };
    }

    return {
      ok: true,
      statusCode: response.status,
      detail: summarizeHealthBody(text),
    };
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : "Unknown network error";
    return { ok: false, message };
  }
}

/**
 * Narrows an unknown JSON value to a string-keyed record.
 *
 * @param value - Parsed JSON value.
 * @returns True when `value` is a non-null object.
 */
function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
