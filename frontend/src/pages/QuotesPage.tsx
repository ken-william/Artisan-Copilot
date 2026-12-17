import { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Copy,
  Database,
  ExternalLink,
  FileText,
  Plus,
  Printer,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Trash2,
} from 'lucide-react'
import type { NavTab } from '../components/Sidebar'
import type { OkfProduct, QuoteItem } from '../data/okfSnapshot'
import {
  calculatePredevis,
  extractPredevisNotes,
  syncQuoteToAirtable,
  type AirtableSyncResult,
  type QuoteCalculationResponse,
} from '../lib/api'

interface QuotesPageProps {
  quotes: QuoteItem[]
  products: OkfProduct[]
  initialView?: 'atelier' | 'list'
  launchKey?: number
  onNavigate?: (tab: NavTab) => void
}

interface EditableLine {
  uid: string
  ref_product: string | null
  designation: string
  dimensions: string
  quantity: number
  is_commercial_local: boolean
}

const NOTE_PRESETS: { id: string; label: string; tag: string; notes: string }[] = [
  {
    id: 'gaudin',
    label: 'Gaudin (1978)',
    tag: 'TVA 5,5 % + dépose',
    notes:
      'visite Gaudin · Les Ponts-de-Cé\nsalon : baie 240 alu RAL 7016 remplace ancienne bois, dépose totale\ncuisine : 1 fenetre pvc 2v 115x125\nmaison 1978\n3 VR élec Somfy',
  },
  {
    id: 'pasquier',
    label: 'Pasquier (3e ét.)',
    tag: 'Sur-mesure + étage',
    notes:
      'Pasquier - Angers - appart 3e étage SANS ascenseur\n4 fenêtres pvc 2v, dont 1 cintrée sur-mesure\nmaison 1985',
  },
  {
    id: 'tilleuls',
    label: 'SCI Tilleuls (Mixte)',
    tag: 'Multi-TVA 5,5 % & 20 %',
    notes:
      'SCI Les Tilleuls · Beaucouzé (immeuble 1990)\n3 baies alu logement + 1 agencement local commercial RDC\ndépose ok',
  },
]

const KNOWN_CITIES = [
  "Le Lion-d'Angers",
  'Angers',
  'Avrillé',
  'Montreuil-Juigné',
  'Beaucouzé',
  'Les Ponts-de-Cé',
  'Trélazé',
  "Saint-Barthélemy-d'Anjou",
  'Brissac',
  'Cholet',
  'Saumur',
  'Nantes',
  'Laval',
]

const STATUS_BADGE: Record<string, string> = {
  signe: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  valide: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  envoye: 'bg-sky-50 text-sky-700 border-sky-200',
  relance: 'bg-amber-50 text-amber-800 border-amber-200',
  en_attente: 'bg-amber-50 text-amber-800 border-amber-200',
  perdu: 'bg-red-50 text-red-700 border-red-200',
  a_refaire: 'bg-orange-50 text-orange-800 border-orange-200',
  brouillon: 'bg-stone-100 text-stone-700 border-stone-200',
}

const STATUS_LABELS: Record<string, string> = {
  signe: 'Signé',
  valide: 'Validé',
  envoye: 'Envoyé',
  relance: 'À relancer',
  en_attente: 'En attente',
  perdu: 'Perdu',
  a_refaire: 'À refaire',
  brouillon: 'Brouillon',
}

function fmtEur(val: number): string {
  return val.toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' €'
}

