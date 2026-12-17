import { useEffect, useState } from 'react'
import {
  BookOpen,
  CheckCircle2,
  Database,
  ExternalLink,
  Eye,
  EyeOff,
  KeyRound,
  RefreshCw,
  RotateCcw,
  Save,
  Send,
  Sparkles,
  Wrench,
} from 'lucide-react'
import type { NavTab } from '../components/Sidebar'
import {
  bootstrapAirtableTables,
  loadSettings,
  reloadOkfGraph,
  resetPricingSettings,
  syncQuoteToAirtable,
  testAirtableConnection,
  updateSettings,
  type AirtableBootstrapResult,
  type AirtableSyncResult,
  type AirtableTestResult,
  type RuntimeSettingsSnapshot,
} from '../lib/api'

interface SettingsPageProps {
  onNavigate: (tab: NavTab) => void
  onSettingsUpdated?: (next: RuntimeSettingsSnapshot) => void
}

const API_DOCS_URL =
  ((import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') ||
    'https://artisan-copilot-api.onrender.com') + '/docs'

export function SettingsPage({ onNavigate, onSettingsUpdated }: SettingsPageProps) {
  const [snapshot, setSnapshot] = useState<RuntimeSettingsSnapshot | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null)

  // Airtable fields
  const [airtableKeyInput, setAirtableKeyInput] = useState('')
  const [showAirtableKey, setShowAirtableKey] = useState(false)
  const [baseId, setBaseId] = useState('')
  const [quotesTable, setQuotesTable] = useState('Devis Copilote')
  const [linesTable, setLinesTable] = useState('Lignes de devis')
  const [atTest, setAtTest] = useState<AirtableTestResult | null>(null)
  const [atBoot, setAtBoot] = useState<AirtableBootstrapResult | null>(null)
  const [atSync, setAtSync] = useState<AirtableSyncResult | null>(null)
  const [atBusy, setAtBusy] = useState(false)

  // AI & Neo4j fields
  const [googleKeyInput, setGoogleKeyInput] = useState('')
  const [showGoogleKey, setShowGoogleKey] = useState(false)
  const [geminiModel, setGeminiModel] = useState('gemini-3.1-flash-lite')
  const [neo4jUri, setNeo4jUri] = useState('bolt://localhost:7687')
  const [neo4jUser, setNeo4jUser] = useState('neo4j')
  const [neo4jPwdInput, setNeo4jPwdInput] = useState('')
  const [showNeo4jPwd, setShowNeo4jPwd] = useState(false)

  // Workshop pricing assumptions
  const [marginTargetPct, setMarginTargetPct] = useState(38.0)
  const [freeTravelMaxMin, setFreeTravelMaxMin] = useState(45)
  const [vehicleCostPerKm, setVehicleCostPerKm] = useState(0.65)
  const [installerDayEur, setInstallerDayEur] = useState(12.5)
  const [mealHourEur, setMealHourEur] = useState(2.0)
  const [hoursDayPerson, setHoursDayPerson] = useState(7.0)
  const [acomptePct, setAcomptePct] = useState(30.0)

  function applySnapshot(s: RuntimeSettingsSnapshot) {
    setSnapshot(s)
    setBaseId(s.airtable_base_id)
    setQuotesTable(s.airtable_quotes_table)
    setLinesTable(s.airtable_lines_table)
    setGeminiModel(s.gemini_model)
    setNeo4jUri(s.neo4j_uri)
    setNeo4jUser(s.neo4j_user)
    setMarginTargetPct(s.pricing.margin_target_pct)
    setFreeTravelMaxMin(s.pricing.free_travel_max_min)
    setVehicleCostPerKm(s.pricing.vehicle_cost_per_km)
    setInstallerDayEur(s.pricing.installer_travel_day_eur)
    setMealHourEur(s.pricing.meal_eur_per_hour_person)
    setHoursDayPerson(s.pricing.hours_per_day_person)
    setAcomptePct(s.pricing.acompte_rate_pct)
    onSettingsUpdated?.(s)
  }

  useEffect(() => {
    void (async () => {
      setLoading(true)
      const { settings } = await loadSettings()
      applySnapshot(settings)
      setLoading(false)
    })()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function handleSaveAll() {
    setSaving(true)
    setFeedback(null)
    const res = await updateSettings({
      airtable_api_key: airtableKeyInput.trim() || undefined,
      airtable_base_id: baseId.trim(),
      airtable_quotes_table: quotesTable.trim(),
      airtable_lines_table: linesTable.trim(),
      google_api_key: googleKeyInput.trim() || undefined,
      gemini_model: geminiModel.trim(),
      neo4j_uri: neo4jUri.trim(),
      neo4j_user: neo4jUser.trim(),
      neo4j_password: neo4jPwdInput.trim() || undefined,
      margin_target_pct: marginTargetPct,
      free_travel_max_min: freeTravelMaxMin,
      vehicle_cost_per_km: vehicleCostPerKm,
      installer_travel_day_eur: installerDayEur,
      meal_eur_per_hour_person: mealHourEur,
      hours_per_day_person: hoursDayPerson,
      acompte_rate_pct: acomptePct,
    })
    setSaving(false)
    if (res.ok) {
      applySnapshot(res.settings)
      setAirtableKeyInput('')
      setGoogleKeyInput('')
      setNeo4jPwdInput('')
      setFeedback({ ok: true, text: 'Paramètres enregistrés et appliqués en direct.' })
    } else {
      setFeedback({
        ok: false,
        text: 'Impossible de joindre le backend pour enregistrer les paramètres.',
      })
    }
  }

  async function handleClearSecret(which: 'airtable' | 'google' | 'neo4j') {
    setSaving(true)
    const payload =
      which === 'airtable'
        ? { clear_airtable_api_key: true }
        : which === 'google'
          ? { clear_google_api_key: true }
          : { clear_neo4j_password: true }
    const res = await updateSettings(payload)
    setSaving(false)
    if (res.ok) {
      applySnapshot(res.settings)
      setFeedback({ ok: true, text: 'Clé supprimée de la session active.' })
    }
  }

  async function handleTestAirtable() {
    setAtBusy(true)
    setAtBoot(null)
    setAtSync(null)
    if (airtableKeyInput.trim() || baseId.trim()) {
      const saved = await updateSettings({
        airtable_api_key: airtableKeyInput.trim() || undefined,
        airtable_base_id: baseId.trim() || undefined,
        airtable_quotes_table: quotesTable.trim() || undefined,
        airtable_lines_table: linesTable.trim() || undefined,
      })
      if (saved.ok) {
        applySnapshot(saved.settings)
        setAirtableKeyInput('')
      }
    }
    const res = await testAirtableConnection(undefined, baseId.trim() || undefined)
    setAtTest(res)
    if (res.base_id && res.base_id !== baseId) {
      setBaseId(res.base_id)
    }
    setAtBusy(false)
  }

  async function handleBootstrapAirtable() {
    setAtBusy(true)
    const res = await bootstrapAirtableTables(
      airtableKeyInput.trim() || undefined,
      baseId.trim() || undefined,
      quotesTable.trim() || undefined,
      linesTable.trim() || undefined,
    )
    setAtBoot(res)
    setAtBusy(false)
  }

  async function handleSyncTestQuote() {
    setAtBusy(true)
    const res = await syncQuoteToAirtable({
      quote_number: 'DEV-TEST-ATELIER',
      client_name: 'SCI Les Tilleuls (Test)',
      city: 'Beaucouzé',
      human_validated: true,
      supplies_ht: 4410.0,
      labor_ht: 928.12,
      total_ht: 5338.12,
      total_ttc: 5631.72,
      gross_margin_eur: 1705.2,
      gross_margin_pct: 38.7,
      alerts: ['Test de connexion depuis Paramètres & aide'],
      lines: [
        {
          ref_product: 'KL-BAIE-ALU-02',
          designation: 'Baie coulissante alu K-Line',
          supplier: 'K-Line',
          quantity: 3,
          line_sale_ht: 4410.0,
          tva_rate: 5.5,
          rule_code: 'RGE-BAIE-02',
        },
      ],
    })
    setAtSync(res)
    setAtBusy(false)
  }

  async function handleResetPricing() {
    setSaving(true)
    const res = await resetPricingSettings()
    setSaving(false)
    if (res.ok) {
      applySnapshot(res.settings)
      setFeedback({ ok: true, text: 'Hypothèses tarifaires atelier rétablies par défaut.' })
    }
  }

  async function handleReloadGraph() {
    setSaving(true)
    const res = await reloadOkfGraph()
    const s = await loadSettings()
    applySnapshot(s.settings)
    setSaving(false)
    setFeedback({ ok: res.ok, text: res.message })
  }

  return (
    <div className="mx-auto max-w-[1280px] space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-editorial text-[28px] font-semibold leading-tight tracking-tight text-ink">
            Paramètres, intégrations &amp; guide client
          </h1>
          <p className="mt-1 text-sm text-muted">
            Branchement Airtable autonome, clés API sécurisées, hypothèses atelier et manuel de prise en main
          </p>
        </div>

        <button
          id="btn-save-all-settings"
          type="button"
          disabled={saving || loading}
          onClick={() => void handleSaveAll()}
          className="inline-flex items-center gap-2 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-hover disabled:opacity-60"
        >
          {saving ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
          <span>Enregistrer les paramètres</span>
        </button>
      </header>

      {feedback && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-xs font-medium ${
            feedback.ok
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-red-200 bg-red-50 text-red-800'
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* Live Status Strip */}
      {snapshot && (
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-lg border border-hairline bg-white p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">Airtable CRM</p>
            <p className="mt-1.5 flex items-center gap-2 text-sm font-semibold text-ink">
              <span
                className={`h-2 w-2 rounded-full ${
                  snapshot.status.airtable_live ? 'bg-emerald-500' : 'bg-amber-400'
                }`}
              />
              <span>{snapshot.status.airtable_live ? 'Clé active' : 'Mode aperçu dry-run'}</span>
            </p>
            <p className="mt-1 font-mono text-[11px] text-muted">Base : {snapshot.airtable_base_id}</p>
          </div>

          <div className="rounded-lg border border-hairline bg-white p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">Assistant Google ADK</p>
            <p className="mt-1.5 flex items-center gap-2 text-sm font-semibold text-ink">
              <span
                className={`h-2 w-2 rounded-full ${
                  snapshot.status.adk_live ? 'bg-emerald-500' : 'bg-amber-400'
                }`}
              />
              <span>{snapshot.status.adk_live ? 'Gemini Live' : 'Repli déterministe'}</span>
            </p>
            <p className="mt-1 font-mono text-[11px] text-muted">{snapshot.gemini_model}</p>
          </div>

          <div className="rounded-lg border border-hairline bg-white p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">Graphe OKF / Neo4j</p>
            <p className="mt-1.5 flex items-center gap-2 text-sm font-semibold text-ink">
              <span
                className={`h-2 w-2 rounded-full ${
                  snapshot.status.graph_backend === 'neo4j' ? 'bg-emerald-500' : 'bg-sky-500'
                }`}
              />
              <span>
                {snapshot.status.graph_backend === 'neo4j' ? 'Neo4j Cypher Live' : 'Fiches OKF en mémoire'}
              </span>
            </p>
            <p className="mt-1 font-mono text-[11px] text-muted">{snapshot.status.graph_backend}</p>
          </div>

          <div className="rounded-lg border border-hairline bg-white p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">Base Atelier</p>
            <p className="mt-1.5 flex items-center gap-2 text-sm font-semibold text-ink">
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              <span>{snapshot.status.data_source === 'sql' ? 'Données SQL réelles' : 'Jeu démo'}</span>
            </p>
            <p className="mt-1 font-mono text-[11px] text-muted">
              Objectif marge : {snapshot.pricing.margin_target_pct.toFixed(1).replace('.', ',')} %
            </p>
          </div>
        </section>
      )}

      {/* Main Grid: Airtable + AI/Neo4j + Workshop Pricing */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left 7 cols: Airtable Connector */}
        <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-7">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 font-heading text-base font-bold text-ink">
                <Database className="h-4 w-4 text-brand" />
                <span>Connecteur Airtable (Prodevis simulé)</span>
              </h2>
              <p className="mt-0.5 text-xs text-muted">
                Saisissez un jeton personnel (PAT) pour connecter l&apos;atelier à votre base Airtable sans toucher au code
              </p>
            </div>
            {snapshot?.airtable_api_key.configured && (
              <span className="rounded-md bg-emerald-50 px-2.5 py-1 font-mono text-[11px] font-semibold text-emerald-700">
                Clé : {snapshot.airtable_api_key.masked}
              </span>
            )}
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3.5 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label htmlFor="input-airtable-key" className="block text-xs font-semibold text-ink">
                Jeton API Airtable (Personal Access Token)
              </label>
              <div className="mt-1 flex gap-2">
                <div className="relative flex-1">
                  <input
                    id="input-airtable-key"
                    type={showAirtableKey ? 'text' : 'password'}
                    value={airtableKeyInput}
                    onChange={(e) => setAirtableKeyInput(e.target.value)}
                    placeholder={
                      snapshot?.airtable_api_key.configured
                        ? `Déjà configuré (${snapshot.airtable_api_key.masked}) — saisir pour remplacer`
                        : 'patXXXXXXXXXXXXXX.YYYYYY...'
                    }
                    className="w-full rounded-lg border border-hairline bg-canvas px-3 py-2 pr-9 font-mono text-xs text-ink focus:border-brand focus:bg-white focus:outline-none"
                  />
                  <button
                    type="button"
                    aria-label="Afficher ou masquer la clé Airtable"
                    onClick={() => setShowAirtableKey((v) => !v)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted hover:text-ink"
                  >
                    {showAirtableKey ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                  </button>
                </div>
                {snapshot?.airtable_api_key.configured && (
                  <button
                    type="button"
                    onClick={() => void handleClearSecret('airtable')}
                    className="rounded-lg border border-hairline px-3 py-2 text-xs font-medium text-muted hover:border-red-300 hover:text-red-700"
                  >
                    Effacer
                  </button>
                )}
              </div>
            </div>

            <div>
              <label htmlFor="input-airtable-base" className="block text-xs font-semibold text-ink">
                Identifiant Base Airtable (<code className="font-mono">app...</code>)
              </label>
              <input
                id="input-airtable-base"
                type="text"
                value={baseId}
                onChange={(e) => setBaseId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-xs text-ink focus:border-brand focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="input-airtable-quotes-table" className="block text-xs font-semibold text-ink">
                Table Devis / Pré-devis
              </label>
              <input
                id="input-airtable-quotes-table"
                type="text"
                value={quotesTable}
                onChange={(e) => setQuotesTable(e.target.value)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink focus:border-brand focus:bg-white focus:outline-none"
              />
            </div>

            <div className="sm:col-span-2">
              <label htmlFor="input-airtable-lines-table" className="block text-xs font-semibold text-ink">
                Table Lignes de devis
              </label>
              <input
                id="input-airtable-lines-table"
                type="text"
                value={linesTable}
                onChange={(e) => setLinesTable(e.target.value)}
                className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink focus:border-brand focus:bg-white focus:outline-none"
              />
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            <button
              id="btn-test-airtable"
              type="button"
              disabled={atBusy}
              onClick={() => void handleTestAirtable()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sidebar px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-ink disabled:opacity-60"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${atBusy ? 'animate-spin' : ''}`} />
              <span>Tester la connexion</span>
            </button>

            <button
              id="btn-bootstrap-airtable"
              type="button"
              disabled={atBusy}
              onClick={() => void handleBootstrapAirtable()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-hairline bg-white px-3.5 py-2 text-xs font-semibold text-ink transition hover:border-brand disabled:opacity-60"
            >
              <Wrench className="h-3.5 w-3.5" />
              <span>Initialiser les tables</span>
            </button>

            <button
              id="btn-sync-test-airtable"
              type="button"
              disabled={atBusy}
              onClick={() => void handleSyncTestQuote()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-hairline bg-white px-3.5 py-2 text-xs font-semibold text-ink transition hover:border-brand disabled:opacity-60"
            >
              <Send className="h-3.5 w-3.5" />
              <span>Envoyer un devis test</span>
            </button>
          </div>

          {atTest && (
            <div
              className={`mt-4 rounded-lg border p-3.5 text-xs ${
                atTest.connected
                  ? 'border-emerald-200 bg-emerald-50/70 text-emerald-950'
                  : 'border-amber-200 bg-amber-50 text-amber-950'
              }`}
            >
              <p className="font-semibold">{atTest.message}</p>
              {atTest.bases.length > 0 && (
                <div className="mt-2 flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] font-medium">Bases accessibles :</span>
                  {atTest.bases.map((b) => (
                    <button
                      key={b.id}
                      type="button"
                      onClick={() => setBaseId(b.id)}
                      className={`rounded border px-2 py-0.5 font-mono text-[11px] ${
                        baseId === b.id
                          ? 'border-brand bg-white font-semibold text-brand'
                          : 'border-hairline bg-white text-ink'
                      }`}
                    >
                      {b.name} ({b.id})
                    </button>
                  ))}
                </div>
              )}
              {atTest.tables.length > 0 && (
                <p className="mt-1.5 font-mono text-[11px]">
                  Tables détectées : {atTest.tables.map((t) => `${t.name} (${t.fields_count} champs)`).join(' · ')}
                </p>
              )}
            </div>
          )}

          {atBoot && (
            <div
              className={`mt-3 rounded-lg border px-3.5 py-2.5 text-xs ${
                atBoot.ready
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                  : 'border-amber-200 bg-amber-50 text-amber-900'
              }`}
            >
              {atBoot.message}
            </div>
          )}

          {atSync && (
            <div className="mt-3 rounded-lg border border-hairline bg-canvas p-3.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold text-ink">{atSync.message}</p>
                {atSync.airtable_url && (
                  <a
                    href={atSync.airtable_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-semibold text-brand hover:underline"
                  >
                    <span>Ouvrir Airtable</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </div>
              {atSync.payload_preview && (
                <pre className="mt-2 max-h-40 overflow-auto rounded bg-white p-2.5 font-mono text-[11px] text-ink">
                  {JSON.stringify(atSync.payload_preview, null, 2)}
                </pre>
              )}
            </div>
          )}

          {/* Client Onboarding Steps */}
          <div className="mt-5 rounded-lg border border-hairline bg-well p-4 text-xs">
            <p className="font-semibold text-ink">
              Comment le client connecte son propre compte Airtable en 3 étapes :
            </p>
            <ol className="mt-2 list-decimal space-y-1 pl-4 text-muted">
              <li>
                Créer un jeton sur <code className="font-mono text-ink">airtable.com/create/tokens</code> avec les droits{' '}
                <code className="font-mono text-ink">data.records:read</code>,{' '}
                <code className="font-mono text-ink">data.records:write</code>,{' '}
                <code className="font-mono text-ink">schema.bases:read</code> et{' '}
                <code className="font-mono text-ink">schema.bases:write</code>.
              </li>
              <li>
                Coller le jeton ci-dessus, cliquer sur <strong>Tester la connexion</strong> puis sélectionner la base cible.
              </li>
              <li>
                Cliquer sur <strong>Initialiser les tables</strong> (création automatique de{' '}
                <code className="font-mono text-ink">Devis Copilote</code> et{' '}
                <code className="font-mono text-ink">Lignes de devis</code>), puis synchroniser tout pré-devis depuis{' '}
                <strong>Mes devis</strong>.
              </li>
            </ol>
          </div>
        </div>

        {/* Right 5 cols: AI/Neo4j + Bruno Pricing */}
        <div className="space-y-6 lg:col-span-5">
          {/* AI & Neo4j */}
          <div className="rounded-lg border border-hairline bg-white p-5">
            <h2 className="flex items-center gap-2 font-heading text-base font-bold text-ink">
              <KeyRound className="h-4 w-4 text-brand" />
              <span>Clés IA (Google ADK) &amp; Graphe Neo4j</span>
            </h2>
            <p className="mt-0.5 text-xs text-muted">
              Aucune clé brute n&apos;est renvoyée au navigateur ni stockée dans Git
            </p>

            <div className="mt-4 space-y-3">
              <div>
                <label htmlFor="input-google-key" className="block text-xs font-semibold text-ink">
                  Clé Gemini (<code className="font-mono">GOOGLE_API_KEY</code>)
                </label>
                <div className="mt-1 flex gap-2">
                  <div className="relative flex-1">
                    <input
                      id="input-google-key"
                      type={showGoogleKey ? 'text' : 'password'}
                      value={googleKeyInput}
                      onChange={(e) => setGoogleKeyInput(e.target.value)}
                      placeholder={
                        snapshot?.google_api_key.configured
                          ? `Active (${snapshot.google_api_key.masked})`
                          : 'Vide = repli déterministe garanti'
                      }
                      className="w-full rounded-lg border border-hairline bg-canvas px-3 py-2 pr-9 font-mono text-xs text-ink"
                    />
                    <button
                      type="button"
                      onClick={() => setShowGoogleKey((v) => !v)}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted hover:text-ink"
                    >
                      {showGoogleKey ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                    </button>
                  </div>
                  {snapshot?.google_api_key.configured && (
                    <button
                      type="button"
                      onClick={() => void handleClearSecret('google')}
                      className="rounded-lg border border-hairline px-2.5 py-2 text-xs text-muted hover:text-red-700"
                    >
                      Effacer
                    </button>
                  )}
                </div>
              </div>

              <div>
                <label htmlFor="select-gemini-model" className="block text-xs font-semibold text-ink">
                  Modèle Google ADK
                </label>
                <select
                  id="select-gemini-model"
                  value={geminiModel}
                  onChange={(e) => setGeminiModel(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-xs text-ink"
                >
                  <option value="gemini-3.1-flash-lite">gemini-3.1-flash-lite (Option 1 · 1–3 €/mois)</option>
                  <option value="gemini-2.5-flash">gemini-2.5-flash</option>
                </select>
              </div>

              <div className="grid grid-cols-2 gap-2.5 pt-1">
                <div>
                  <label className="block text-xs font-semibold text-ink">Neo4j URI</label>
                  <input
                    type="text"
                    value={neo4jUri}
                    onChange={(e) => setNeo4jUri(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-ink">Utilisateur Neo4j</label>
                  <input
                    type="text"
                    value={neo4jUser}
                    onChange={(e) => setNeo4jUser(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-ink">Mot de passe Neo4j</label>
                <div className="mt-1 flex gap-2">
                  <div className="relative flex-1">
                    <input
                      type={showNeo4jPwd ? 'text' : 'password'}
                      value={neo4jPwdInput}
                      onChange={(e) => setNeo4jPwdInput(e.target.value)}
                      placeholder={
                        snapshot?.neo4j_password.configured
                          ? `Configuré (${snapshot.neo4j_password.masked})`
                          : 'Vide = repli automatique OKF en mémoire'
                      }
                      className="w-full rounded-lg border border-hairline bg-canvas px-3 py-1.5 pr-9 font-mono text-xs text-ink"
                    />
                    <button
                      type="button"
                      onClick={() => setShowNeo4jPwd((v) => !v)}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted hover:text-ink"
                    >
                      {showNeo4jPwd ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                    </button>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleReloadGraph()}
                    className="rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-xs font-semibold text-ink hover:border-brand"
                  >
                    Recharger
                  </button>
                </div>
              </div>

              <p className="rounded-md border border-hairline bg-canvas px-3 py-2 text-[11px] text-muted">
                Sur l&apos;hébergement gratuit Render, les saisies ci-dessus s&apos;appliquent immédiatement en mémoire ; pour les figer après redémarrage, reportez-les dans les variables d&apos;environnement Render.
              </p>
            </div>
          </div>

          {/* Bruno Workshop Assumptions */}
          <div className="rounded-lg border border-hairline bg-white p-5">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 font-heading text-base font-bold text-ink">
                <Sparkles className="h-4 w-4 text-brand" />
                <span>Hypothèses tarifaires Bruno</span>
              </h2>
              <button
                type="button"
                onClick={() => void handleResetPricing()}
                className="inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-brand"
              >
                <RotateCcw className="h-3 w-3" />
                <span>Rétablir</span>
              </button>
            </div>

            <div className="mt-3.5 grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block font-semibold text-ink">Objectif marge (%)</label>
                <input
                  type="number"
                  step="0.5"
                  value={marginTargetPct}
                  onChange={(e) => setMarginTargetPct(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2.5 py-1.5 font-mono text-sm text-ink"
                />
              </div>
              <div>
                <label className="block font-semibold text-ink">Trajet offert max (min)</label>
                <input
                  id="input-free-travel-min"
                  type="number"
                  value={freeTravelMaxMin}
                  onChange={(e) => setFreeTravelMaxMin(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2.5 py-1.5 font-mono text-sm text-ink"
                />
              </div>
              <div>
                <label className="block font-semibold text-ink">Coût km (€ HT)</label>
                <input
                  type="number"
                  step="0.05"
                  value={vehicleCostPerKm}
                  onChange={(e) => setVehicleCostPerKm(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2.5 py-1.5 font-mono text-sm text-ink"
                />
              </div>
              <div>
                <label className="block font-semibold text-ink">Indemnité poseur (€/j)</label>
                <input
                  type="number"
                  step="0.5"
                  value={installerDayEur}
                  onChange={(e) => setInstallerDayEur(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2.5 py-1.5 font-mono text-sm text-ink"
                />
              </div>
              <div>
                <label className="block font-semibold text-ink">Panier repas (€/h)</label>
                <input
                  type="number"
                  step="0.5"
                  value={mealHourEur}
                  onChange={(e) => setMealHourEur(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2.5 py-1.5 font-mono text-sm text-ink"
                />
              </div>
              <div>
                <label className="block font-semibold text-ink">Acompte commande (%)</label>
                <input
                  type="number"
                  step="5"
                  value={acomptePct}
                  onChange={(e) => setAcomptePct(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-2.5 py-1.5 font-mono text-sm text-ink"
                />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Client Onboarding Guide */}
      <section className="rounded-lg border border-hairline bg-white p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 font-heading text-base font-bold text-ink">
              <BookOpen className="h-4 w-4 text-brand" />
              <span>Guide de prise en main — Les Ateliers Michel</span>
            </h2>
            <p className="mt-0.5 text-xs text-muted">
              Parcours recommandé au quotidien pour Bruno et les commerciaux (sans compétence technique requise)
            </p>
          </div>
          <a
            href={API_DOCS_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-xs font-semibold text-ink hover:border-brand"
          >
            <span>Documentation API (Swagger)</span>
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3.5 md:grid-cols-5">
          {[
            {
              step: '1. Piloter la journée',
              desc: 'Consultez les KPIs SQL réels, les 28 alertes et posez toute question TVA/accord au copilote.',
              btn: 'Accueil',
              tab: 'home' as NavTab,
            },
            {
              step: '2. Pré-devis < 90 s',
              desc: 'Collez les notes de visite, vérifiez la ventilation Multi-TVA par ligne, imprimez ou envoyez vers Airtable.',
              btn: 'Mes devis',
              tab: 'quotes' as NavTab,
            },
            {
              step: '3. Suivre les poses',
              desc: 'Repérez les écarts heures prévues vs réelles (+97 h cumulées) par équipe et client.',
              btn: 'Chantiers & poses',
              tab: 'sites' as NavTab,
            },
            {
              step: '4. Protéger les marges',
              desc: 'Contrôlez chaque hausse tarifaire fournisseur (+9,8 % sur FA5369) et les accords expirés.',
              btn: 'Tarifs & factures',
              tab: 'invoices' as NavTab,
            },
            {
              step: '5. Adapter les règles',
              desc: 'Modifiez seuils RGE, taux de TVA ou accords fournisseurs en direct via Éditer & gouverner.',
              btn: 'Règles & transparence',
              tab: 'rules' as NavTab,
            },
          ].map((item) => (
            <div key={item.step} className="flex flex-col justify-between rounded-lg border border-hairline bg-canvas p-3.5">
              <div>
                <p className="text-xs font-bold text-ink">{item.step}</p>
                <p className="mt-1.5 text-[11.5px] leading-relaxed text-muted">{item.desc}</p>
              </div>
              <button
                type="button"
                onClick={() => onNavigate(item.tab)}
                className="mt-3 w-full rounded-md border border-hairline bg-white px-2.5 py-1.5 text-xs font-semibold text-ink transition hover:border-brand hover:text-brand"
              >
                Ouvrir {item.btn} →
              </button>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
