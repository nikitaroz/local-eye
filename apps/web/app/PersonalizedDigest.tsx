"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { ReactNode } from "react";
import Link from "next/link";

import {
  getPersonalizedSummary,
  PersonalizedSummaryResponse,
  plainDate,
  statusLabel,
  statusTone,
} from "../lib/api";

const TOPIC_OPTIONS = ["housing", "zoning", "development", "short-term rental"];
const STATUS_OPTIONS = ["proposed", "agenda", "effective"];
const AUDIENCE_OPTIONS = ["renter", "homeowner", "small-business owner", "property developer"];

const PREFERENCES_STORAGE_KEY = "austin-civic-radar-preferences";
const REFETCH_DEBOUNCE_MS = 450;

const DEFAULT_PREFERENCES = {
  topics: ["housing", "zoning"],
  audience: "renter",
  statuses: ["proposed", "agenda"],
  days: 120,
};

export function PersonalizedDigest() {
  const [topics, setTopics] = useState(DEFAULT_PREFERENCES.topics);
  const [statuses, setStatuses] = useState(DEFAULT_PREFERENCES.statuses);
  const [audience, setAudience] = useState(DEFAULT_PREFERENCES.audience);
  const [days, setDays] = useState(DEFAULT_PREFERENCES.days);
  const [digest, setDigest] = useState<PersonalizedSummaryResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [hasLoadedPreferences, setHasLoadedPreferences] = useState(false);
  const [refreshCount, setRefreshCount] = useState(0);
  const requestSequence = useRef(0);

  const preferences = useMemo(
    () => ({ topics, audience, statuses, days }),
    [topics, audience, statuses, days],
  );

  useEffect(() => {
    const raw = window.localStorage.getItem(PREFERENCES_STORAGE_KEY);
    if (raw) {
      try {
        const saved = JSON.parse(raw) as Partial<typeof DEFAULT_PREFERENCES>;
        if (Array.isArray(saved.topics)) setTopics(saved.topics);
        if (Array.isArray(saved.statuses)) setStatuses(saved.statuses);
        if (typeof saved.audience === "string") setAudience(saved.audience);
        if (typeof saved.days === "number") setDays(saved.days);
      } catch {
        window.localStorage.removeItem(PREFERENCES_STORAGE_KEY);
      }
    }
    setHasLoadedPreferences(true);
  }, []);

  useEffect(() => {
    if (!hasLoadedPreferences) {
      return;
    }
    window.localStorage.setItem(PREFERENCES_STORAGE_KEY, JSON.stringify(preferences));
  }, [preferences, hasLoadedPreferences]);

  useEffect(() => {
    if (!hasLoadedPreferences) {
      return;
    }
    const sequence = ++requestSequence.current;
    setIsLoading(true);
    setError(null);
    const timer = window.setTimeout(async () => {
      try {
        const result = await getPersonalizedSummary(preferences);
        if (requestSequence.current === sequence) {
          setDigest(result);
        }
      } catch (exc) {
        if (requestSequence.current === sequence) {
          setError(exc instanceof Error ? exc.message : "Could not build personalized summary");
        }
      } finally {
        if (requestSequence.current === sequence) {
          setIsLoading(false);
        }
      }
    }, REFETCH_DEBOUNCE_MS);
    return () => window.clearTimeout(timer);
  }, [preferences, hasLoadedPreferences, refreshCount]);

  function toggle(value: string, current: string[], setter: (next: string[]) => void) {
    if (current.includes(value)) {
      setter(current.filter((item) => item !== value));
    } else {
      setter([...current, value]);
    }
  }

  return (
    <section className="overflow-hidden rounded-2xl border border-line bg-white shadow-soft">
      <div className="border-b border-line p-6">
        <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
          <div>
            <p className="text-sm font-semibold uppercase tracking-[0.15em] text-civic">Personal radar</p>
            <h2 className="mt-1 text-xl font-semibold tracking-tight">Your quick briefing</h2>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-muted">
              A concise scan of recent Austin civic records, tuned to your preferences.
            </p>
          </div>
          <button
            className="w-fit rounded-lg border border-line bg-white px-4 py-2.5 text-sm font-semibold text-civic shadow-sm transition hover:border-civic hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-60"
            disabled={isLoading}
            onClick={() => setRefreshCount((count) => count + 1)}
            type="button"
          >
            {isLoading ? "Updating…" : "Refresh"}
          </button>
        </div>
      </div>

      <div className="grid gap-6 p-6 lg:grid-cols-[300px_minmax(0,1fr)]">
        <div className="space-y-5">
          <div>
            <label className="text-sm font-semibold" htmlFor="audience">I am a</label>
            <select
              className="mt-2 w-full rounded-lg border border-line bg-white px-3 py-2 text-sm outline-none ring-civic/20 transition focus:border-civic focus:ring-4"
              id="audience"
              onChange={(event) => setAudience(event.target.value)}
              value={audience}
            >
              {AUDIENCE_OPTIONS.map((option) => <option key={option}>{option}</option>)}
            </select>
          </div>

          <PreferenceGroup label="Topics">
            {TOPIC_OPTIONS.map((topic) => (
              <ToggleButton
                isSelected={topics.includes(topic)}
                key={topic}
                label={topic}
                onClick={() => toggle(topic, topics, setTopics)}
              />
            ))}
          </PreferenceGroup>

          <PreferenceGroup label="Status">
            {STATUS_OPTIONS.map((status) => (
              <ToggleButton
                isSelected={statuses.includes(status)}
                key={status}
                label={statusLabel(status)}
                onClick={() => toggle(status, statuses, setStatuses)}
              />
            ))}
          </PreferenceGroup>

          <div>
            <label className="text-sm font-semibold" htmlFor="days">Lookback: {days} days</label>
            <input
              className="mt-3 w-full accent-[#1d4ed8]"
              id="days"
              max="365"
              min="30"
              onChange={(event) => setDays(Number(event.target.value))}
              step="30"
              type="range"
              value={days}
            />
          </div>
        </div>

        <div>
          {error ? (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm leading-6 text-red-800">{error}</div>
          ) : null}

          {isLoading && !digest && !error ? <DigestSkeleton /> : null}

          {digest ? (
            <div className={isLoading ? "opacity-50 transition-opacity" : "transition-opacity"}>
              <DigestResult digest={digest} />
            </div>
          ) : null}
        </div>
      </div>
    </section>
  );
}

