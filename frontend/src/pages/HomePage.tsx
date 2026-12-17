import { useState, type FormEvent } from 'react'
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Compass,
  FileText,
  Plus,
  Search,
  TrendingUp,
} from 'lucide-react'
import { askCopilot, type ChatResponse } from '../lib/api'
import type { AlertItem, KpiSummary } from '../data/okfSnapshot'
import type { NavTab } from '../components/Sidebar'

interface HomePageProps {
  kpis: KpiSummary
  alerts: AlertItem[]
  onNavigate: (tab: NavTab) => void
  onNewQuote?: () => void
}

const QUICK_PROMPTS = [
  'Quelle TVA pour la baie alu KL-BAIE-ALU-02 dans une maison de 1978 ?',
  "Quel est le statut de l'accord fournisseur Millet ?",
  'Quelles sont les urgences prioritaires de la semaine ?',
]

const CATEGORY_BADGES: Record<string, string> = {
  'TVA & RGE': 'bg-red-50 text-red-700 border-red-200',
  'Marges & Factures': 'bg-amber-50 text-amber-800 border-amber-200',
  Fournisseurs: 'bg-sky-50 text-sky-700 border-sky-200',
  'Chantiers & Poses': 'bg-orange-50 text-orange-800 border-orange-200',
  Devis: 'bg-stone-100 text-stone-700 border-stone-200',
  Comptabilité: 'bg-stone-100 text-stone-700 border-stone-200',
}

const SHORT_MONTHS: Record<string, string> = {
  Janvier: 'Jan',
  Février: 'Fév',
  Mars: 'Mar',
  Avril: 'Avr',
  Mai: 'Mai',
  Juin: 'Juin',
  Juillet: 'Juil',
  Août: 'Août',
  Septembre: 'Sep',
  Octobre: 'Oct',
  Novembre: 'Nov',
  Décembre: 'Déc',
}

function formatEur(val: number): string {
  return new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 0 }).format(val) + ' €'
}