export function QuotesPage({
  quotes,
  products,
  initialView = 'list',
  launchKey = 0,
  onNavigate,
}: QuotesPageProps) {
  const [view, setView] = useState<'atelier' | 'list'>(initialView)
  const [rightTab, setRightTab] = useState<'summary' | 'preview' | 'rules'>('summary')

  // Atelier Pré-Devis state
  const [rawNotes, setRawNotes] = useState(NOTE_PRESETS[0].notes)
  const [extracting, setExtracting] = useState(false)
  const [extractionMode, setExtractionMode] = useState<string>('')
  const [uncertainties, setUncertainties] = useState<string[]>([])
  const [sanitizedInjections, setSanitizedInjections] = useState<string[]>([])

  const [clientName, setClientName] = useState('M. et Mme Gaudin')
  const [city, setCity] = useState('Les Ponts-de-Cé')
  const [buildingAge, setBuildingAge] = useState<'over_2y' | 'under_2y' | 'unknown'>('over_2y')
  const [deposeTotale, setDeposeTotale] = useState(true)
  const [etage, setEtage] = useState(0)
  const [sansAscenseur, setSansAscenseur] = useState(false)
  const [hyperCentre, setHyperCentre] = useState(false)
  const [isCommercialLocal, setIsCommercialLocal] = useState(false)
  const [nbPoseurs, setNbPoseurs] = useState(2)

  const [lines, setLines] = useState<EditableLine[]>([
    {
      uid: 'l-1',
      ref_product: 'KL-BAIE-ALU-02',
      designation: 'Baie coulissante alu RAL 7016',
      dimensions: '215 x 210 cm',
      quantity: 1,
      is_commercial_local: false,
    },
    {
      uid: 'l-2',
      ref_product: 'PVC-FEN-CONF-04',
      designation: 'Fenêtre PVC 2 vantaux',
      dimensions: '115 x 125 cm',
      quantity: 1,
      is_commercial_local: false,
    },
    {
      uid: 'l-3',
      ref_product: 'VR-ELEC-SOMFY-09',
      designation: 'Volet roulant motorisé Somfy io',
      dimensions: 'Standard',
      quantity: 3,
      is_commercial_local: false,
    },
  ])

  const [calcResult, setCalcResult] = useState<QuoteCalculationResponse | null>(null)
  const [calculating, setCalculating] = useState(false)
  const [brunoValidated, setBrunoValidated] = useState(false)
  const [copiedSummary, setCopiedSummary] = useState(false)
  const [syncingAirtable, setSyncingAirtable] = useState(false)
  const [airtableRes, setAirtableRes] = useState<AirtableSyncResult | null>(null)

  // Dossiers devis list filters
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('Tous')

  useEffect(() => {
    if (launchKey > 0) {
      setView(initialView)
    }
  }, [initialView, launchKey])

  const requestPayload = useMemo(
    () => ({
      client_name: clientName || 'Client chantier',
      city: city || 'Angers',
      building_over_2y: buildingAge === 'unknown' ? null : buildingAge === 'over_2y',
      is_commercial_local: isCommercialLocal,
      depose_totale: deposeTotale,
      etage: Number.isFinite(etage) ? etage : 0,
      sans_ascenseur: sansAscenseur,
      hyper_centre: hyperCentre,
      nb_poseurs: Math.max(1, Number.isFinite(nbPoseurs) ? nbPoseurs : 2),
      lines: lines.map((l) => ({
        ref_product: l.ref_product,
        designation: l.designation || 'Ouvrage menuiserie',
        dimensions: l.dimensions,
        quantity: Math.max(1, l.quantity),
        is_commercial_local: l.is_commercial_local,
      })),
    }),
    [
      clientName,
      city,
      buildingAge,
      isCommercialLocal,
      deposeTotale,
      etage,
      sansAscenseur,
      hyperCentre,
      nbPoseurs,
      lines,
    ],
  )

  async function runCalculation() {
    if (requestPayload.lines.length === 0) {
      setCalcResult(null)
      return
    }
    setCalculating(true)
    try {
      const res = await calculatePredevis(requestPayload)
      setCalcResult(res)
    } finally {
      setCalculating(false)
    }
  }

  useEffect(() => {
    if (view !== 'atelier') return
    let active = true
    const timer = setTimeout(() => {
      if (requestPayload.lines.length === 0) return
      setCalculating(true)
      void calculatePredevis(requestPayload).then((res) => {
        if (active) {
          setCalcResult(res)
          setCalculating(false)
        }
      })
    }, 240)
    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [view, requestPayload])

  async function handleExtractNotes() {
    if (!rawNotes.trim()) return
    setExtracting(true)
    setBrunoValidated(false)
    try {
      const res = await extractPredevisNotes(rawNotes)
      setClientName(res.client_name || 'Client chantier')
      setCity(res.city || 'Angers')
      setBuildingAge(
        res.building_over_2y === null
          ? 'unknown'
          : res.building_over_2y
            ? 'over_2y'
            : 'under_2y',
      )
      setDeposeTotale(Boolean(res.depose_totale))
      setExtractionMode(res.extraction_mode || '')
      setUncertainties(res.uncertainties || [])
      setSanitizedInjections(res.sanitized_injections || [])

      const lowNotes = rawNotes.toLowerCase()
      const hasCommercialHint = lowNotes.includes('local commercial') || lowNotes.includes('local pro')
      const floorMatch = lowNotes.match(/(\d+)\s*(?:e|[èe]me)?\s*[ée]tage/)
      if (floorMatch) {
        setEtage(Number(floorMatch[1]))
        setSansAscenseur(lowNotes.includes('sans ascenseur'))
      } else {
        setEtage(0)
        setSansAscenseur(false)
      }
      setHyperCentre(lowNotes.includes('hyper-centre') || lowNotes.includes('hypercentre'))
      setIsCommercialLocal(false)

      const mapped: EditableLine[] = (res.lines || []).map((ln, idx) => {
        const prod = ln.ref_product ? products.find((p) => p.id === ln.ref_product) : undefined
        const isAgenc =
          (prod?.category || '').toLowerCase().includes('agencement') ||
          ln.designation.toLowerCase().includes('agencement')
        return {
          uid: `ext-${Date.now()}-${idx}`,
          ref_product: ln.ref_product,
          designation: ln.designation || prod?.designation || 'Menuiserie',
          dimensions: ln.dimensions || prod?.standard_dimensions || 'Standard',
          quantity: Math.max(1, ln.quantity || 1),
          is_commercial_local: hasCommercialHint && isAgenc,
        }
      })
      if (mapped.length > 0) setLines(mapped)
    } finally {
      setExtracting(false)
    }
  }

  function handlePresetClick(preset: (typeof NOTE_PRESETS)[number]) {
    setRawNotes(preset.notes)
    setBrunoValidated(false)
    setUncertainties([])
    setSanitizedInjections([])
  }

  function handleProductChange(uid: string, refId: string) {
    setBrunoValidated(false)
    const nextRef = refId === '__CUSTOM__' ? null : refId
    const prod = nextRef ? products.find((p) => p.id === nextRef) : undefined
    setLines((prev) =>
      prev.map((l) =>
        l.uid === uid
          ? {
              ...l,
              ref_product: nextRef,
              designation: prod ? prod.designation : 'Ouvrage sur-mesure (à chiffrer)',
              dimensions: prod ? prod.standard_dimensions : 'Cote à métrer',
            }
          : l,
      ),
    )
  }

  function addLine() {
    setBrunoValidated(false)
    const defaultProd = products[0]
    setLines((prev) => [
      ...prev,
      {
        uid: `ln-${Date.now()}`,
        ref_product: defaultProd?.id ?? null,
        designation: defaultProd?.designation ?? 'Ouvrage sur-mesure',
        dimensions: defaultProd?.standard_dimensions ?? 'À métrer',
        quantity: 1,
        is_commercial_local: false,
      },
    ])
  }

  function removeLine(uid: string) {
    setBrunoValidated(false)
    setLines((prev) => (prev.length > 1 ? prev.filter((l) => l.uid !== uid) : prev))
  }

  async function handleCopySummary() {
    if (!calcResult) return
    const text = [
      `PRÉ-DEVIS — LES ATELIERS MICHEL`,
      `Client : ${calcResult.client_name} (${calcResult.city})`,
      ...calcResult.lines.map(
        (l) => `- ${l.quantity}x ${l.designation} [${l.dimensions}] : ${fmtEur(l.line_sale_ht)} HT (TVA ${l.tva_rate} %)`,
      ),
      `Total HT : ${fmtEur(calcResult.total_ht)}`,
      `Total TTC : ${fmtEur(calcResult.total_ttc)} (Acompte 30 % : ${fmtEur(calcResult.acompte_30_ttc)})`,
    ].join('\n')
    try {
      await navigator.clipboard.writeText(text)
      setCopiedSummary(true)
      setTimeout(() => setCopiedSummary(false), 1800)
    } catch {
      // ignore clipboard errors
    }
  }

  async function handleSyncAirtable() {
    if (!calcResult) return
    setSyncingAirtable(true)
    setAirtableRes(null)
    try {
      const res = await syncQuoteToAirtable({
        client_name: calcResult.client_name,
        city: calcResult.city,
        human_validated: brunoValidated,
        supplies_ht: calcResult.supplies_ht,
        labor_ht: calcResult.labor_ht,
        total_ht: calcResult.total_ht,
        total_ttc: calcResult.total_ttc,
        gross_margin_eur: calcResult.gross_margin_eur,
        gross_margin_pct: calcResult.gross_margin_pct,
        alerts: calcResult.alerts,
        blocking_alerts: calcResult.blocking_alerts,
        lines: calcResult.lines.map((l) => ({
          ref_product: l.ref_product,
          designation: l.designation,
          supplier: l.supplier || 'Sur-mesure',
          quantity: l.quantity,
          line_sale_ht: l.line_sale_ht,
          tva_rate: l.tva_rate,
          rule_code: l.rule_code,
        })),
      })
      setAirtableRes(res)
    } finally {
      setSyncingAirtable(false)
    }
  }

  // Filtered quote archive
  const statuses = useMemo(
    () => ['Tous', ...Array.from(new Set(quotes.map((q) => q.status)))],
    [quotes],
  )
  const filteredQuotes = useMemo(() => {
    const qLower = searchQuery.trim().toLowerCase()
    return quotes.filter((q) => {
      const matchStatus = statusFilter === 'Tous' || q.status === statusFilter
      const matchSearch =
        !qLower ||
        q.quote_number.toLowerCase().includes(qLower) ||
        q.client_name.toLowerCase().includes(qLower) ||
        q.city.toLowerCase().includes(qLower) ||
        q.object_summary.toLowerCase().includes(qLower)
      return matchStatus && matchSearch
    })
  }, [quotes, statusFilter, searchQuery])

  const filteredTotalHt = useMemo(
    () => filteredQuotes.reduce((acc, q) => acc + (q.total_ht || 0), 0),
    [filteredQuotes],
  )

  return (
    <div className="mx-auto max-w-[1280px] space-y-6">
      <header className="flex flex-col gap-3 print:hidden sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-editorial text-[28px] font-semibold leading-tight tracking-tight text-ink">
            Mes devis &amp; atelier de chiffrage
          </h1>
          <p className="mt-1 text-sm text-muted">
            Relevés terrain, chiffrage multi-TVA par ligne et suivi des dossiers clients
          </p>
        </div>

        <div className="inline-flex rounded-lg border border-hairline bg-white p-1">
          <button
            id="tab-quotes-atelier"
            type="button"
            onClick={() => setView('atelier')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3.5 py-1.5 text-xs font-semibold transition ${
              view === 'atelier' ? 'bg-sidebar text-white' : 'text-muted hover:text-ink'
            }`}
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Atelier Pré-Devis</span>
          </button>
          <button
            id="tab-quotes-list"
            type="button"
            onClick={() => setView('list')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3.5 py-1.5 text-xs font-semibold transition ${
              view === 'list' ? 'bg-sidebar text-white' : 'text-muted hover:text-ink'
            }`}
          >
            <FileText className="h-3.5 w-3.5" />
            <span>Dossiers devis ({quotes.length})</span>
          </button>
        </div>
      </header>

      {view === 'atelier' ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left 7 columns: Field notes -> Site params -> Lines */}
          <div className="space-y-5 print:hidden lg:col-span-7">
            {/* 1. Field Notes Intake */}
            <section className="rounded-xl border border-hairline bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-heading text-base font-bold text-ink">
                    1. Relevé de chantier
                  </h2>
                  <p className="text-xs text-muted">
                    Collez vos notes brutes de visite pour pré-remplir le devis
                  </p>
                </div>
                {extractionMode && (
                  <span className="rounded-md bg-canvas px-2.5 py-1 font-mono text-[11px] text-muted">
                    Analyse : {extractionMode === 'gemini-structured' ? 'Assistant structuré' : 'Règles atelier'}
                  </span>
                )}
              </div>

              <div className="mt-3 flex flex-wrap gap-2">
                {NOTE_PRESETS.map((p) => (
                  <button
                    key={p.id}
                    id={`preset-note-${p.id}`}
                    type="button"
                    onClick={() => handlePresetClick(p)}
                    className="rounded-md border border-hairline bg-canvas px-2.5 py-1 text-xs font-medium text-ink transition hover:border-brand/60 hover:bg-brand-soft/60"
                  >
                    {p.label}{' '}
                    <span className="text-[11px] text-muted">· {p.tag}</span>
                  </button>
                ))}
              </div>

              <textarea
                id="predevis-notes-input"
                rows={4}
                value={rawNotes}
                onChange={(e) => setRawNotes(e.target.value)}
                placeholder="Ex : visite Gaudin, maison 1978, baie 240 alu RAL 7016, 1 fenêtre PVC 2v, dépose totale..."
                className="mt-3 w-full rounded-lg border border-hairline bg-canvas px-3.5 py-2.5 text-sm text-ink placeholder:text-muted/70 focus:border-brand focus:bg-white focus:outline-none"
              />

              <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                <span className="text-xs text-muted">
                  Les consignes suspectes dans les notes sont neutralisées avant analyse.
                </span>
                <button
                  id="btn-extract-notes"
                  type="button"
                  onClick={() => void handleExtractNotes()}
                  disabled={extracting || !rawNotes.trim()}
                  className="inline-flex items-center gap-2 rounded-lg bg-sidebar px-4 py-2 text-xs font-semibold text-white transition hover:bg-ink disabled:opacity-60"
                >
                  <RefreshCw className={`h-3.5 w-3.5 ${extracting ? 'animate-spin' : ''}`} />
                  <span>{extracting ? 'Analyse...' : 'Analyser le relevé'}</span>
                </button>
              </div>

              {(uncertainties.length > 0 || sanitizedInjections.length > 0) && (
                <div className="mt-3 space-y-2">
                  {sanitizedInjections.length > 0 && (
                    <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">
                      Passage ignoré par le pare-feu de saisie : {sanitizedInjections.join(' · ')}
                    </div>
                  )}
                  {uncertainties.map((u) => (
                    <div
                      key={u}
                      className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900"
                    >
                      Point à préciser : {u}
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* 2. Chantier Context & Constraints */}
            <section className="rounded-xl border border-hairline bg-white p-5">
              <h2 className="font-heading text-base font-bold text-ink">
                2. Contexte chantier &amp; conditions de pose
              </h2>

              <div className="mt-4 grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
                <div className="sm:col-span-2">
                  <label htmlFor="quote-client" className="block text-xs font-semibold text-ink">
                    Client
                  </label>
                  <input
                    id="quote-client"
                    type="text"
                    value={clientName}
                    onChange={(e) => {
                      setBrunoValidated(false)
                      setClientName(e.target.value)
                    }}
                    className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:bg-white focus:outline-none"
                  />
                </div>

                <div>
                  <label htmlFor="quote-city" className="block text-xs font-semibold text-ink">
                    Commune chantier
                  </label>
                  <input
                    id="quote-city"
                    type="text"
                    list="atelier-cities-list"
                    value={city}
                    onChange={(e) => {
                      setBrunoValidated(false)
                      setCity(e.target.value)
                    }}
                    className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:bg-white focus:outline-none"
                  />
                  <datalist id="atelier-cities-list">
                    {KNOWN_CITIES.map((c) => (
                      <option key={c} value={c} />
                    ))}
                  </datalist>
                </div>

                <div>
                  <label htmlFor="quote-age" className="block text-xs font-semibold text-ink">
                    Âge du bâtiment
                  </label>
                  <select
                    id="quote-age"
                    value={buildingAge}
                    onChange={(e) => {
                      setBrunoValidated(false)
                      setBuildingAge(e.target.value as 'over_2y' | 'under_2y' | 'unknown')
                    }}
                    className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:bg-white focus:outline-none"
                  >
                    <option value="over_2y">Logement &gt; 2 ans</option>
                    <option value="under_2y">Neuf (&lt; 2 ans)</option>
                    <option value="unknown">Inconnu (à confirmer)</option>
                  </select>
                </div>
              </div>

              <div className="mt-3.5 grid grid-cols-2 gap-3.5 sm:grid-cols-4">
                <div>
                  <label htmlFor="quote-floor" className="block text-xs font-semibold text-ink">
                    Étage
                  </label>
                  <input
                    id="quote-floor"
                    type="number"
                    min={0}
                    max={20}
                    value={etage}
                    onChange={(e) => {
                      setBrunoValidated(false)
                      setEtage(Math.max(0, Number(e.target.value) || 0))
                    }}
                    className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-1.5 font-mono text-sm text-ink focus:border-brand focus:bg-white focus:outline-none"
                  />
                </div>

                <div>
                  <label htmlFor="quote-installers" className="block text-xs font-semibold text-ink">
                    Poseurs
                  </label>
                  <input
                    id="quote-installers"
                    type="number"
                    min={1}
                    max={6}
                    value={nbPoseurs}
                    onChange={(e) => {
                      setBrunoValidated(false)
                      setNbPoseurs(Math.max(1, Number(e.target.value) || 1))
                    }}
                    className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-1.5 font-mono text-sm text-ink focus:border-brand focus:bg-white focus:outline-none"
                  />
                </div>
              </div>

              <div className="mt-4 flex flex-wrap gap-2.5">
                <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-xs font-medium text-ink">
                  <input
                    id="chk-depose-totale"
                    type="checkbox"
                    checked={deposeTotale}
                    onChange={(e) => {
                      setBrunoValidated(false)
                      setDeposeTotale(e.target.checked)
                    }}
                    className="h-3.5 w-3.5 accent-brand"
                  />
                  <span>Dépose totale (+25 % pose)</span>
                </label>

                <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-xs font-medium text-ink">
                  <input
                    id="chk-sans-ascenseur"
                    type="checkbox"
                    checked={sansAscenseur}
                    onChange={(e) => {
                      setBrunoValidated(false)
                      setSansAscenseur(e.target.checked)
                    }}
                    className="h-3.5 w-3.5 accent-brand"
                  />
                  <span>Sans ascenseur (≥ 2e ét. +15 %)</span>
                </label>

                <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-xs font-medium text-ink">
                  <input
                    id="chk-hyper-centre"
                    type="checkbox"
                    checked={hyperCentre}
                    onChange={(e) => {
                      setBrunoValidated(false)
                      setHyperCentre(e.target.checked)
                    }}
                    className="h-3.5 w-3.5 accent-brand"
                  />
                  <span>Hyper-centre (+10 %)</span>
                </label>

                <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-hairline bg-canvas px-3 py-1.5 text-xs font-medium text-ink">
                  <input
                    id="chk-local-pro"
                    type="checkbox"
                    checked={isCommercialLocal}
                    onChange={(e) => {
                      setBrunoValidated(false)
                      setIsCommercialLocal(e.target.checked)
                    }}
                    className="h-3.5 w-3.5 accent-brand"
                  />
                  <span>Tout local pro (TVA 20 %)</span>
                </label>
              </div>
            </section>

            {/* 3. Multi-supplier / Multi-TVA Lines Table */}
            <section className="rounded-xl border border-hairline bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-heading text-base font-bold text-ink">
                    3. Ouvrages multi-fournisseurs &amp; TVA par ligne
                  </h2>
                  <p className="text-xs text-muted">
                    Chaque ligne applique son propre seuil RGE ou son contexte local pro
                  </p>
                </div>
                <button
                  id="btn-add-quote-line"
                  type="button"
                  onClick={addLine}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-hairline bg-white px-3 py-1.5 text-xs font-semibold text-ink transition hover:border-brand hover:text-brand"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Ajouter un ouvrage</span>
                </button>
              </div>

              <div className="mt-4 space-y-3">
                {lines.map((line, index) => {
                  const computed = calcResult?.lines[index]
                  const isCustom = !line.ref_product
                  return (
                    <div
                      key={line.uid}
                      className="rounded-lg border border-hairline bg-canvas p-3.5"
                    >
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
                        <div className="sm:col-span-5">
                          <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted">
                            Référence catalogue
                          </label>
                          <select
                            value={line.ref_product ?? '__CUSTOM__'}
                            onChange={(e) => handleProductChange(line.uid, e.target.value)}
                            className="mt-1 w-full rounded-md border border-hairline bg-white px-2.5 py-1.5 text-xs text-ink focus:border-brand focus:outline-none"
                          >
                            {products.map((p) => (
                              <option key={p.id} value={p.id}>
                                {p.id} — {p.supplier} · {p.sale_price_ht.toLocaleString('fr-FR')} €
                              </option>
                            ))}
                            <option value="__CUSTOM__">Sur-mesure / Hors catalogue (à métrer)</option>
                          </select>
                        </div>

                        <div className="sm:col-span-3">
                          <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted">
                            Désignation
                          </label>
                          <input
                            type="text"
                            value={line.designation}
                            onChange={(e) => {
                              setBrunoValidated(false)
                              const val = e.target.value
                              setLines((prev) =>
                                prev.map((l) => (l.uid === line.uid ? { ...l, designation: val } : l)),
                              )
                            }}
                            className="mt-1 w-full rounded-md border border-hairline bg-white px-2.5 py-1.5 text-xs text-ink focus:border-brand focus:outline-none"
                          />
                        </div>

                        <div className="flex gap-2 sm:col-span-4">
                          <div className="min-w-0 flex-1">
                            <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted">
                              Cotes
                            </label>
                            <input
                              type="text"
                              value={line.dimensions}
                              onChange={(e) => {
                                setBrunoValidated(false)
                                const val = e.target.value
                                setLines((prev) =>
                                  prev.map((l) => (l.uid === line.uid ? { ...l, dimensions: val } : l)),
                                )
                              }}
                              className="mt-1 w-full rounded-md border border-hairline bg-white px-2 py-1.5 text-xs text-ink focus:border-brand focus:outline-none"
                            />
                          </div>
                          <div className="w-16 shrink-0">
                            <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted">
                              Qté
                            </label>
                            <input
                              type="number"
                              min={1}
                              value={line.quantity}
                              onChange={(e) => {
                                setBrunoValidated(false)
                                const q = Math.max(1, Number(e.target.value) || 1)
                                setLines((prev) =>
                                  prev.map((l) => (l.uid === line.uid ? { ...l, quantity: q } : l)),
                                )
                              }}
                              className="mt-1 w-full rounded-md border border-hairline bg-white px-2 py-1.5 text-center font-mono text-xs text-ink focus:border-brand focus:outline-none"
                            />
                          </div>
                        </div>
                      </div>

                      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-hairline/80 pt-2.5 text-xs">
                        <div className="flex flex-wrap items-center gap-3">
                          <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-ink">
                            <input
                              type="checkbox"
                              checked={line.is_commercial_local}
                              onChange={(e) => {
                                setBrunoValidated(false)
                                const checked = e.target.checked
                                setLines((prev) =>
                                  prev.map((l) =>
                                    l.uid === line.uid ? { ...l, is_commercial_local: checked } : l,
                                  ),
                                )
                              }}
                              className="h-3.5 w-3.5 accent-brand"
                            />
                            <span>Local pro (20 %)</span>
                          </label>

                          {isCustom ? (
                            <span className="rounded-md border border-red-200 bg-red-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-red-700">
                              Cote à métrer · prix Bruno requis
                            </span>
                          ) : computed ? (
                            <span
                              className={`rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold ${
                                computed.tva_rate === 5.5
                                  ? 'bg-emerald-50 text-emerald-700'
                                  : computed.tva_rate === 10
                                    ? 'bg-amber-50 text-amber-800'
                                    : 'bg-stone-200/80 text-ink'
                              }`}
                            >
                              TVA {computed.tva_rate.toFixed(1).replace('.', ',')} % · {computed.rule_code}
                            </span>
                          ) : null}
                        </div>

                        <div className="flex items-center gap-3">
                          {computed && !isCustom && (
                            <span className="font-mono text-xs text-muted tabular-nums">
                              Fourn.{' '}
                              <strong className="text-ink">{fmtEur(computed.line_sale_ht)}</strong> · Pose{' '}
                              <strong className="text-ink">{fmtEur(computed.labor_ht)}</strong>
                            </span>
                          )}
                          <button
                            type="button"
                            aria-label="Supprimer la ligne"
                            onClick={() => removeLine(line.uid)}
                            disabled={lines.length <= 1}
                            className="rounded p-1 text-muted transition hover:bg-white hover:text-red-700 disabled:opacity-40"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            </section>
          </div>

          {/* Right 5 columns: Deterministic Summary / Client Preview / Rules */}
          <aside className="lg:col-span-5">
            <div className="sticky top-6 rounded-xl border border-hairline bg-white p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline pb-3 print:hidden">
                <div className="inline-flex rounded-lg border border-hairline bg-canvas p-0.5">
                  <button
                    id="btn-predevis-summary"
                    type="button"
                    onClick={() => setRightTab('summary')}
                    className={`rounded-md px-2.5 py-1 text-xs font-semibold transition ${
                      rightTab === 'summary' ? 'bg-white text-ink shadow-sm' : 'text-muted'
                    }`}
                  >
                    Synthèse
                  </button>
                  <button
                    id="btn-predevis-preview"
                    type="button"
                    onClick={() => setRightTab('preview')}
                    className={`rounded-md px-2.5 py-1 text-xs font-semibold transition ${
                      rightTab === 'preview' ? 'bg-white text-ink shadow-sm' : 'text-muted'
                    }`}
                  >
                    Aperçu client
                  </button>
                  <button
                    id="btn-predevis-rules"
                    type="button"
                    onClick={() => setRightTab('rules')}
                    className={`rounded-md px-2.5 py-1 text-xs font-semibold transition ${
                      rightTab === 'rules' ? 'bg-white text-ink shadow-sm' : 'text-muted'
                    }`}
                  >
                    Règles TVA
                  </button>
                </div>

                <button
                  id="btn-recalculate-predevis"
                  type="button"
                  onClick={() => void runCalculation()}
                  disabled={calculating}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-brand"
                >
                  <RefreshCw className={`h-3 w-3 ${calculating ? 'animate-spin' : ''}`} />
                  <span>{calculating ? 'Calcul...' : 'Recalculer'}</span>
                </button>
              </div>

              {!calcResult ? (
                <p className="py-8 text-center text-sm text-muted">
                  Ajoutez au moins un ouvrage pour lancer le chiffrage.
                </p>
              ) : rightTab === 'summary' ? (
                <div className="mt-4 space-y-4">
                  {/* Blocking alerts */}
                  {calcResult.blocking_alerts.map((msg) => (
                    <div
                      key={msg}
                      className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-xs font-medium text-red-800"
                    >
                      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                      <span>{msg}</span>
                    </div>
                  ))}

                  {/* Non-blocking alerts */}
                  {calcResult.alerts.map((msg) => (
                    <div
                      key={msg}
                      className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-xs font-medium text-amber-900"
                    >
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                      <span>{msg}</span>
                    </div>
                  ))}

                  {/* Breakdown */}
                  <div className="space-y-2 rounded-lg border border-hairline bg-canvas p-4 text-sm">
                    <div className="flex items-center justify-between">
                      <span className="text-muted">Fournitures HT</span>
                      <span className="font-mono font-semibold text-ink tabular-nums">
                        {fmtEur(calcResult.supplies_ht)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-muted">
                        Pose HT
                        {calcResult.labor_surcharge_pct > 0 && (
                          <span className="ml-1.5 rounded bg-amber-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-amber-900">
                            +{calcResult.labor_surcharge_pct} %
                          </span>
                        )}
                      </span>
                      <span className="font-mono font-semibold text-ink tabular-nums">
                        {fmtEur(calcResult.labor_ht)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-muted">
                        Trajet &amp; repas
                        {calcResult.travel_minutes !== null && (
                          <span className="ml-1.5 font-mono text-[11px] text-muted">
                            ({calcResult.travel_minutes} min)
                          </span>
                        )}
                      </span>
                      <span className="font-mono font-semibold text-ink tabular-nums">
                        {calcResult.travel_fee_ht + calcResult.meals_ht > 0
                          ? fmtEur(calcResult.travel_fee_ht + calcResult.meals_ht)
                          : 'Offert (≤ 45 min)'}
                      </span>
                    </div>

                    <div className="border-t border-hairline pt-2.5">
                      <div className="flex items-center justify-between font-semibold text-ink">
                        <span>Total HT</span>
                        <span className="font-mono tabular-nums">{fmtEur(calcResult.total_ht)}</span>
                      </div>
                    </div>

                    {/* Multi-TVA Buckets */}
                    <div className="space-y-1.5 border-t border-hairline pt-2.5 text-xs">
                      <p className="font-semibold uppercase tracking-wide text-muted">
                        Ventilation Multi-TVA
                      </p>
                      {calcResult.tva_buckets.map((b) => (
                        <div key={b.tva_rate} className="flex items-center justify-between">
                          <span className="text-muted">
                            TVA {b.tva_rate.toFixed(1).replace('.', ',')} % sur {fmtEur(b.base_ht)}
                          </span>
                          <span className="font-mono font-medium text-ink tabular-nums">
                            {fmtEur(b.tva_amount)}
                          </span>
                        </div>
                      ))}
                    </div>

                    <div className="border-t border-hairline pt-2.5">
                      <div className="flex items-baseline justify-between">
                        <span className="font-heading text-base font-bold text-ink">Total TTC</span>
                        <span
                          id="predevis-total-ttc"
                          className="font-mono text-xl font-bold text-brand tabular-nums"
                        >
                          {fmtEur(calcResult.total_ttc)}
                        </span>
                      </div>
                      <div className="mt-1 flex items-center justify-between text-xs text-muted">
                        <span>Acompte 30 % à la commande</span>
                        <span className="font-mono font-semibold text-ink tabular-nums">
                          {fmtEur(calcResult.acompte_30_ttc)}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Margin Guard */}
                  <div className="rounded-lg border border-hairline bg-white p-3.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-ink">Marge brute estimée</span>
                      <span
                        className={`font-mono font-bold tabular-nums ${
                          calcResult.gross_margin_pct >= 38
                            ? 'text-emerald-700'
                            : calcResult.gross_margin_pct >= 32
                              ? 'text-amber-700'
                              : 'text-red-700'
                        }`}
                      >
                        {fmtEur(calcResult.gross_margin_eur)} · {calcResult.gross_margin_pct.toFixed(1).replace('.', ',')} %
                      </span>
                    </div>
                    <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-canvas">
                      <div
                        className={`h-full rounded-full ${
                          calcResult.gross_margin_pct >= 38
                            ? 'bg-emerald-500'
                            : calcResult.gross_margin_pct >= 32
                              ? 'bg-amber-500'
                              : 'bg-red-500'
                        }`}
                        style={{ width: `${Math.min(100, Math.max(4, calcResult.gross_margin_pct))}%` }}
                      />
                    </div>
                    <p className="mt-1.5 text-[11px] text-muted">
                      Objectif atelier 38,0 % · accords fournisseurs actifs déduits
                    </p>
                  </div>

                  {/* Human validation guard */}
                  <div className="rounded-lg border border-hairline bg-canvas p-3.5">
                    <label className="flex cursor-pointer items-start gap-2.5 text-xs text-ink">
                      <input
                        id="chk-bruno-validation"
                        type="checkbox"
                        checked={brunoValidated}
                        onChange={(e) => setBrunoValidated(e.target.checked)}
                        className="mt-0.5 h-4 w-4 accent-brand"
                      />
                      <span>
                        <strong className="block font-semibold">
                          Validation humaine requise (Bruno)
                        </strong>
                        <span className="text-muted">
                          Je confirme les cotes, l&apos;âge du bâtiment et les conditions avant envoi client.
                        </span>
                      </span>
                    </label>

                    <div className="mt-3 flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={!brunoValidated || calcResult.blocking_alerts.length > 0}
                        onClick={() => {
                          setRightTab('preview')
                          setTimeout(() => window.print(), 80)
                        }}
                        className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg bg-brand px-3 py-2 text-xs font-semibold text-white transition hover:bg-brand-hover disabled:cursor-not-allowed disabled:opacity-45"
                      >
                        <Printer className="h-3.5 w-3.5" />
                        <span>Imprimer / PDF</span>
                      </button>

                      <button
                        id="btn-sync-airtable-quote"
                        type="button"
                        disabled={syncingAirtable}
                        onClick={() => void handleSyncAirtable()}
                        className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-hairline bg-white px-3 py-2 text-xs font-semibold text-ink hover:border-brand disabled:opacity-60"
                      >
                        <Database className="h-3.5 w-3.5 text-brand" />
                        <span>{syncingAirtable ? 'Envoi...' : 'Airtable'}</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => void handleCopySummary()}
                        className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-hairline bg-white px-3 py-2 text-xs font-semibold text-ink hover:border-brand"
                      >
                        <Copy className="h-3.5 w-3.5" />
                        <span>{copiedSummary ? 'Copié' : 'Copier'}</span>
                      </button>
                    </div>

                    {airtableRes && (
                      <div
                        className={`mt-3 rounded-lg border p-3 text-xs ${
                          airtableRes.synced
                            ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                            : 'border-hairline bg-white text-ink'
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold">{airtableRes.message}</span>
                          <div className="flex items-center gap-2">
                            {airtableRes.airtable_url && (
                              <a
                                href={airtableRes.airtable_url}
                                target="_blank"
                                rel="noreferrer"
                                className="inline-flex items-center gap-1 font-semibold text-brand hover:underline"
                              >
                                <span>Airtable</span>
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            )}
                            {!airtableRes.synced && onNavigate && (
                              <button
                                type="button"
                                onClick={() => onNavigate('settings')}
                                className="font-semibold text-brand hover:underline"
                              >
                                Configurer →
                              </button>
                            )}
                          </div>
                        </div>
                        {airtableRes.payload_preview && (
                          <pre className="mt-2 max-h-28 overflow-auto rounded bg-canvas p-2 font-mono text-[10.5px] text-muted">
                            {JSON.stringify(airtableRes.payload_preview, null, 2)}
                          </pre>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              ) : rightTab === 'preview' ? (
                <div className="mt-4 space-y-4">
                  <div className="rounded-lg border border-hairline bg-canvas p-4 text-xs">
                    <div className="flex items-start justify-between border-b border-hairline pb-3">
                      <div>
                        <p className="font-heading text-sm font-bold text-ink">LES ATELIERS MICHEL</p>
                        <p className="text-muted">Menuiserie RGE Qualibat · Le Lion-d&apos;Angers (49)</p>
                      </div>
                      <span className="rounded bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-ink">
                        PRÉ-DEVIS
                      </span>
                    </div>

                    <div className="mt-3 flex justify-between text-xs">
                      <div>
                        <p className="text-muted">Client</p>
                        <p className="font-semibold text-ink">{calcResult.client_name}</p>
                        <p className="text-muted">{calcResult.city}</p>
                      </div>
                      <div className="text-right">
                        <p className="text-muted">Statut validation</p>
                        <p className="inline-flex items-center gap-1 font-semibold text-ink">
                          <ClipboardCheck className="h-3.5 w-3.5 text-brand" />
                          {brunoValidated ? 'Validé par Bruno' : 'Brouillon à valider'}
                        </p>
                      </div>
                    </div>

                    <table className="mt-4 w-full text-left text-xs">
                      <thead className="border-b border-hairline text-[11px] uppercase text-muted">
                        <tr>
                          <th className="py-1.5">Ouvrage</th>
                          <th className="py-1.5 text-right">Qté</th>
                          <th className="py-1.5 text-right">TVA</th>
                          <th className="py-1.5 text-right">HT</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-hairline">
                        {calcResult.lines.map((ln, idx) => (
                          <tr key={`${ln.designation}-${idx}`}>
                            <td className="py-2 pr-2">
                              <p className="font-medium text-ink">{ln.designation}</p>
                              <p className="text-[11px] text-muted">{ln.dimensions}</p>
                            </td>
                            <td className="py-2 text-right font-mono">{ln.quantity}</td>
                            <td className="py-2 text-right font-mono">
                              {ln.tva_rate.toFixed(1).replace('.', ',')}%
                            </td>
                            <td className="py-2 text-right font-mono font-semibold text-ink">
                              {fmtEur(ln.line_sale_ht + ln.labor_ht)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>

                    <div className="mt-4 space-y-1 border-t border-hairline pt-3 text-right">
                      <p className="text-muted">
                        Total HT : <strong className="font-mono text-ink">{fmtEur(calcResult.total_ht)}</strong>
                      </p>
                      {calcResult.tva_buckets.map((b) => (
                        <p key={b.tva_rate} className="text-muted">
                          TVA {b.tva_rate.toFixed(1).replace('.', ',')} % :{' '}
                          <span className="font-mono text-ink">{fmtEur(b.tva_amount)}</span>
                        </p>
                      ))}
                      <p className="text-sm font-bold text-ink">
                        Total TTC : <span className="font-mono text-brand">{fmtEur(calcResult.total_ttc)}</span>
                      </p>
                      <p className="text-[11px] text-muted">
                        Acompte 30 % à la signature : {fmtEur(calcResult.acompte_30_ttc)}
                      </p>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => window.print()}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-sidebar px-4 py-2 text-xs font-semibold text-white hover:bg-ink print:hidden"
                  >
                    <Printer className="h-3.5 w-3.5" />
                    <span>Imprimer ou enregistrer en PDF</span>
                  </button>
                </div>
              ) : (
                /* Rules tab */
                <div className="mt-4 space-y-3 text-xs">
                  <div className="flex items-center gap-2 text-emerald-700">
                    <ShieldCheck className="h-4 w-4" />
                    <span className="font-semibold">
                      Chaîne de preuves déterministes appliquées au chiffrage
                    </span>
                  </div>
                  <div className="space-y-2">
                    {calcResult.graph_proofs.map((proof) => (
                      <div
                        key={proof}
                        className="rounded-lg border border-hairline bg-canvas p-2.5 font-mono text-[11px] leading-relaxed text-ink"
                      >
                        {proof}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </aside>
        </div>
      ) : (
        /* Tab 2: Dossiers devis */
        <section className="overflow-hidden rounded-xl border border-hairline bg-white">
          <div className="flex flex-col gap-3 border-b border-hairline px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-brand" />
              <h2 className="font-heading text-base font-bold text-ink">
                Dossiers devis ({filteredQuotes.length})
              </h2>
              <span className="font-mono text-xs text-muted">
                · {filteredTotalHt.toLocaleString('fr-FR', { maximumFractionDigits: 0 })} € HT
              </span>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-muted" />
                <input
                  id="search-quotes-input"
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Rechercher client, n°, ville..."
                  className="w-56 rounded-lg border border-hairline bg-canvas py-1.5 pl-8 pr-3 text-xs text-ink placeholder:text-muted/80 focus:border-brand focus:bg-white focus:outline-none"
                />
              </div>
              <button
                type="button"
                onClick={() => setView('atelier')}
                className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-hover"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>Nouveau pré-devis</span>
              </button>
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5 border-b border-hairline bg-canvas/50 px-5 py-2.5">
            {statuses.map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  statusFilter === st
                    ? 'bg-sidebar text-white'
                    : 'bg-white text-muted hover:text-ink'
                }`}
              >
                {st === 'Tous' ? 'Tous' : STATUS_LABELS[st] ?? st}
              </button>
            ))}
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
                {filteredQuotes.map((q) => (
                  <tr key={q.id} className="hover:bg-canvas/60">
                    <td className="whitespace-nowrap px-5 py-3.5 font-mono text-xs font-semibold text-ink">
                      {q.quote_number}
                      <span className="block font-sans text-[11px] font-normal text-muted">
                        {q.quote_date}
                      </span>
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
                      {q.tva_rate === null
                        ? 'À vérifier'
                        : `${q.tva_rate.toFixed(1).replace('.', ',')} %`}
                    </td>
                    <td className="whitespace-nowrap px-5 py-3.5 text-right font-mono text-xs font-semibold text-ink">
                      {q.gross_margin_pct === null
                        ? '—'
                        : q.gross_margin_pct.toFixed(1).replace('.', ',') + ' %'}
                    </td>
                    <td className="whitespace-nowrap px-5 py-3.5">
                      <span
                        className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-semibold ${
                          STATUS_BADGE[q.status] ?? 'bg-stone-100 text-stone-700 border-stone-200'
                        }`}
                      >
                        {q.status === 'signe' && <CheckCircle2 className="h-3 w-3" />}
                        {STATUS_LABELS[q.status] ?? q.status}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  )
}
