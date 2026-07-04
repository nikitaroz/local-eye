import { AskClient } from "./AskClient";

export default function AskPage() {
  return (
    <main className="min-h-screen text-ink">
      <section className="border-b border-line bg-white/80 backdrop-blur">
        <div className="mx-auto max-w-7xl px-6 py-8">
          <p className="text-sm font-semibold uppercase tracking-[0.15em] text-civic">Ask with citations</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight md:text-4xl">
            Ask about Austin housing and zoning rules
          </h1>
          <p className="mt-3 max-w-2xl text-base leading-7 text-muted">
            Plain-language answers grounded in primary sources. Every citation is checked against
            the retrieved context before it is shown.
          </p>
        </div>
      </section>
      <section className="mx-auto max-w-7xl px-6 py-8">
        <AskClient />
      </section>
    </main>
  );
}
