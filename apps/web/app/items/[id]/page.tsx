import Link from "next/link";
import { notFound } from "next/navigation";

import {
  documentKindLabel,
  extractionLabel,
  getItem,
  plainDate,
  sourceLabel,
  statusLabel,
  statusTone,
} from "../../../lib/api";

export default async function ItemDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const item = await getItem(id);

  if (!item) {
    notFound();
  }

  const textDocuments = item.documents.filter((document) => document.chunks.length > 0);
  const sourceLinkDocuments = item.documents.filter((document) => document.chunks.length === 0);

  return (
    <main className="min-h-screen text-ink">
      <section className="border-b border-line bg-white/90 backdrop-blur">
        <div className="mx-auto max-w-6xl px-6 py-7">
          <Link className="text-sm font-semibold text-civic hover:text-blue-800" href="/">
            Back to dashboard
          </Link>
          <div className="mt-5 flex flex-col gap-5 md:flex-row md:items-start md:justify-between">
            <div>
              <div className="flex flex-wrap items-center gap-2 text-sm text-muted">
                <span className="font-semibold uppercase tracking-wide">{item.jurisdiction}</span>
                <span>·</span>
                <span>{sourceLabel(item)}</span>
              </div>
              <h1 className="mt-2 max-w-4xl text-3xl font-semibold tracking-tight md:text-4xl">
                {item.title}
              </h1>
              <p className="mt-3 max-w-3xl text-base leading-7 text-muted">
                {friendlyDescription(item.description)}
              </p>
            </div>
            <span className={`w-fit shrink-0 rounded border px-3 py-2 text-sm font-semibold ${statusTone(item.normalized_status)}`}>
              {statusLabel(item.normalized_status)}
            </span>
          </div>
        </div>
      </section>

      <section className="mx-auto grid max-w-6xl gap-6 px-6 py-8 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="space-y-6">
          <section className="rounded-2xl border border-line bg-white p-5 shadow-soft">
            <h2 className="text-xl font-semibold">Record summary</h2>
            <dl className="mt-4 grid gap-3 md:grid-cols-3">
              <Fact label="Identifier" value={item.identifier ?? "Not provided"} />
              <Fact label="Introduced" value={plainDate(item.introduced_at)} />
              <Fact label="Effective" value={plainDate(item.effective_at)} />
            </dl>
          </section>

          <section className="overflow-hidden rounded-2xl border border-line bg-white shadow-soft">
            <div className="border-b border-line p-5">
              <h2 className="text-xl font-semibold">Source material</h2>
              <p className="mt-2 text-sm leading-6 text-muted">
                Current-law text, proposed legislation, staff reports, and agenda material remain
                separate source records.
              </p>
            </div>

            {item.documents.length === 0 ? (
              <div className="p-5 text-sm leading-6 text-muted">No source documents are attached to this item.</div>
            ) : (
              <div>
                {textDocuments.length > 0 ? (
                  <div className="divide-y divide-line">
                    {textDocuments.map((document) => (
                      <article className="p-5" key={document.id}>
                        <DocumentHeader document={document} />
                        <div className="mt-5 space-y-4">
                          {document.chunks.map((chunk) => (
                            <section className="rounded-md border border-line bg-panel p-4" key={chunk.id}>
                              <div className="flex flex-wrap gap-2 text-xs font-medium uppercase tracking-wide text-muted">
                                <span>{chunk.section_identifier ?? "No section identifier"}</span>
                                <span>Source text</span>
                              </div>
                              {chunk.heading_path.length > 0 ? (
                                <p className="mt-2 text-sm font-medium">{chunk.heading_path.join(" / ")}</p>
                              ) : null}
                              <p className="mt-2 text-sm leading-6">{chunk.text}</p>
                            </section>
                          ))}
                        </div>
                      </article>
                    ))}
                  </div>
                ) : null}

                {sourceLinkDocuments.length > 0 ? (
                  <section className={textDocuments.length > 0 ? "border-t border-line p-5" : "p-5"}>
                    <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
                      <div>
                        <h3 className="font-semibold">Primary source links</h3>
                        <p className="mt-1 text-sm leading-6 text-muted">
                          Official attachments and supporting documents from the source record.
                        </p>
                      </div>
                      <span className="text-xs font-medium text-muted">
                        {sourceLinkDocuments.length} document{sourceLinkDocuments.length === 1 ? "" : "s"}
                      </span>
                    </div>
                    <div className="mt-4 grid gap-3 md:grid-cols-2">
                      {sourceLinkDocuments.map((document) => (
                        <article className="rounded-md border border-line bg-panel p-4" key={document.id}>
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="rounded border border-line bg-white px-2 py-1 text-xs font-medium text-muted">
                              {documentKindLabel(document.document_kind)}
                            </span>
                            <span className={`rounded border px-2 py-1 text-xs font-semibold ${statusTone(document.legal_status)}`}>
                              {statusLabel(document.legal_status)}
                            </span>
                          </div>
                          <h4 className="mt-3 text-sm font-semibold leading-6">{document.title}</h4>
                          <p className="mt-2 text-xs text-muted">
                            Published: {plainDate(document.published_at)}
                          </p>
                          <a className="mt-4 inline-flex rounded-md bg-white px-3 py-2 text-sm font-semibold text-civic ring-1 ring-line transition hover:ring-civic" href={document.source_url} rel="noreferrer" target="_blank">
                            Open source document
                          </a>
                        </article>
                      ))}
                    </div>
                  </section>
                ) : null}
              </div>
            )}
          </section>
        </div>

        <aside className="space-y-6">
          <section className="rounded-2xl border border-line bg-white p-5 text-sm leading-6 shadow-soft">
            <h2 className="text-lg font-semibold">Legal status</h2>
            <dl className="mt-4 space-y-3">
              <Fact label="Status" value={statusLabel(item.normalized_status)} />
              <Fact label="Passed" value={plainDate(item.passed_at)} />
              <Fact label="Jurisdiction" value={item.jurisdiction} />
            </dl>
          </section>

          <section className="rounded-2xl border border-line bg-white p-5 text-sm leading-6 shadow-soft">
            <h2 className="text-lg font-semibold">Document coverage</h2>
            <dl className="mt-4 space-y-3">
              <Fact label="Total documents" value={item.documents.length.toString()} />
              <Fact label="Text available" value={textDocuments.length.toString()} />
              <Fact label="Source links" value={sourceLinkDocuments.length.toString()} />
            </dl>
          </section>

          <section className="rounded-2xl border border-line bg-white p-5 text-xs leading-5 text-muted shadow-soft">
            <p className="font-semibold text-ink">Informational only</p>
            <p className="mt-2">
              This page provides civic information from primary-source records. Proposed,
              agenda-stage, and current-law materials are tracked separately. It is not legal advice.
            </p>
          </section>
        </aside>
      </section>
    </main>
  );
}

