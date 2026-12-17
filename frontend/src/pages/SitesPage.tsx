import { Clock, Hammer } from 'lucide-react'
import { SNAPSHOT_INSTALLATIONS } from '../data/okfSnapshot'

interface SitesPageProps {
  installations: typeof SNAPSHOT_INSTALLATIONS
}

export function SitesPage({ installations }: SitesPageProps) {
  return (
    <div className="mx-auto max-w-[1280px] space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-heading text-2xl font-bold tracking-tight text-ink">
            Chantiers &amp; heures de pose
          </h1>
          <p className="mt-0.5 text-sm text-muted">
            Suivi comparatif des heures prévues vs réalisées par équipe terrain
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800">
          <Clock className="h-3.5 w-3.5" />
          +97 h d&apos;écart cumulé détecté sur l&apos;année
        </span>
      </header>

      <section className="overflow-hidden rounded-xl border border-hairline bg-white">
        <div className="flex items-center gap-2 border-b border-hairline px-5 py-4">
          <Hammer className="h-4 w-4 text-brand" />
          <h2 className="font-heading text-base font-bold text-ink">
            Relevé des chantiers récents
          </h2>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-hairline bg-canvas text-xs font-semibold uppercase tracking-wide text-muted">
              <tr>
                <th className="px-5 py-3">Semaine</th>
                <th className="px-5 py-3">Client &amp; Lieu</th>
                <th className="px-5 py-3">Équipe &amp; Travaux</th>
                <th className="px-5 py-3 text-right">Prévues</th>
                <th className="px-5 py-3 text-right">Réelles</th>
                <th className="px-5 py-3 text-right">Écart</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline">
              {installations.map((inst) => (
                <tr key={inst.id} className="hover:bg-canvas/60">
                  <td className="whitespace-nowrap px-5 py-3.5 font-mono text-xs font-semibold text-ink">
                    {inst.week} · {inst.day_of_week}
                  </td>
                  <td className="px-5 py-3.5">
                    <p className="font-semibold text-ink">{inst.client_name}</p>
                    <p className="text-xs text-muted">{inst.city}</p>
                  </td>
                  <td className="px-5 py-3.5">
                    <p className="text-xs font-semibold text-ink">{inst.team}</p>
                    <p className="text-xs text-muted">{inst.work_item}</p>
                    <p className="mt-0.5 text-[11px] text-muted/90">{inst.note}</p>
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-right font-mono text-xs text-muted">
                    {inst.planned_hours} h
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-right font-mono text-xs font-semibold text-ink">
                    {inst.actual_hours ?? '-'} h
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-right">
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-mono text-xs font-semibold ${
                        (inst.overrun_hours ?? 0) > 0
                          ? 'bg-amber-50 text-amber-800'
                          : 'bg-emerald-50 text-emerald-700'
                      }`}
                    >
                      {inst.overrun_hours === null ? 'Non clôturé' : inst.overrun_hours > 0 ? `+${inst.overrun_hours} h` : 'Conforme'}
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
