import { FileText, Sparkles } from 'lucide-react'
import { SNAPSHOT_QUOTES } from '../data/okfSnapshot'

interface QuotesPageProps {
  quotes: typeof SNAPSHOT_QUOTES
}

const STATUS_BADGE: Record<string, string> = {
  signe: 'bg-emerald-50 text-emerald-700',
  valide: 'bg-emerald-50 text-emerald-700',
  envoye: 'bg-sky-50 text-sky-700',
  relance: 'bg-amber-50 text-amber-800',
  brouillon: 'bg-stone-100 text-stone-700',
}

export function QuotesPage({ quotes }: QuotesPageProps) {
  return (
    <div className="mx-auto max-w-[1280px] space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-heading text-2xl font-bold tracking-tight text-ink">
            Mes devis &amp; chiffrages
          </h1>
          <p className="mt-0.5 text-sm text-muted">
            Suivi des devis clients · Atelier interactif Pré-Devis planifié sur l&apos;Issue #7
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-hairline bg-white px-3 py-1.5 text-xs font-medium text-muted">
          <Sparkles className="h-3.5 w-3.5 text-brand" />
          Multi-TVA par ligne · Garde-fou marge activé
        </span>
      </header>

      <section className="overflow-hidden rounded-xl border border-hairline bg-white">
        <div className="flex items-center justify-between border-b border-hairline px-5 py-4">
          <div className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-brand" />
            <h2 className="font-heading text-base font-bold text-ink">
              Derniers dossiers devis
            </h2>
          </div>
          <span className="text-xs text-muted">{quotes.length} dossiers affichés</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-hairline bg-canvas text-xs font-semibold uppercase tracking-wide text-muted">
              <tr>
                <th className="px-5 py-3">N° Devis</th>
                <th className="px-5 py-3">Client &amp; Ville</th>
                <th className="px-5 py-3">Ouvrages</th>
                <th className="px-5 py-3 text-right">Total HT</th>
                <th className="px-5 py-3 text-right">TVA</th>
                <th className="px-5 py-3 text-right">Marge</th>
                <th className="px-5 py-3">Statut</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline">
              {quotes.map((q) => (
                <tr key={q.id} className="hover:bg-canvas/60">
                  <td className="whitespace-nowrap px-5 py-3.5 font-mono text-xs font-semibold text-ink">
                    {q.quote_number}
                  </td>
                  <td className="px-5 py-3.5">
                    <p className="font-semibold text-ink">{q.client_name}</p>
                    <p className="text-xs text-muted">{q.city}</p>
                  </td>
                  <td className="max-w-md px-5 py-3.5 text-xs text-muted">{q.object_summary}</td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-right font-mono text-sm font-semibold tabular-nums text-ink">
                    {q.total_ht.toLocaleString('fr-FR')} €
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-right font-mono text-xs text-muted">
                    {q.tva_rate === null ? 'À vérifier' : `${q.tva_rate.toFixed(1).replace('.', ',')} %`}
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-right font-mono text-xs font-semibold text-ink">
                    {q.gross_margin_pct === null ? 'Non disponible' : q.gross_margin_pct.toFixed(1).replace('.', ',') + ' %'}
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5">
                    <span
                      className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${
                        STATUS_BADGE[q.status] ?? 'bg-stone-100 text-stone-700'
                      }`}
                    >
                      {q.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
