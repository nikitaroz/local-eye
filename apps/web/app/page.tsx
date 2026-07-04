import Link from "next/link";

import { getItems, getUpcomingMeetings, shortDate } from "../lib/api";
import { ActiveRadar } from "./ActiveRadar";
import { PersonalizedDigest } from "./PersonalizedDigest";

const TOPICS = ["Housing", "Zoning", "Residential development", "Short-term rentals"];
const MEETING_LOOKBACK_DAYS = 180;
const VISIBLE_MEETINGS = 4;
const VISIBLE_AGENDA_ITEMS = 4;

export default async function DashboardPage() {
  const items = await getItems();
  const lookbackStart = new Date(Date.now() - MEETING_LOOKBACK_DAYS * 24 * 60 * 60 * 1000);
  const allMeetings = await getUpcomingMeetings(lookbackStart.toISOString());
  // Most recent civic activity first; the corpus is a bounded local sample.
  const meetings = [...allMeetings].sort(
    (a, b) => new Date(b.starts_at).getTime() - new Date(a.starts_at).getTime(),
  );
  const visibleMeetings = meetings.slice(0, VISIBLE_MEETINGS);
  const currentLawItems = items.filter((item) => item.item_kind === "code_section");
  const matterItems = items.filter((item) => item.item_kind !== "code_section");
  const documentBackedCount = currentLawItems.length + matterItems.length;
  const latestMeeting = meetings[0] ?? null;

  return (
    <main className="min-h-screen text-ink">
      <section className="relative overflow-hidden bg-navy-deep text-white">
        <HeroBackdrop />
        <div className="relative mx-auto max-w-7xl px-6 pb-24 pt-16 md:pb-28 md:pt-20">
          <p className="animate-fade-up text-sm font-semibold uppercase tracking-[0.2em] text-glow">
            Civic intelligence for Austin
          </p>
          <h1 className="mt-4 max-w-3xl animate-fade-up text-4xl font-semibold leading-tight tracking-tight md:text-6xl" style={{ animationDelay: "80ms" }}>
            Housing and zoning decisions,{" "}
            <span className="bg-gradient-to-r from-sky-300 via-blue-200 to-teal-200 bg-clip-text text-transparent">
              on your radar
            </span>{" "}
            before they surprise you.
          </h1>
          <p className="mt-5 max-w-2xl animate-fade-up text-lg leading-8 text-white/70" style={{ animationDelay: "160ms" }}>
            Active proposals, adopted rules, meeting agendas, and current code references in one
            local workspace — with status labels computed from primary sources so proposed language
            never masquerades as law.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-3 animate-fade-up" style={{ animationDelay: "240ms" }}>
            <Link
              className="rounded-lg bg-white px-5 py-3 text-sm font-semibold text-navy-deep shadow-lift transition hover:-translate-y-0.5 hover:bg-blue-50"
              href="/ask"
            >
              Ask a question
            </Link>
            <a
              className="rounded-lg border border-white/25 bg-white/5 px-5 py-3 text-sm font-semibold text-white transition hover:border-white/50 hover:bg-white/10"
              href="#radar"
            >
              Browse activity
            </a>
          </div>
          <div className="mt-10 flex flex-wrap gap-2 animate-fade-up" style={{ animationDelay: "320ms" }} aria-label="Tracked topics">
            {TOPICS.map((topic) => (
              <span
                className="rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-sm text-white/75 backdrop-blur"
                key={topic}
              >
                {topic}
              </span>
            ))}
          </div>
        </div>
      </section>

      <section className="relative z-10 mx-auto -mt-12 max-w-7xl px-6">
        <div className="grid gap-4 md:grid-cols-4">
          <MetricCard label="Source records" value={items.length.toString()} detail={`${documentBackedCount} tracked legal items`} />
          <MetricCard label="Current rules" value={currentLawItems.length.toString()} detail="Codified Austin code references" />
          <MetricCard label="Council activity" value={matterItems.length.toString()} detail="Matters, ordinances, and agenda links" />
          <MetricCard label="Tracked meetings" value={meetings.length.toString()} detail={latestMeeting ? `Latest: ${shortDate(latestMeeting.starts_at)}` : "No meeting records found"} />
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-6 pt-8">
        <PersonalizedDigest />
      </section>

      <section className="mx-auto grid max-w-7xl gap-6 px-6 py-8 lg:grid-cols-[minmax(0,1fr)_360px]" id="radar">
        <div className="space-y-6">
          <ActiveRadar items={items} />

          <section className="overflow-hidden rounded-2xl border border-line bg-white shadow-soft">
            <div className="border-b border-line p-6">
              <h2 className="text-xl font-semibold tracking-tight">Meeting activity</h2>
              <p className="mt-1 text-sm leading-6 text-muted">
                Recent council and committee meetings. Agenda material is shown as meeting context,
                not as current law.
              </p>
            </div>
            {meetings.length === 0 ? (
              <EmptyState message="No recent meeting records are available." />
            ) : (
              <div className="divide-y divide-line">
                {visibleMeetings.map((meeting) => (
                  <article className="p-6" key={meeting.id}>
                    <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                      <div>
                        <p className="text-sm font-medium text-muted">{meeting.jurisdiction}</p>
                        <h3 className="mt-1 font-semibold leading-6">{meeting.body_name}</h3>
                        <p className="mt-2 text-sm text-muted">
                          {shortDate(meeting.starts_at)} · {meeting.location ?? "Location unavailable"}
                        </p>
                      </div>
                      {meeting.agenda_url ? (
                        <a className="text-sm font-semibold text-civic hover:text-blue-800" href={meeting.agenda_url} rel="noreferrer" target="_blank">
                          Agenda source
                        </a>
                      ) : null}
                    </div>
                    <div className="mt-4 space-y-3">
                      {meeting.items.slice(0, VISIBLE_AGENDA_ITEMS).map((item) => (
                        <div className="rounded-xl border border-line bg-panel p-3.5 transition hover:border-civic/30" key={item.id}>
                          <p className="text-xs font-medium uppercase tracking-wide text-muted">
                            Agenda {item.agenda_number ?? "number unavailable"}
                          </p>
                          {item.legal_item_id ? (
                            <Link className="mt-1 line-clamp-3 block text-sm leading-6 text-ink hover:text-civic" href={`/items/${item.legal_item_id}`}>
                              {item.title}
                            </Link>
                          ) : (
                            <p className="mt-1 line-clamp-3 text-sm leading-6">{item.title}</p>
                          )}
                          {item.disposition ? <p className="mt-1 text-xs text-muted">Disposition: {item.disposition}</p> : null}
                        </div>
                      ))}
                      {meeting.items.length > VISIBLE_AGENDA_ITEMS ? (
                        <p className="text-xs text-muted">
                          + {meeting.items.length - VISIBLE_AGENDA_ITEMS} more agenda item
                          {meeting.items.length - VISIBLE_AGENDA_ITEMS === 1 ? "" : "s"} on this
                          agenda
                        </p>
                      ) : null}
                    </div>
                  </article>
                ))}
                {meetings.length > VISIBLE_MEETINGS ? (
                  <p className="p-6 text-xs text-muted">
                    Showing the {VISIBLE_MEETINGS} most recent of {meetings.length} tracked
                    meetings.
                  </p>
                ) : null}
              </div>
            )}
          </section>
        </div>

        <aside className="space-y-6">
          <section className="rounded-2xl border border-line bg-white p-6 shadow-soft">
            <h2 className="text-lg font-semibold tracking-tight">Source coverage</h2>
            <div className="mt-4 space-y-4 text-sm leading-6 text-muted">
              <p>
                Austin Civic Radar combines codified-rule references with municipal legislative
                records, meeting items, and primary-source links.
              </p>
              <p>
                Some attachments are metadata-only until text extraction is available. Those records
                remain visible for provenance, but they are not treated as parsed legal text.
              </p>
            </div>
          </section>

          <section className="rounded-2xl border border-line bg-white p-6 shadow-soft">
            <h2 className="text-lg font-semibold tracking-tight">Status guardrails</h2>
            <dl className="mt-4 space-y-3 text-sm leading-6">
              <StatusDefinition label="effective" text="Current codified-law material." />
              <StatusDefinition label="proposed" text="Legislative material that has not been determined effective." />
              <StatusDefinition label="agenda" text="Meeting agenda context, kept separate from legal text." />
            </dl>
          </section>

          <section className="rounded-2xl border border-line bg-gradient-to-br from-navy to-navy-deep p-6 text-white shadow-lift">
            <h2 className="text-lg font-semibold tracking-tight">Ask with citations</h2>
            <p className="mt-3 text-sm leading-6 text-white/70">
              Ask plain-language questions and see the source passages supporting each answer. Every
              returned citation is checked against retrieved context.
            </p>
            <Link
              className="mt-4 block rounded-xl border border-white/15 bg-white/10 p-3.5 text-sm font-semibold text-white transition hover:border-white/40 hover:bg-white/15"
              href="/ask"
            >
              Ask: “What is Austin considering about short-term rentals?”
            </Link>
          </section>

          <section className="rounded-2xl border border-line bg-white p-6 text-xs leading-5 text-muted shadow-soft">
            <p className="font-semibold text-ink">Informational only</p>
            <p className="mt-2">
              Austin Civic Radar provides civic information from primary-source records. It is not
              legal advice, and incomplete sources are treated as uncertainty.
            </p>
          </section>
        </aside>
      </section>
    </main>
  );
}

