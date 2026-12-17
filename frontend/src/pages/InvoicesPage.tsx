import { useMemo, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Receipt,
  Search,
  TrendingUp,
} from 'lucide-react'
import type { InvoiceItem, OkfAgreement } from '../data/okfSnapshot'

interface InvoicesPageProps {
  invoices: InvoiceItem[]
  agreements: OkfAgreement[]
}

function fmtEur(val: number, decimals = 2): string {
  return (
    val.toLocaleString('fr-FR', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }) + ' €'
  )
}

function daysUntil(dateStr: string): number | null {
  if (!dateStr) return null
  const t = Date.parse(dateStr)
  if (Number.isNaN(t)) return null
  return Math.ceil((t - Date.now()) / (1000 * 60 * 60 * 24))
}

export function InvoicesPage({ invoices, agreements }: InvoicesPageProps) {
  const [supplierFilter, setSupplierFilter] = useState('Tous')
  const [driftFilter, setDriftFilter] = useState<'all' | 'critical' | 'moderate' | 'ok'>('all')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedNum, setSelectedNum] = useState(invoices[0]?.invoice_number ?? '')

  const suppliers = useMemo(
    () => ['Tous', ...Array.from(new Set(invoices.map((i) => i.supplier)))],
    [invoices],
  )

  const filteredInvoices = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    return invoices.filter((inv) => {
      if (supplierFilter !== 'Tous' && inv.supplier !== supplierFilter) return false
      if (driftFilter === 'critical' && inv.max_drift_pct < 5) return false
      if (driftFilter === 'moderate' && (inv.max_drift_pct <= 1 || inv.max_drift_pct >= 5)) return false
      if (driftFilter === 'ok' && inv.max_drift_pct > 1) return false
      if (!q) return true
      return (
        inv.invoice_number.toLowerCase().includes(q) ||
        inv.supplier.toLowerCase().includes(q) ||
        inv.payment_note.toLowerCase().includes(q) ||
        inv.lines.some(
          (ln) =>
            ln.designation.toLowerCase().includes(q) ||
            ln.canonical_ref.toLowerCase().includes(q),
        )
      )
    })
  }, [invoices, supplierFilter, driftFilter, searchQuery])

  const activeInvoice =
    filteredInvoices.find((i) => i.invoice_number === selectedNum) ?? filteredInvoices[0] ?? null

  const summary = useMemo(() => {
    const totalHt = invoices.reduce((s, inv) => s + inv.total_ht, 0)
    const allLines = invoices.flatMap((inv) =>
      inv.lines.map((ln) => ({ invoiceNumber: inv.invoice_number, ...ln })),
    )
    const driftedLines = allLines.filter((ln) => (ln.drift_pct ?? 0) > 1)
    let topLine: { invoiceNumber: string; canonical_ref: string; drift_pct: number } | null = null
    for (const ln of allLines) {
      if (ln.drift_pct !== null && (!topLine || ln.drift_pct > topLine.drift_pct)) {
        topLine = {
          invoiceNumber: ln.invoiceNumber,
          canonical_ref: ln.canonical_ref,
          drift_pct: ln.drift_pct,
        }
      }
    }
    const activeAgr = agreements.filter((a) => a.active).length
    const expiredAgr = agreements.filter((a) => !a.active).length
    return { totalHt, driftedCount: driftedLines.length, topLine, activeAgr, expiredAgr }
  }, [invoices, agreements])

  const activeInvoiceOvercost = useMemo(() => {
    if (!activeInvoice) return 0
    return activeInvoice.lines.reduce((sum, ln) => {
      if (ln.bruno_pu_ht === null) return sum
      return sum + (ln.invoiced_pu_ht - ln.bruno_pu_ht) * ln.quantity
    }, 0)
  }, [activeInvoice])

  return (
    <div className="mx-auto max-w-[1280px] space-y-6">
      <header className="flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-editorial text-[28px] font-semibold leading-tight tracking-tight text-ink">
            Mes tarifs &amp; factures fournisseurs
          </h1>
          <p className="mt-1 text-sm text-muted">
            Contrôle des écarts entre factures reçues, tarifs de référence Bruno et accords-cadres
          </p>
        </div>
        <span className="font-mono text-xs text-muted">
          Objectif marge atelier : 38,0 %
        </span>
      </header>

      {/* Top Summary Strip */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-lg border border-hairline bg-white p-4">
          <p className="text-xs font-medium text-muted">Achats HT analysés</p>
          <p className="mt-2 font-mono text-[22px] font-semibold text-ink tabular-nums">
            {fmtEur(summary.totalHt, 0)}
          </p>
          <p className="mt-1 text-xs text-muted">{invoices.length} factures fournisseurs contrôlées</p>
        </div>

        <div className="rounded-lg border border-hairline bg-white p-4">
          <p className="text-xs font-medium text-muted">Lignes en dérive tarifaire</p>
          <p className="mt-2 font-mono text-[22px] font-semibold text-amber-800 tabular-nums">
            {summary.driftedCount}
          </p>
          <p className="mt-1 text-xs text-muted">Hausse &gt; +1,0 % vs tarif Bruno</p>
        </div>

        <div className="rounded-lg border border-hairline bg-white p-4">
          <p className="text-xs font-medium text-muted">Plus forte hausse détectée</p>
          <p className="mt-2 font-mono text-[22px] font-semibold text-red-700 tabular-nums">
            {summary.topLine ? `+${summary.topLine.drift_pct.toFixed(1).replace('.', ',')} %` : '—'}
          </p>
          <p className="mt-1 text-xs text-muted">
            {summary.topLine
              ? `${summary.topLine.canonical_ref} · Facture ${summary.topLine.invoiceNumber}`
              : 'Aucune dérive'}
          </p>
        </div>

        <div className="rounded-lg border border-hairline bg-white p-4">
          <p className="text-xs font-medium text-muted">Accords fournisseurs</p>
          <p className="mt-2 font-mono text-[22px] font-semibold text-ink tabular-nums">
            {summary.activeAgr} actifs · {summary.expiredAgr} expiré
          </p>
          <p className="mt-1 text-xs text-red-700">
            {summary.expiredAgr > 0
              ? 'Millet expiré — aucune remise appliquée'
              : 'Tous les accords sont valides'}
          </p>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left 7 cols: Filters + Invoices + Agreements */}
        <div className="space-y-6 lg:col-span-7">
          <div className="overflow-hidden rounded-lg border border-hairline bg-white">
            <div className="flex flex-col gap-3 border-b border-hairline px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-2">
                <Receipt className="h-4 w-4 text-brand" />
                <h2 className="font-heading text-base font-bold text-ink">
                  Factures analysées ({filteredInvoices.length})
                </h2>
              </div>

              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-muted" />
                <input
                  id="search-invoices-input"
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Facture, fournisseur, réf..."
                  className="w-56 rounded-lg border border-hairline bg-canvas py-1.5 pl-8 pr-3 text-xs text-ink placeholder:text-muted/80 focus:border-brand focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            {/* Filters Bar */}
            <div className="space-y-2 border-b border-hairline bg-canvas/50 px-5 py-3">
              <div className="flex flex-wrap gap-1.5">
                {suppliers.map((sup) => (
                  <button
                    key={sup}
                    type="button"
                    onClick={() => setSupplierFilter(sup)}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                      supplierFilter === sup
                        ? 'bg-sidebar text-white'
                        : 'bg-white text-muted hover:text-ink'
                    }`}
                  >
                    {sup}
                  </button>
                ))}
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(
                  [
                    ['all', 'Tous niveaux'],
                    ['critical', 'Critique ≥ +5 %'],
                    ['moderate', 'Modéré 1–5 %'],
                    ['ok', 'Conforme ≤ 1 %'],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setDriftFilter(key)}
                    className={`rounded-md border px-2.5 py-0.5 text-[11px] font-medium transition ${
                      driftFilter === key
                        ? 'border-brand bg-brand-soft text-brand'
                        : 'border-hairline bg-white text-muted hover:text-ink'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            {filteredInvoices.length === 0 ? (
              <p className="px-5 py-8 text-center text-sm text-muted">
                Aucune facture ne correspond aux filtres sélectionnés.
              </p>
            ) : (
              <div className="divide-y divide-hairline">
                {filteredInvoices.map((inv) => {
                  const selected = inv.invoice_number === activeInvoice?.invoice_number
                  return (
                    <button
                      key={inv.invoice_number}
                      id={`invoice-row-${inv.invoice_number.replace(/[^a-zA-Z0-9]/g, '-')}`}
                      type="button"
                      onClick={() => setSelectedNum(inv.invoice_number)}
                      className={`flex w-full items-center justify-between gap-3 border-l-2 px-5 py-3.5 text-left transition ${
                        selected
                          ? 'border-brand bg-brand-soft/50'
                          : 'border-transparent hover:bg-canvas'
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-semibold text-ink">
                            {inv.invoice_number}
                          </span>
                          <span className="text-sm font-semibold text-ink">{inv.supplier}</span>
                        </div>
                        <p className="mt-0.5 text-xs text-muted">
                          {inv.invoice_date} · {inv.payment_note || 'À régler'}
                          {inv.scan_filename ? ` · ${inv.scan_filename}` : ''}
                        </p>
                      </div>
                      <div className="shrink-0 text-right">
                        <p className="font-mono text-sm font-semibold text-ink tabular-nums">
                          {fmtEur(inv.total_ht)} HT
                        </p>
                        <span
                          className={`mt-1 inline-block rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold ${
                            inv.max_drift_pct >= 5
                              ? 'bg-red-50 text-red-700'
                              : inv.max_drift_pct > 1
                                ? 'bg-amber-50 text-amber-800'
                                : 'bg-emerald-50 text-emerald-700'
                          }`}
                        >
                          Écart {inv.max_drift_pct > 0 ? '+' : ''}
                          {inv.max_drift_pct.toFixed(1).replace('.', ',')} %
                        </span>
                      </div>
                    </button>
                  )
                })}
              </div>
            )}
          </div>

          {/* Supplier Agreements */}
          <div className="rounded-lg border border-hairline bg-white p-5">
            <h2 className="font-heading text-base font-bold text-ink">
              Accords-cadres fournisseurs ({agreements.length})
            </h2>
            <p className="mt-0.5 text-xs text-muted">
              Remises négociées intégrées automatiquement dans le calcul de marge
            </p>

            <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
              {agreements.map((a) => {
                const days = daysUntil(a.end_date)
                const expiringSoon = a.active && days !== null && days >= 0 && days <= 30
                return (
                  <div
                    key={a.id}
                    className={`rounded-lg border p-3.5 ${
                      !a.active
                        ? 'border-red-200 bg-red-50/70'
                        : expiringSoon
                          ? 'border-amber-200 bg-amber-50/50'
                          : 'border-hairline bg-canvas'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-bold text-ink">{a.supplier}</p>
                        <p className="mt-0.5 text-xs text-muted">
                          {a.active ? `Remise -${a.discount_pct} %` : 'Hors accord · 0 %'}
                        </p>
                      </div>
                      <span
                        className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-semibold ${
                          !a.active
                            ? 'bg-red-100 text-red-700'
                            : expiringSoon
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-emerald-50 text-emerald-700'
                        }`}
                      >
                        {a.active ? (
                          <CheckCircle2 className="h-3 w-3" />
                        ) : (
                          <AlertTriangle className="h-3 w-3" />
                        )}
                        {a.active ? `Fin ${a.end_date}` : `Expiré (${a.end_date})`}
                      </span>
                    </div>
                    {a.note && <p className="mt-2 text-[11px] text-muted">{a.note}</p>}
                    {expiringSoon && (
                      <p className="mt-1.5 text-[11px] font-semibold text-amber-800">
                        À renégocier sous {days} j
                      </p>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        </div>

        {/* Right 5 cols: Detailed Margin Control Panel */}
        <div className="lg:col-span-5">
          <div className="sticky top-6 rounded-lg border border-hairline bg-white p-5">
            {!activeInvoice ? (
              <p className="py-8 text-center text-sm text-muted">
                Sélectionnez une facture pour contrôler les écarts ligne par ligne.
              </p>
            ) : (
              <div className="space-y-4">
                <div className="border-b border-hairline pb-4">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h2 className="font-heading text-base font-bold text-ink">
                        Contrôle marge · {activeInvoice.invoice_number}
                      </h2>
                      <p className="mt-0.5 text-xs text-muted">
                        {activeInvoice.supplier} · {activeInvoice.invoice_date} ·{' '}
                        {activeInvoice.lines.length} lignes
                      </p>
                    </div>
                    <span className="font-mono text-xs text-muted">
                      TTC {fmtEur(activeInvoice.total_ttc)}
                    </span>
                  </div>

                  <div className="mt-3 flex items-center justify-between rounded-md border border-hairline bg-canvas px-3 py-2 text-xs">
                    <span className="inline-flex items-center gap-1.5 text-muted">
                      <TrendingUp className="h-3.5 w-3.5 text-brand" />
                      Surcoût détecté vs tarif Bruno
                    </span>
                    <span
                      className={`font-mono font-bold tabular-nums ${
                        activeInvoiceOvercost > 0 ? 'text-red-700' : 'text-emerald-700'
                      }`}
                    >
                      {activeInvoiceOvercost > 0 ? '+' : ''}
                      {fmtEur(activeInvoiceOvercost)} HT
                    </span>
                  </div>
                </div>

                <div className="space-y-3">
                  {activeInvoice.lines.map((ln, idx) => {
                    const lineEuroImpact =
                      ln.bruno_pu_ht === null
                        ? null
                        : (ln.invoiced_pu_ht - ln.bruno_pu_ht) * ln.quantity
                    const drift = ln.drift_pct ?? 0
                    const marginVal = ln.real_margin_pct
                    return (
                      <div
                        key={`${ln.canonical_ref}-${idx}`}
                        className="rounded-lg border border-hairline bg-canvas p-3.5"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <span className="text-sm font-semibold text-ink">{ln.designation}</span>
                            <p className="font-mono text-[11px] text-muted">
                              {ln.canonical_ref} · Qté {ln.quantity}
                            </p>
                          </div>
                          <span
                            className={`shrink-0 rounded-md px-2 py-0.5 font-mono text-xs font-semibold ${
                              ln.drift_pct === null
                                ? 'bg-stone-200 text-stone-700'
                                : drift >= 5
                                  ? 'bg-red-100 text-red-700'
                                  : drift > 1
                                    ? 'bg-amber-100 text-amber-800'
                                    : 'bg-emerald-100 text-emerald-700'
                            }`}
                          >
                            {ln.drift_pct === null
                              ? 'Hors réf.'
                              : `${drift > 0 ? '+' : ''}${drift.toFixed(1).replace('.', ',')} %`}
                          </span>
                        </div>

                        <div className="mt-2.5 grid grid-cols-3 gap-2 text-xs">
                          <div>
                            <p className="text-muted">Tarif Bruno</p>
                            <p className="font-mono font-semibold text-ink tabular-nums">
                              {ln.bruno_pu_ht === null ? '—' : fmtEur(ln.bruno_pu_ht)}
                            </p>
                          </div>
                          <div>
                            <p className="text-muted">Facturé</p>
                            <p
                              className={`font-mono font-semibold tabular-nums ${
                                drift > 1 ? 'text-red-700' : 'text-ink'
                              }`}
                            >
                              {fmtEur(ln.invoiced_pu_ht)}
                            </p>
                          </div>
                          <div className="text-right">
                            <p className="text-muted">Impact ligne</p>
                            <p
                              className={`font-mono font-semibold tabular-nums ${
                                lineEuroImpact !== null && lineEuroImpact > 0
                                  ? 'text-red-700'
                                  : 'text-ink'
                              }`}
                            >
                              {lineEuroImpact === null
                                ? '—'
                                : `${lineEuroImpact > 0 ? '+' : ''}${fmtEur(lineEuroImpact)}`}
                            </p>
                          </div>
                        </div>

                        <div className="mt-2.5 space-y-1.5 rounded-md border border-hairline bg-white px-2.5 py-2 text-[11px]">
                          <div className="flex items-center justify-between">
                            <span className="inline-flex items-center gap-1 font-medium text-ink">
                              <AlertCircle className="h-3.5 w-3.5 text-brand" />
                              Marge réelle estimée
                            </span>
                            <span className="font-mono font-bold text-ink tabular-nums">
                              {marginVal === null
                                ? 'Non disponible'
                                : `${marginVal.toFixed(1).replace('.', ',')} %`}
                            </span>
                          </div>
                          {marginVal !== null && (
                            <div className="h-1.5 w-full overflow-hidden rounded-full bg-canvas">
                              <div
                                className={`h-full rounded-full ${
                                  marginVal >= 38
                                    ? 'bg-emerald-500'
                                    : marginVal >= 34
                                      ? 'bg-amber-500'
                                      : 'bg-red-500'
                                }`}
                                style={{ width: `${Math.min(100, Math.max(4, marginVal))}%` }}
                              />
                            </div>
                          )}
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  )
}