function DocumentHeader({ document }: { document: NonNullable<Awaited<ReturnType<typeof getItem>>>["documents"][number] }) {
  return (
    <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded border border-line bg-panel px-2 py-1 text-xs font-medium text-muted">
            {documentKindLabel(document.document_kind)}
          </span>
          <span className={`rounded border px-2 py-1 text-xs font-semibold ${statusTone(document.legal_status)}`}>
            {statusLabel(document.legal_status)}
          </span>
          <span className="rounded border border-line bg-white px-2 py-1 text-xs font-medium text-muted">
            {extractionLabel(document.extraction_status)}
          </span>
        </div>
        <h3 className="mt-3 font-semibold leading-6">{document.title}</h3>
        <p className="mt-2 text-sm text-muted">
          Published: {plainDate(document.published_at)} · Effective: {plainDate(document.effective_at)}
        </p>
      </div>
      <a className="text-sm font-semibold text-civic" href={document.source_url} rel="noreferrer" target="_blank">
        Primary source
      </a>
    </div>
  );
}

function friendlyDescription(value: string | null): string {
  if (!value) {
    return "The source record did not provide a description.";
  }
  // Older ingests stored fixture-flavored descriptions; keep them readable.
  return value.replace("Curated current-law fixture for ", "Current Austin code reference: ");
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="font-medium text-ink">{label}</dt>
      <dd className="text-muted">{value}</dd>
    </div>
  );
}