function HeroBackdrop() {
  return (
    <div aria-hidden className="pointer-events-none absolute inset-0">
      <div className="absolute -left-32 top-[-14rem] h-[34rem] w-[34rem] rounded-full bg-blue-600/25 blur-3xl" />
      <div className="absolute right-[-10rem] top-16 h-[28rem] w-[28rem] rounded-full bg-teal-500/15 blur-3xl" />
      <svg className="absolute right-[-6rem] top-1/2 hidden -translate-y-1/2 opacity-25 lg:block" fill="none" height="560" viewBox="0 0 560 560" width="560">
        {[80, 150, 220, 275].map((radius) => (
          <circle cx="280" cy="280" key={radius} r={radius} stroke="url(#radarStroke)" strokeWidth="1" />
        ))}
        <line stroke="url(#radarStroke)" strokeWidth="1" x1="280" x2="280" y1="5" y2="555" />
        <line stroke="url(#radarStroke)" strokeWidth="1" x1="5" x2="555" y1="280" y2="280" />
        <circle cx="360" cy="200" fill="#7dd3fc" r="4" />
        <circle cx="220" cy="350" fill="#5eead4" r="3" />
        <circle cx="330" cy="330" fill="#93c5fd" r="3" />
        <defs>
          <linearGradient id="radarStroke" x1="0" x2="560" y1="0" y2="560">
            <stop offset="0%" stopColor="#60a5fa" />
            <stop offset="100%" stopColor="#2dd4bf" />
          </linearGradient>
        </defs>
      </svg>
      <div className="absolute inset-x-0 bottom-0 h-24 bg-gradient-to-b from-transparent to-[#f6f8fb]/10" />
    </div>
  );
}

function MetricCard({ label, value, detail }: { label: string; value: string; detail: string }) {
  return (
    <article className="rounded-2xl border border-line bg-white p-5 shadow-soft transition hover:-translate-y-1 hover:shadow-lift">
      <p className="text-sm font-medium text-muted">{label}</p>
      <p className="mt-2 bg-gradient-to-r from-civic to-sky-500 bg-clip-text text-4xl font-semibold tracking-tight text-transparent">
        {value}
      </p>
      <p className="mt-2 text-sm text-muted">{detail}</p>
    </article>
  );
}

function EmptyState({ message }: { message: string }) {
  return <div className="p-6 text-sm leading-6 text-muted">{message}</div>;
}

function StatusDefinition({ label, text }: { label: string; text: string }) {
  return (
    <div>
      <dt className="font-semibold text-ink">{label}</dt>
      <dd className="text-muted">{text}</dd>
    </div>
  );
}