export function HomePage({ kpis, alerts, onNavigate, onNewQuote }: HomePageProps) {
  const [query, setQuery] = useState('')
  const [asking, setAsking] = useState(false)
  const [chatResult, setChatResult] = useState<ChatResponse | null>(null)
  const [showProof, setShowProof] = useState(false)
  const [showForecast, setShowForecast] = useState(false)
  const [selectedCategory, setSelectedCategory] = useState<string>('Toutes')

  async function handleAsk(promptText?: string) {
    const q = (promptText ?? query).trim()
    if (!q) return
    if (promptText) setQuery(promptText)
    setAsking(true)
    setShowProof(false)
    try {
      const res = await askCopilot(q)
      setChatResult(res)
    } finally {
      setAsking(false)
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    void handleAsk()
  }

  const categories = ['Toutes', ...Array.from(new Set(alerts.map((a) => a.category)))]
  const visibleAlerts =
    selectedCategory === 'Toutes'
      ? alerts
      : alerts.filter((a) => a.category === selectedCategory)

  const maxChartVal = Math.max(
    1,
    ...kpis.monthly_series.flatMap((m) => [m.signe_ht, m.facture_ht, showForecast ? (m.previsionnel_ht ?? 0) : 0]),
  )

  return (
    <div className="mx-auto max-w-[1280px] space-y-6">
      {/* Top Header */}
      <header className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <h1 className="font-editorial text-[28px] font-semibold leading-tight tracking-tight text-ink">
            Bonjour Bruno
          </h1>
          <p className="mt-1 text-sm text-muted">
            Les Ateliers Michel · {alerts.length} points demandent votre attention aujourd&apos;hui
            {' · '}{kpis.data_source === 'sql' ? 'Données SQL du kit' : 'Données de démonstration'}
          </p>
        </div>

        <div className="flex flex-col gap-2.5 sm:flex-row sm:items-center">
          <form onSubmit={onSubmit} className="relative flex items-center">
            <Search className="pointer-events-none absolute left-3.5 h-4 w-4 text-muted" />
            <input
              id="copilot-quick-input"
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Poser une question métier (TVA, devis, marge)..."
              className="w-full rounded-lg border border-hairline bg-white py-2.5 pl-10 pr-24 text-sm text-ink placeholder:text-muted/80 focus:border-brand focus:outline-none sm:w-80 md:w-96"
            />
            <button
              id="copilot-quick-submit"
              type="submit"
              disabled={asking}
              className="absolute right-1.5 rounded-md bg-sidebar px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-ink disabled:opacity-60"
            >
              {asking ? 'Analyse...' : 'Demander'}
            </button>
          </form>

          <button
            id="btn-nouveau-devis"
            type="button"
            onClick={() => (onNewQuote ? onNewQuote() : onNavigate('quotes'))}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-brand px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-hover"
          >
            <Plus className="h-4 w-4" />
            <span>Nouveau devis</span>
          </button>
        </div>
      </header>

      {/* Suggestion Chips */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-medium text-muted">
          <Compass className="h-3.5 w-3.5 text-brand" />
          Questions fréquentes :
        </span>
        {QUICK_PROMPTS.map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => void handleAsk(p)}
            className="rounded-md border border-hairline bg-white px-3 py-1 text-xs text-ink transition hover:border-brand/50 hover:bg-brand-soft"
          >
            {p}
          </button>
        ))}
      </div>

      {/* Live Copilot Answer Card */}
      {chatResult && (
        <section
          id="copilot-answer-card"
          className="rounded-lg border border-hairline bg-white p-5 shadow-sm"
        >
          <div className="flex items-start justify-between gap-4">
            <div className="space-y-2">
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-md bg-brand-soft px-2.5 py-0.5 text-xs font-semibold text-brand">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Réponse vérifiée
                </span>
                <span className="text-xs text-muted">
                  {chatResult.mode === 'google-adk'
                    ? 'Assistant intelligent + règles atelier'
                    : 'Calculateur réglementaire atelier'}
                </span>
              </div>
              <p className="whitespace-pre-line text-sm leading-relaxed text-ink">
                {chatResult.answer.replace(/\*\*/g, '')}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setChatResult(null)}
              className="text-xs text-muted hover:text-ink"
            >
              Fermer
            </button>
          </div>

          <div className="mt-3 border-t border-hairline pt-3">
            <button
              type="button"
              onClick={() => setShowProof((v) => !v)}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-ink"
            >
              {showProof ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
              <span>Comment c&apos;est vérifié ?</span>
            </button>
            {showProof && (
              <div className="mt-2.5 space-y-1.5 rounded-lg bg-canvas p-3 text-xs text-muted">
                {chatResult.sources.length > 0 && (
                  <p>
                    <strong className="text-ink">Sources consultées :</strong>{' '}
                    {chatResult.sources.join(' · ')}
                  </p>
                )}
                {chatResult.graph_rules.length > 0 && (
                  <p>
                    <strong className="text-ink">Règle appliquée :</strong>{' '}
                    {chatResult.graph_rules.join(' | ')}
                  </p>
                )}
                {chatResult.tools_called.length > 0 && (
                  <p className="font-mono text-[11px]">
                    Vérifications : {chatResult.tools_called.join(', ')}
                  </p>
                )}
              </div>
            )}
          </div>
        </section>
      )}

      {/* 4 KPI Cards */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-lg border border-hairline bg-white p-5">
          <div className="flex items-center justify-between text-xs font-medium text-muted">
            <span>CA signé (2026)</span>
            <span className="rounded-md bg-canvas p-1.5 text-ink">
              <BarChart3 className="h-4 w-4" />
            </span>
          </div>
          <div className="mt-3 flex flex-wrap items-baseline gap-2">
            <span className="whitespace-nowrap font-mono text-[22px] font-semibold tracking-tight text-ink tabular-nums">
              {formatEur(kpis.ca_signe_ht)}
            </span>
            <span className="whitespace-nowrap rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
              {kpis.taux_signature_pct} % signés
            </span>
          </div>
          <p className="mt-1.5 text-xs text-muted">
            {kpis.devis_signes} devis validés sur {kpis.devis_total} dossiers
          </p>
        </div>

        <div className="rounded-lg border border-hairline bg-white p-5">
          <div className="flex items-center justify-between text-xs font-medium text-muted">
            <span>Devis en attente</span>
            <span className="rounded-md bg-canvas p-1.5 text-ink">
              <FileText className="h-4 w-4" />
            </span>
          </div>
          <div className="mt-3 font-mono text-[22px] font-semibold tracking-tight text-ink tabular-nums">
            {kpis.devis_en_attente}
          </div>
          <p className="mt-1.5 text-xs text-muted">
            {formatEur(kpis.ca_attente_ht)} HT à relancer
          </p>
        </div>

        <div className="rounded-lg border border-hairline bg-white p-5">
          <div className="flex items-center justify-between text-xs font-medium text-muted">
            <span>Heures de pose</span>
            <span className="rounded-md bg-canvas p-1.5 text-amber-600">
              <Clock className="h-4 w-4" />
            </span>
          </div>
          <div className="mt-3 flex flex-wrap items-baseline gap-2">
            <span className="whitespace-nowrap font-mono text-[22px] font-semibold tracking-tight text-ink tabular-nums">
              +{kpis.pose_depassement_heures} h
            </span>
            <span className="whitespace-nowrap rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
              +{kpis.pose_chantiers_depasses} chantiers
            </span>
          </div>
          <p className="mt-1.5 text-xs text-muted">
            {kpis.pose_heures_reelles} h réelles vs {kpis.pose_heures_prevues} h prévues
          </p>
        </div>

        <div className="rounded-lg border border-hairline bg-white p-5">
          <div className="flex items-center justify-between text-xs font-medium text-muted">
            <span>Marge produit estimée</span>
            <span className="rounded-md bg-canvas p-1.5 text-brand">
              <TrendingUp className="h-4 w-4" />
            </span>
          </div>
          <div className="mt-3 font-mono text-[22px] font-semibold tracking-tight text-ink tabular-nums">
            {kpis.marge_moyenne_reelle_pct.toFixed(1).replace('.', ',')} %
          </div>
          <p className="mt-1.5 text-xs text-amber-700">
            Moyenne des marges sur lignes facturées rapprochées
          </p>
        </div>
      </section>

      {/* Main Split: Chart + Alerts */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Monthly Chart */}
        <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-heading text-base font-bold text-ink">
                Chiffre d&apos;affaires signé vs facturé
              </h2>
              <p className="text-xs text-muted">Suivi mensuel HT (2026) · dates des devis et écritures</p>
            </div>
            <div className="flex items-center gap-4 text-xs text-muted">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-sidebar" />
                Signé
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-sm bg-brand" />
                Facturé
              </span>
            </div>
          </div>

          <label className="mt-4 flex items-center gap-2 text-xs font-medium text-ink">
            <input type="checkbox" checked={showForecast} disabled={kpis.data_source !== 'sql'}
              onChange={(e) => setShowForecast(e.target.checked)} className="accent-brand" />
            Afficher le prévisionnel (devis en attente, non garanti)
          </label>
          {showForecast && <p className="mt-2 text-xs text-muted">Vert : montant potentiel HT des devis non signés, par mois d’émission.</p>}
          <div className="mt-4 overflow-x-auto">
            <div className="flex items-end gap-2 pt-4" style={{ height: 220, minWidth: kpis.monthly_series.length * 38 }}>
            {kpis.monthly_series.map((m) => {
              const hSigne = Math.round((m.signe_ht / maxChartVal) * 160)
              const hFact = Math.round((m.facture_ht / maxChartVal) * 160)
              return (
                <div key={m.month} className="flex flex-1 flex-col items-center gap-2">
                  <div className="flex items-end gap-1.5">
                    <div
                      title={`Signé ${m.month} : ${formatEur(m.signe_ht)}`}
                      style={{ height: Math.max(0, hSigne) }}
                      className="w-2.5 rounded-t bg-sidebar transition-all hover:opacity-85"
                    />
                    <div
                      title={`Facturé ${m.month} : ${formatEur(m.facture_ht)}`}
                      style={{ height: Math.max(0, hFact) }}
                      className="w-2.5 rounded-t bg-brand transition-all hover:opacity-85"
                    />
                    {showForecast && <div title={`Prévisionnel ${m.month} : ${formatEur(m.previsionnel_ht ?? 0)}`}
                      style={{height: Math.round(((m.previsionnel_ht ?? 0) / maxChartVal) * 160)}}
                      className="w-2.5 rounded-t bg-emerald-500" />}
                  </div>
                  <span className="text-[11px] font-medium text-muted">
                    {SHORT_MONTHS[m.month] ?? m.month.slice(0, 4)}
                  </span>
                </div>
              )
            })}
            </div>
          </div>
        </div>

        {/* Alerts Card */}
        <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-brand" />
              <h2 className="font-heading text-base font-bold text-ink">
                À traiter aujourd&apos;hui
              </h2>
              <span className="rounded-md bg-canvas px-2 py-0.5 text-xs font-semibold text-ink">
                {visibleAlerts.length}
              </span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {categories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setSelectedCategory(cat)}
                  className={`rounded-md px-2.5 py-0.5 text-[11px] font-medium transition ${
                    selectedCategory === cat
                      ? 'bg-sidebar text-white'
                      : 'bg-canvas text-muted hover:text-ink'
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4 max-h-[550px] overflow-y-auto divide-y divide-hairline">
            {visibleAlerts.map((alert) => {
              const badgeCls =
                CATEGORY_BADGES[alert.category] ?? 'bg-stone-100 text-stone-700 border-stone-200'
              const targetTab: NavTab =
                alert.category === 'Marges & Factures'
                  ? 'invoices'
                  : alert.category === 'Chantiers & Poses'
                    ? 'sites'
                    : alert.category === 'Fournisseurs'
                      ? 'rules'
                      : 'quotes'
              return (
                <div
                  key={alert.id}
                  className="flex flex-col gap-2.5 py-3.5 first:pt-1 last:pb-0 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="space-y-1">
                    <span
                      className={`inline-block rounded-md border px-2 py-0.5 text-[11px] font-semibold ${badgeCls}`}
                    >
                      {alert.category}
                    </span>
                    <p className="text-sm font-semibold text-ink">{alert.title}</p>
                    <p className="text-xs text-muted">{alert.detail}</p>
                    <p className="text-[11px] text-muted">Source : {alert.source_ref} {alert.metric_value ? `· ${alert.metric_value}` : ""}</p>
                  </div>
                  {alert.category !== "Comptabilité" && <button
                    type="button"
                    onClick={() => onNavigate(targetTab)}
                    className="shrink-0 rounded-lg border border-hairline bg-white px-3 py-1.5 text-xs font-semibold text-ink transition hover:border-brand hover:text-brand"
                  >
                    {targetTab === "invoices" ? "Voir factures" : targetTab === "sites" ? "Voir poses" : targetTab === "rules" ? "Voir accords" : "Voir devis"}
                  </button>}
                </div>
              )
            })}
          </div>
        </div>
      </section>
    </div>
  )
}
