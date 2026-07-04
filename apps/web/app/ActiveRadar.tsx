"use client";

import { useMemo, useState } from "react";
import Link from "next/link";

import { ItemSummary, plainDate, sourceLabel, statusLabel, statusTone } from "../lib/api";

const VISIBLE_ITEMS = 14;

export function ActiveRadar({ items }: { items: ItemSummary[] }) {
  const statuses = useMemo(() => Array.from(new Set(items.map((item) => item.normalized_status))), [items]);
  const [statusFilter, setStatusFilter] = useState<string | null>(null);

  const filteredItems = statusFilter ? items.filter((item) => item.normalized_status === statusFilter) : items;
  const visibleItems = filteredItems.slice(0, VISIBLE_ITEMS);

  return (
    <section className="overflow-hidden rounded-2xl border border-line bg-white shadow-soft">
      <div className="border-b border-line p-6">
        <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
          <div>
            <h2 className="text-xl font-semibold tracking-tight">Active radar</h2>
            <p className="mt-1 text-sm leading-6 text-muted">
              Browse recent records with clear status and primary-source context.
            </p>
          </div>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by status">
            <StatusFilterButton
              isSelected={statusFilter === null}
              label="All"
              onClick={() => setStatusFilter(null)}
              tone="border-line bg-white text-muted"
            />
            {statuses.map((status) => (
              <StatusFilterButton
                isSelected={statusFilter === status}
                key={status}
                label={statusLabel(status)}
                onClick={() => setStatusFilter((current) => (current === status ? null : status))}
                tone={statusTone(status)}
              />
            ))}
          </div>
        </div>
      </div>

      {filteredItems.length === 0 ? (
        <EmptyState message="No source records match this filter." />
      ) : (
        <div className="divide-y divide-line">
          {visibleItems.map((item) => (
            <Link className="group block p-6 transition hover:bg-soft" href={`/items/${item.id}`} key={item.id}>
              <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-medium text-muted">{item.identifier ?? "No identifier"}</span>
                    <span className="text-muted">·</span>
                    <span className="text-sm text-muted">{sourceLabel(item)}</span>
                  </div>
                  <h3 className="mt-2 text-lg font-semibold leading-7 transition group-hover:text-civic">{item.title}</h3>
                </div>
                <span className={`w-fit shrink-0 rounded-full border px-2.5 py-1 text-xs font-semibold ${statusTone(item.normalized_status)}`}>
                  {statusLabel(item.normalized_status)}
                </span>
              </div>
              <p className="mt-3 line-clamp-2 text-sm leading-6 text-muted">
                {item.description ?? "No description was provided by the source record."}
              </p>
              <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted">
                <span>Jurisdiction: {item.jurisdiction}</span>
                <span>Effective date: {plainDate(item.effective_at)}</span>
                <span>Kind: {item.item_kind.replaceAll("_", " ")}</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}

function StatusFilterButton({
  isSelected,
  label,
  onClick,
  tone,
}: {
  isSelected: boolean;
  label: string;
  onClick: () => void;
  tone: string;
}) {
  return (
    <button
      aria-pressed={isSelected}
      className={`rounded-full border px-2.5 py-1 text-xs font-medium transition ${tone} ${
        isSelected ? "ring-2 ring-civic/40" : "opacity-70 hover:opacity-100"
      }`}
      onClick={onClick}
      type="button"
    >
      {label}
    </button>
  );
}

function EmptyState({ message }: { message: string }) {
  return <div className="p-6 text-sm leading-6 text-muted">{message}</div>;
}
