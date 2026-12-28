"use client";

import { useEffect, useState } from "react";

import { StatusBadge, type StatusTone } from "@/components/StatusBadge";
import {
  fetchBackendHealth,
  getApiBaseUrl,
  type HealthCheckResult,
} from "@/lib/health";

type ViewState =
  | { kind: "loading" }
  | { kind: "ok"; result: Extract<HealthCheckResult, { ok: true }> }
  | { kind: "error"; message: string };

/**
 * Maps the health view state to a badge tone and label.
 *
 * @param state - Current health panel state.
 * @returns Badge tone and short label.
 */
function badgeForState(state: ViewState): { tone: StatusTone; label: string } {
  if (state.kind === "ok") {
    return { tone: "ok", label: "Reachable" };
  }
  if (state.kind === "error") {
    return { tone: "error", label: "Unavailable" };
  }
  return { tone: "pending", label: "Checking" };
}

/**
 * Shows backend health with loading, success, and error states.
 *
 * @returns Status panel for `GET /health`.
 */
export function BackendHealth(): React.JSX.Element {
  const [state, setState] = useState<ViewState>({ kind: "loading" });
  const apiBaseUrl = getApiBaseUrl();
  const badge = badgeForState(state);

  useEffect(() => {
    let cancelled = false;

    void fetchBackendHealth().then((result) => {
      if (cancelled) {
        return;
      }
      if (result.ok) {
        setState({ kind: "ok", result });
        return;
      }
      setState({ kind: "error", message: result.message });
    });

    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <section className="panel" aria-live="polite">
      <div className="panel-header">
        <h2 className="panel-title">Backend health</h2>
        <StatusBadge tone={badge.tone} label={badge.label} />
      </div>
      <p className="panel-meta">
        Checking <code>{apiBaseUrl}/health</code>
      </p>
      {state.kind === "loading" ? <p className="health-detail">Checking backend health...</p> : null}
      {state.kind === "ok" ? (
        <p className="health-detail health-detail-ok">
          Backend is reachable (HTTP {state.result.statusCode}). Status: {state.result.detail}.
        </p>
      ) : null}
      {state.kind === "error" ? (
        <p className="health-detail health-detail-error">
          Backend health check failed. {state.message}.
        </p>
      ) : null}
    </section>
  );
}
