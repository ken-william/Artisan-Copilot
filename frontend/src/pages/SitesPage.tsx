import { useMemo, useState } from 'react'
import { Clock, Hammer, Search } from 'lucide-react'
import type { InstallationItem } from '../data/okfSnapshot'

interface SitesPageProps {
  installations: InstallationItem[]
}

export function SitesPage({ installations }: SitesPageProps) {
  const [onlyOverrun, setOnlyOverrun] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')

  const totalOverrunHours = useMemo(
    () =>
      installations.reduce(
        (sum, inst) => sum + (inst.overrun_hours !== null ? inst.overrun_hours : 0),
        0,
      ),
    [installations],
  )
  const overrunCount = useMemo(
    () => installations.filter((inst) => (inst.overrun_hours ?? 0) > 0).length,
    [installations],
  )

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    return installations.filter((inst) => {
      if (onlyOverrun && (inst.overrun_hours ?? 0) <= 0) return false
      if (!q) return true
      return (
        inst.client_name.toLowerCase().includes(q) ||
        inst.city.toLowerCase().includes(q) ||
        inst.team.toLowerCase().includes(q) ||
        inst.work_item.toLowerCase().includes(q)
      )
    })
  }, [installations, onlyOverrun, searchQuery])

  return (
    <div className="mx-auto max-w-[1280px] space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-editorial text-[28px] font-semibold leading-tight tracking-tight text-ink">
            Chantiers &amp; heures de pose
          </h1>
          <p className="mt-1 text-sm text-muted">
            Suivi comparatif des heures prévues et réalisées par équipe terrain
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-md border border-amber-200 bg-amber-50 px-3 py-1.5 font-mono text-xs font-semibold text-amber-800">
          <Clock className="h-3.5 w-3.5" />
          {totalOverrunHours > 0 ? `+${totalOverrunHours}` : totalOverrunHours} h cumulées · {overrunCount} chantiers en dépassement
        </span>
      </header>

      <section className="overflow-hidden rounded-lg border border-hairline bg-white">
        <div className="flex flex-col gap-3 border-b border-hairline px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2">
            <Hammer className="h-4 w-4 text-brand" />
            <h2 className="font-heading text-base font-bold text-ink">
              Relevé des chantiers ({filtered.length})
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-muted" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Client, commune, équipe..."
                className="w-52 rounded-lg border border-hairline bg-canvas py-1.5 pl-8 pr-3 text-xs text-ink placeholder:text-muted/80 focus:border-brand focus:bg-white focus:outline-none"
              />
            </div>

            <button
              type="button"
              onClick={() => setOnlyOverrun((v) => !v)}
              className={`rounded-md border px-3 py-1.5 text-xs font-semibold transition ${
                onlyOverrun
                  ? 'border-sidebar bg-sidebar text-white'
                  : 'border-hairline bg-canvas text-ink hover:border-brand'
              }`}
            >
              {onlyOverrun ? 'Tous les chantiers' : 'Dépassements uniquement'}
            </button>
          </div>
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
              {filtered.map((inst) => (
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
                    {inst.note && <p className="mt-0.5 text-[11px] text-muted/90">{inst.note}</p>}
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-right font-mono text-xs text-muted tabular-nums">
                    {inst.planned_hours} h
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-right font-mono text-xs font-semibold text-ink tabular-nums">
                    {inst.actual_hours ?? '—'} h
                  </td>
                  <td className="whitespace-nowrap px-5 py-3.5 text-right">
                    <span
                      className={`rounded-md px-2 py-0.5 font-mono text-xs font-semibold ${
                        inst.overrun_hours === null
                          ? 'bg-stone-100 text-stone-700'
                          : inst.overrun_hours > 0
                            ? 'bg-amber-50 text-amber-800'
                            : 'bg-emerald-50 text-emerald-700'
                      }`}
                    >
                      {inst.overrun_hours === null
                        ? 'En cours'
                        : inst.overrun_hours > 0
                          ? `+${inst.overrun_hours} h`
                          : 'Conforme'}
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