function PreferenceGroup({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <p className="text-sm font-semibold">{label}</p>
      <div className="mt-2 flex flex-wrap gap-2">{children}</div>
    </div>
  );
}

function ToggleButton({ isSelected, label, onClick }: { isSelected: boolean; label: string; onClick: () => void }) {
  return (
    <button
      className={
        isSelected
          ? "rounded-full border border-civic bg-civic px-3 py-1.5 text-sm font-medium text-white shadow-sm transition"
          : "rounded-full border border-line bg-white px-3 py-1.5 text-sm font-medium text-muted transition hover:border-civic hover:text-civic"
      }
      onClick={onClick}
      type="button"
    >
      {label}
    </button>
  );
}

function DigestSkeleton() {
  return (
    <div className="space-y-4" data-testid="digest-skeleton">
      <div className="animate-pulse rounded-xl border border-line bg-panel p-5">
        <div className="flex gap-2">
          <div className="h-6 w-28 rounded bg-line/80" />
          <div className="h-6 w-20 rounded bg-line/80" />
        </div>
        <div className="mt-4 space-y-2.5">
          <div className="h-4 w-full rounded bg-line/80" />
          <div className="h-4 w-11/12 rounded bg-line/80" />
          <div className="h-4 w-3/5 rounded bg-line/80" />
        </div>
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {[0, 1].map((index) => (
          <div className="animate-pulse rounded-xl border border-line bg-white p-4" key={index}>
            <div className="h-5 w-24 rounded bg-line/80" />
            <div className="mt-3 h-4 w-full rounded bg-line/80" />
            <div className="mt-2 h-4 w-2/3 rounded bg-line/80" />
          </div>
        ))}
      </div>
    </div>
  );
}

function freshnessLabel(digest: PersonalizedSummaryResponse): string {
  const time = digest.generated_at
    ? new Intl.DateTimeFormat("en-US", { timeStyle: "short", timeZone: "America/Chicago" }).format(
        new Date(digest.generated_at),
      )
    : null;
  const state = digest.cached ? "Pre-generated" : "Freshly generated";
  return time ? `${state} · ${time}` : state;
}

function DigestResult({ digest }: { digest: PersonalizedSummaryResponse }) {
  return (
    <div className="animate-fade-up space-y-4">
      <div className="rounded-xl border border-civic/15 bg-gradient-to-br from-blue-50/80 to-panel p-5">
        <div className="flex flex-wrap gap-2">
          <span className="rounded-full border border-civic/20 bg-white px-2.5 py-1 text-xs font-semibold text-civic">
            {freshnessLabel(digest)}
          </span>
          <span className="rounded-full border border-line bg-white px-2.5 py-1 text-xs font-semibold text-muted">
            {digest.model_provider}{digest.model_name ? ` · ${digest.model_name}` : ""}
          </span>
          <span className="rounded-full border border-line bg-white px-2.5 py-1 text-xs font-semibold text-muted">
            {digest.sources.length} sources
          </span>
        </div>
        <p className="mt-4 text-base font-medium leading-7">{digest.summary}</p>
        {digest.highlights.length > 0 ? (
          <ul className="mt-4 space-y-2 text-sm leading-6 text-muted">
            {digest.highlights.map((highlight) => (
              <li className="flex gap-2" key={highlight}>
                <span aria-hidden className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-civic/60" />
                {highlight}
              </li>
            ))}
          </ul>
        ) : null}
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {digest.sources.slice(0, 4).map((source) => (
          <article className="rounded-xl border border-line bg-white p-4 transition hover:-translate-y-0.5 hover:border-civic/40 hover:shadow-soft" key={source.id}>
            <div className="flex flex-wrap items-center gap-2">
              <span className={`rounded-full border px-2 py-0.5 text-xs font-semibold ${statusTone(source.status)}`}>
                {statusLabel(source.status)}
              </span>
              <span className="text-xs text-muted">{plainDate(source.relevant_date)}</span>
            </div>
            <h3 className="mt-3 text-sm font-semibold leading-6">
              <Link className="hover:text-civic" href={`/items/${source.id}`}>{source.title}</Link>
            </h3>
            <p className="mt-2 line-clamp-3 text-sm leading-6 text-muted">{source.excerpt}</p>
            {source.source_url ? (
              <a className="mt-3 block text-xs font-semibold text-civic hover:text-blue-800" href={source.source_url} rel="noreferrer" target="_blank">
                Primary source
              </a>
            ) : null}
          </article>
        ))}
      </div>
      {digest.sources.length > 4 ? (
        <p className="text-xs text-muted">Showing the top 4 of {digest.sources.length} matching source records.</p>
      ) : null}

      {digest.caveats.length > 0 ? (
        <div className="rounded-xl border border-line bg-white p-4 text-xs leading-5 text-muted">
          {digest.caveats.join(" ")}
        </div>
      ) : null}
    </div>
  );
}
