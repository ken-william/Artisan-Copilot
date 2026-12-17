import { useState } from 'react'
import { AlertCircle, Receipt } from 'lucide-react'
import { SNAPSHOT_INVOICES, type OkfAgreement } from '../data/okfSnapshot'

interface InvoicesPageProps {
  invoices: typeof SNAPSHOT_INVOICES
  agreements: OkfAgreement[]
}

export function InvoicesPage({ invoices, agreements }: InvoicesPageProps) {
  const [selectedNum, setSelectedNum] = useState(invoices[0]?.invoice_number ?? '')
  const activeInvoice = invoices.find((i) => i.invoice_number === selectedNum) ?? invoices[0]

  return (
    <div className="mx-auto max-w-[1280px] space-y-6">
      <header>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-ink">
          Mes tarifs &amp; achats fournisseurs
        </h1>
        <p className="mt-0.5 text-sm text-muted">
          Contrôle des écarts entre factures reçues et tarifs de référence Bruno · Vue enrichie sur l&apos;Issue #8
        </p>
      </header>

      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-7">
          <div className="overflow-hidden rounded-xl border border-hairline bg-white">
            <div className="flex items-center gap-2 border-b border-hairline px-5 py-4">
              <Receipt className="h-4 w-4 text-brand" />
              <h2 className="font-heading text-base font-bold text-ink">
                Dernières factures analysées
              </h2>
            </div>
            <div className="divide-y divide-hairline">
              {invoices.map((inv) => {
                const selected = inv.invoice_number === activeInvoice?.invoice_number
                return (
                  <button
                    key={inv.invoice_number}
                    type="button"
                    onClick={() => setSelectedNum(inv.invoice_number)}
                    className={`flex w-full items-center justify-between px-5 py-3.5 text-left transition ${
                      selected ? 'bg-brand-soft/60' : 'hover:bg-canvas'
                    }`}
                  >
                    <div>
                      <p className="font-mono text-xs font-semibold text-ink">
                        {inv.invoice_number} · {inv.supplier}
                      </p>
                      <p className="mt-0.5 text-xs text-muted">
                        Date : {inv.invoice_date} · {inv.payment_note || 'À régler'}
                      </p>
                    </div>
                    <div className="text-right">
                      <p className="font-mono text-sm font-semibold text-ink tabular-nums">
                        {inv.total_ht.toLocaleString('fr-FR')} € HT
                      </p>
                      <span
                        className={`mt-1 inline-block rounded-full px-2 py-0.5 font-mono text-[11px] font-semibold ${
                          inv.max_drift_pct > 5
                            ? 'bg-red-50 text-red-700'
                            : 'bg-amber-50 text-amber-800'
                        }`}
                      >
                        Écart {inv.max_drift_pct > 0 ? '+' : ''}{inv.max_drift_pct.toFixed(1).replace('.', ',')} %
                      </span>
                    </div>
                  </button>
                )
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {agreements.map((a) => (
              <div
                key={a.id}
                className={`rounded-xl border p-4 ${
                  a.active ? 'border-hairline bg-white' : 'border-red-200 bg-red-50/50'
                }`}
              >
                <p className="text-sm font-bold text-ink">{a.supplier}</p>
                <p className="mt-1 text-xs text-muted">
                  {a.active ? `Remise -${a.discount_pct} %` : 'Aucune remise'}
                </p>
                <p
                  className={`mt-2 text-[11px] font-semibold ${
                    a.active ? 'text-emerald-700' : 'text-red-700'
                  }`}
                >
                  {a.active ? `Actif jusqu'au ${a.end_date}` : `Expiré le ${a.end_date}`}
                </p>
              </div>
            ))}
          </div>
        </div>

        {/* Right Detail Panel */}
        <div className="rounded-xl border border-hairline bg-white p-5 lg:col-span-5">
          {activeInvoice && (
            <div className="space-y-4">
              <div>
                <h2 className="font-heading text-base font-bold text-ink">
                  Contrôle de marge · Facture {activeInvoice.invoice_number}
                </h2>
                <p className="text-xs text-muted">
                  {activeInvoice.supplier} · {activeInvoice.lines.length} lignes vérifiées
                </p>
              </div>

              <div className="space-y-3">
                {activeInvoice.lines.map((ln) => (
                  <div
                    key={ln.canonical_ref}
                    className="rounded-lg border border-hairline bg-canvas p-3.5"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-sm font-semibold text-ink">{ln.designation}</span>
                      <span className="font-mono text-xs font-semibold text-red-700">
                        {ln.drift_pct === null
                          ? 'N/D'
                          : `${ln.drift_pct > 0 ? '+' : ''}${ln.drift_pct.toFixed(1).replace('.', ',')} %`}
                      </span>
                    </div>
                    <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
                      <div>
                        <p className="text-muted">Tarif Bruno</p>
                        <p className="font-mono font-semibold text-ink">
                          {ln.bruno_pu_ht === null ? 'Non référencé' : `${ln.bruno_pu_ht.toFixed(2).replace('.', ',')} €`}
                        </p>
                      </div>
                      <div>
                        <p className="text-muted">Facturé</p>
                        <p className="font-mono font-semibold text-red-700">
                          {ln.invoiced_pu_ht.toFixed(2).replace('.', ',')} €
                        </p>
                      </div>
                    </div>
                    <div className="mt-2.5 flex items-center gap-1.5 rounded bg-amber-50 px-2.5 py-1.5 text-[11px] font-medium text-amber-900">
                      <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                      <span>
                        Marge réelle estimée :{' '}
                        {ln.real_margin_pct === null
                          ? 'N/D'
                          : `${ln.real_margin_pct.toFixed(1).replace('.', ',')} % (au lieu de 38,0 %)`}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
