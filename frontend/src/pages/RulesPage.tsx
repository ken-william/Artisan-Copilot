import { useEffect, useState } from 'react'
import {
  CheckCircle2,
  Code2,
  Copy,
  Eye,
  Pencil,
  Plus,
  RefreshCw,
  Save,
  ShieldCheck,
  SlidersHorizontal,
  XCircle,
} from 'lucide-react'
import {
  resolveRule,
  saveOkfAgreement,
  saveOkfProduct,
  saveOkfRule,
} from '../lib/api'
import type {
  OkfAgreement,
  OkfProduct,
  OkfRule,
  RuleResolution,
  SupplierAgreementStatus,
} from '../data/okfSnapshot'

interface RulesPageProps {
  products: OkfProduct[]
  rules: OkfRule[]
  agreements: OkfAgreement[]
  cypher: string
  onOkfUpdated?: (next: {
    products: OkfProduct[]
    rules: OkfRule[]
    agreements: OkfAgreement[]
  }) => void | Promise<void>
}

type RulesTabMode = 'simple' | 'editor' | 'expert'
type EditorSection = 'rules' | 'agreements' | 'products'

const PRODUCT_CATEGORIES = [
  'Fenêtres Alu',
  'Fenêtres PVC',
  'Fenêtres Bois',
  'Baies Vitrées',
  "Portes d'entrée",
  'Volets Roulants',
  'Agencement sur mesure',
]

function emptyRule(): OkfRule {
  return {
    id: 'RGE-NOUVELLE-01',
    category_rule: 'Nouvelle règle métier',
    trigger_condition: 'Condition à définir',
    threshold_text: '<= 1.40 W/m²K',
    tva_rate: 5.5,
    labor_surcharge_pct: 0,
    mandatory_mention: 'Travaux menuiserie performante — Qualification RGE Qualibat 3511',
    regulatory_source: 'CGI / Arrêté en vigueur',
    okf_file: '',
    kind: 'eligibility',
    perf_kind: 'Uw',
    perf_op: '<=',
    perf_threshold: 1.4,
    applies_to: ['Fenêtres Alu'],
    min_building_age_years: 2,
    trigger: '',
    min_floor: null,
  }
}

function emptyAgreement(): OkfAgreement {
  return {
    id: 'nouvel_accord',
    supplier: 'Nouveau Fournisseur',
    active: true,
    discount_pct: 5.0,
    end_date: '2027-12-31',
    note: 'Accord-cadre annuel négocié atelier',
    okf_file: '',
  }
}

function emptyProduct(): OkfProduct {
  return {
    id: 'REF-NOUVEAU-01',
    category: 'Fenêtres Alu',
    supplier: 'K-Line',
    designation: 'Nouvelle menuiserie catalogue',
    standard_dimensions: '125 x 120 cm',
    purchase_price_ht: 450,
    margin_coeff: 1.6,
    sale_price_ht: 720,
    install_hours: 3.0,
    hourly_rate_ht: 55.0,
    uw_or_delta_r: 1.3,
    catalog_source: 'Tarif atelier mis à jour',
    okf_file: '',
  }
}

export function RulesPage({
  products,
  rules,
  agreements,
  cypher,
  onOkfUpdated,
}: RulesPageProps) {
  const [tabMode, setTabMode] = useState<RulesTabMode>('simple')
  const [editorSection, setEditorSection] = useState<EditorSection>('rules')

  // Live Simulator state
  const [selectedProductId, setSelectedProductId] = useState(products[0]?.id ?? 'KL-BAIE-ALU-02')
  const [over2Years, setOver2Years] = useState(true)
  const [commercialLocal, setCommercialLocal] = useState(false)
  const [resolution, setResolution] = useState<{
    rge_tva: RuleResolution
    agreement: SupplierAgreementStatus | null
  } | null>(null)
  const [copiedCypher, setCopiedCypher] = useState(false)

  // Editor state
  const [ruleForm, setRuleForm] = useState<OkfRule>(() => rules[0] ?? emptyRule())
  const [isNewRule, setIsNewRule] = useState(false)

  const [agreementForm, setAgreementForm] = useState<OkfAgreement>(
    () => agreements[0] ?? emptyAgreement(),
  )
  const [isNewAgreement, setIsNewAgreement] = useState(false)

  const [productForm, setProductForm] = useState<OkfProduct>(() => products[0] ?? emptyProduct())
  const [isNewProduct, setIsNewProduct] = useState(false)

  const [saving, setSaving] = useState(false)
  const [feedback, setFeedback] = useState<{ ok: boolean; text: string } | null>(null)

  useEffect(() => {
    let cancelled = false
    if (!selectedProductId) return
    void resolveRule(selectedProductId, over2Years, commercialLocal).then((res) => {
      if (!cancelled) setResolution({ rge_tva: res.rge_tva, agreement: res.agreement })
    })
    return () => {
      cancelled = true
    }
  }, [selectedProductId, over2Years, commercialLocal, rules, agreements, products])

  useEffect(() => {
    if (!isNewRule && rules.length > 0 && !rules.some((r) => r.id === ruleForm.id)) {
      setRuleForm(rules[0])
    }
  }, [rules, isNewRule, ruleForm.id])

  useEffect(() => {
    if (!isNewAgreement && agreements.length > 0 && !agreements.some((a) => a.id === agreementForm.id)) {
      setAgreementForm(agreements[0])
    }
  }, [agreements, isNewAgreement, agreementForm.id])

  useEffect(() => {
    if (!isNewProduct && products.length > 0 && !products.some((p) => p.id === productForm.id)) {
      setProductForm(products[0])
    }
  }, [products, isNewProduct, productForm.id])

  async function handleCopyCypher() {
    try {
      await navigator.clipboard.writeText(cypher)
      setCopiedCypher(true)
      setTimeout(() => setCopiedCypher(false), 1800)
    } catch {
      // clipboard unavailable
    }
  }

  function openRuleInEditor(rule: OkfRule) {
    setRuleForm({ ...rule, applies_to: [...(rule.applies_to ?? [])] })
    setIsNewRule(false)
    setEditorSection('rules')
    setFeedback(null)
    setTabMode('editor')
  }

  function openAgreementInEditor(agr: OkfAgreement) {
    setAgreementForm({ ...agr })
    setIsNewAgreement(false)
    setEditorSection('agreements')
    setFeedback(null)
    setTabMode('editor')
  }

  async function handleSaveRule() {
    setSaving(true)
    setFeedback(null)
    try {
      const res = await saveOkfRule(ruleForm, isNewRule)
      setFeedback({ ok: res.ok, text: res.message })
      if (res.ok && res.okf) {
        setIsNewRule(false)
        await onOkfUpdated?.(res.okf)
      }
    } finally {
      setSaving(false)
    }
  }

  async function handleSaveAgreement() {
    setSaving(true)
    setFeedback(null)
    try {
      const res = await saveOkfAgreement(agreementForm, isNewAgreement)
      setFeedback({ ok: res.ok, text: res.message })
      if (res.ok && res.okf) {
        setIsNewAgreement(false)
        await onOkfUpdated?.(res.okf)
      }
    } finally {
      setSaving(false)
    }
  }

  async function handleSaveProduct() {
    setSaving(true)
    setFeedback(null)
    try {
      const res = await saveOkfProduct(productForm, isNewProduct)
      setFeedback({ ok: res.ok, text: res.message })
      if (res.ok && res.okf) {
        setIsNewProduct(false)
        setSelectedProductId(productForm.id)
        await onOkfUpdated?.(res.okf)
      }
    } finally {
      setSaving(false)
    }
  }

  function toggleCategoryOnRule(cat: string) {
    const current = ruleForm.applies_to ?? []
    const exists = current.includes(cat)
    setRuleForm({
      ...ruleForm,
      applies_to: exists ? current.filter((c) => c !== cat) : [...current, cat],
    })
  }

  return (
    <div className="mx-auto max-w-[1280px] space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-editorial text-[28px] font-semibold leading-tight tracking-tight text-ink">
              Règles métier &amp; gouvernance OKF
            </h1>
            <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" />
              {products.length + rules.length + agreements.length} fiches OKF actives
            </span>
          </div>
          <p className="mt-1 text-sm text-muted">
            Simulateur RGE / TVA, édition graphique sans code et export Neo4j Cypher
          </p>
        </div>

        {/* Toggle Vue Simple vs Éditer vs Mode Expert */}
        <div className="inline-flex flex-wrap rounded-lg border border-hairline bg-white p-1">
          <button
            id="btn-vue-simple"
            type="button"
            onClick={() => setTabMode('simple')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
              tabMode === 'simple' ? 'bg-sidebar text-white' : 'text-muted hover:text-ink'
            }`}
          >
            <Eye className="h-3.5 w-3.5" />
            <span>Vue simple (Métier)</span>
          </button>
          <button
            id="btn-mode-editor"
            type="button"
            onClick={() => {
              setFeedback(null)
              setTabMode('editor')
            }}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
              tabMode === 'editor' ? 'bg-brand text-white' : 'text-muted hover:text-ink'
            }`}
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            <span>Éditer &amp; gouverner</span>
          </button>
          <button
            id="btn-mode-expert"
            type="button"
            onClick={() => setTabMode('expert')}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
              tabMode === 'expert' ? 'bg-sidebar text-white' : 'text-muted hover:text-ink'
            }`}
          >
            <Code2 className="h-3.5 w-3.5" />
            <span>Mode expert (Neo4j / Cypher)</span>
          </button>
        </div>
      </header>

      {/* Interactive RGE / TVA Simulator */}
      <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-5">
          <h2 className="font-heading text-base font-bold text-ink">
            Simulateur d&apos;éligibilité TVA &amp; RGE
          </h2>
          <p className="mt-0.5 text-xs text-muted">
            Testez instantanément une fiche produit OKF selon les critères du chantier
          </p>

          <div className="mt-4 space-y-4">
            <div>
              <label htmlFor="okf-product-select" className="block text-xs font-semibold text-ink">
                Produit catalogue OKF ({products.length} fiches)
              </label>
              <select
                id="okf-product-select"
                value={selectedProductId}
                onChange={(e) => setSelectedProductId(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm text-ink focus:border-brand focus:outline-none"
              >
                {products.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.id} — {p.designation} ({p.supplier})
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-2.5">
              <label className="flex cursor-pointer items-center justify-between rounded-lg border border-hairline p-3">
                <span className="text-sm text-ink">Logement achevé depuis plus de 2 ans</span>
                <input
                  id="chk-over-2y"
                  type="checkbox"
                  checked={over2Years}
                  onChange={(e) => setOver2Years(e.target.checked)}
                  className="h-4 w-4 accent-brand"
                />
              </label>

              <label className="flex cursor-pointer items-center justify-between rounded-lg border border-hairline p-3">
                <span className="text-sm text-ink">Local professionnel / commercial</span>
                <input
                  id="chk-commercial"
                  type="checkbox"
                  checked={commercialLocal}
                  onChange={(e) => setCommercialLocal(e.target.checked)}
                  className="h-4 w-4 accent-brand"
                />
              </label>
            </div>
          </div>
        </div>

        {/* Live Decision Output */}
        <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-base font-bold text-ink">
              Chaîne de décision déterministe
            </h2>
            {resolution && (
              <span
                id="resolved-tva-badge"
                className={`rounded-md px-3 py-1 font-mono text-xs font-semibold ${
                  resolution.rge_tva.tva_rate === 5.5
                    ? 'bg-emerald-50 text-emerald-700'
                    : resolution.rge_tva.tva_rate === 10
                      ? 'bg-amber-50 text-amber-800'
                      : 'bg-stone-100 text-stone-800'
                }`}
              >
                TVA {resolution.rge_tva.tva_rate.toFixed(1).replace('.', ',')} % · {resolution.rge_tva.rule_code}
              </span>
            )}
          </div>

          {resolution && (
            <div className="mt-4 space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="rounded-lg border border-hairline bg-canvas p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">
                    1. Contexte
                  </p>
                  <p className="mt-1 text-sm font-semibold text-ink">
                    {commercialLocal ? 'Local pro' : over2Years ? 'Logement > 2 ans' : 'Logement neuf'}
                  </p>
                </div>
                <div className="rounded-lg border border-hairline bg-canvas p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">
                    2. Critère RGE
                  </p>
                  <p className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-ink">
                    {resolution.rge_tva.eligible_rge ? (
                      <>
                        <ShieldCheck className="h-4 w-4 text-emerald-600" />
                        <span>Éligible ({resolution.rge_tva.rule_code})</span>
                      </>
                    ) : (
                      <>
                        <XCircle className="h-4 w-4 text-amber-600" />
                        <span>Non RGE ({resolution.rge_tva.rule_code})</span>
                      </>
                    )}
                  </p>
                </div>
                <div className="rounded-lg border border-hairline bg-canvas p-3">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">
                    3. Accord fournisseur
                  </p>
                  <p className="mt-1 text-sm font-semibold text-ink">
                    {resolution.agreement ? resolution.agreement.status_label : 'Fabrication / Standard'}
                  </p>
                </div>
              </div>

              {resolution.rge_tva.warnings.map((w) => (
                <div
                  key={w}
                  className="rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2 text-xs font-medium text-amber-900"
                >
                  {w}
                </div>
              ))}

              <div className="rounded-lg border border-hairline bg-canvas p-3.5 text-xs">
                <p className="font-semibold text-ink">Mention légale obligatoire sur le devis :</p>
                <p className="mt-1 text-muted">{resolution.rge_tva.mandatory_mention}</p>
                <p className="mt-2 font-mono text-[11px] text-muted">
                  Source : {resolution.rge_tva.regulatory_source} · {resolution.rge_tva.okf_source}
                </p>
              </div>
            </div>
          )}
        </div>
      </section>

      {tabMode === 'editor' ? (
        /* Mode Édition & Gouvernance Graphique */
        <section className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-hairline bg-well px-4 py-3 text-xs text-ink">
            <p>
              <strong>Gouvernance dynamique :</strong> chaque modification met à jour la fiche OKF dans{' '}
              <code className="font-mono">data/okf/</code> et recharge immédiatement le graphe, le simulateur et le moteur de devis — sans aucune ligne de code à modifier.
            </p>
            <div className="inline-flex rounded-lg border border-hairline bg-white p-0.5">
              <button
                id="subtab-edit-rules"
                type="button"
                onClick={() => {
                  setEditorSection('rules')
                  setFeedback(null)
                }}
                className={`rounded-md px-3 py-1 text-xs font-semibold transition ${
                  editorSection === 'rules' ? 'bg-sidebar text-white' : 'text-muted hover:text-ink'
                }`}
              >
                Règles RGE &amp; TVA ({rules.length})
              </button>
              <button
                id="subtab-edit-agreements"
                type="button"
                onClick={() => {
                  setEditorSection('agreements')
                  setFeedback(null)
                }}
                className={`rounded-md px-3 py-1 text-xs font-semibold transition ${
                  editorSection === 'agreements' ? 'bg-sidebar text-white' : 'text-muted hover:text-ink'
                }`}
              >
                Accords fournisseurs ({agreements.length})
              </button>
              <button
                id="subtab-edit-products"
                type="button"
                onClick={() => {
                  setEditorSection('products')
                  setFeedback(null)
                }}
                className={`rounded-md px-3 py-1 text-xs font-semibold transition ${
                  editorSection === 'products' ? 'bg-sidebar text-white' : 'text-muted hover:text-ink'
                }`}
              >
                Produits catalogue ({products.length})
              </button>
            </div>
          </div>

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

          {editorSection === 'rules' && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="rounded-lg border border-hairline bg-white p-4 lg:col-span-4">
                <div className="flex items-center justify-between">
                  <h3 className="font-heading text-sm font-bold text-ink">Fiches règles</h3>
                  <button
                    id="btn-new-rule"
                    type="button"
                    onClick={() => {
                      setIsNewRule(true)
                      setRuleForm(emptyRule())
                      setFeedback(null)
                    }}
                    className="inline-flex items-center gap-1 rounded-md border border-hairline bg-canvas px-2.5 py-1 text-xs font-semibold text-ink hover:border-brand"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Nouvelle règle</span>
                  </button>
                </div>
                <div className="mt-3 max-h-[480px] space-y-1.5 overflow-y-auto">
                  {rules.map((r) => {
                    const selected = !isNewRule && ruleForm.id === r.id
                    return (
                      <button
                        key={r.id}
                        type="button"
                        onClick={() => {
                          setIsNewRule(false)
                          setRuleForm({ ...r, applies_to: [...(r.applies_to ?? [])] })
                          setFeedback(null)
                        }}
                        className={`flex w-full items-center justify-between rounded-md border px-3 py-2 text-left text-xs transition ${
                          selected
                            ? 'border-brand bg-brand-soft/70 text-ink'
                            : 'border-hairline bg-canvas text-ink hover:bg-white'
                        }`}
                      >
                        <div className="min-w-0 pr-2">
                          <p className="truncate font-semibold">{r.id}</p>
                          <p className="truncate text-[11px] text-muted">{r.category_rule}</p>
                        </div>
                        <span className="shrink-0 font-mono text-[11px] font-semibold">
                          {r.labor_surcharge_pct > 0 ? `+${r.labor_surcharge_pct}%` : `${r.tva_rate}%`}
                        </span>
                      </button>
                    )
                  })}
                </div>
              </div>

              <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-8">
                <div className="flex items-center justify-between border-b border-hairline pb-3">
                  <div>
                    <h3 className="font-heading text-base font-bold text-ink">
                      {isNewRule ? 'Créer une règle OKF' : `Modifier ${ruleForm.id}`}
                    </h3>
                    <p className="font-mono text-[11px] text-muted">
                      {ruleForm.okf_file || 'Nouvelle fiche dans data/okf/rules/'}
                    </p>
                  </div>
                  <button
                    id="btn-save-okf-rule"
                    type="button"
                    disabled={saving}
                    onClick={() => void handleSaveRule()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-hover disabled:opacity-60"
                  >
                    {saving ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                    <span>Enregistrer &amp; recharger le graphe</span>
                  </button>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-semibold text-ink">Code règle</label>
                    <input
                      type="text"
                      value={ruleForm.id}
                      disabled={!isNewRule}
                      onChange={(e) => setRuleForm({ ...ruleForm, id: e.target.value.toUpperCase() })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-xs text-ink disabled:opacity-70"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Type de règle</label>
                    <select
                      value={ruleForm.kind || 'eligibility'}
                      onChange={(e) => setRuleForm({ ...ruleForm, kind: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink"
                    >
                      <option value="eligibility">Éligibilité RGE (seuil thermique)</option>
                      <option value="majoration">Majoration de chantier (pose %)</option>
                      <option value="fallback">Règle intermédiaire (ex. TVA 10 %)</option>
                      <option value="normal_rate">Taux normal (neuf / pro 20 %)</option>
                    </select>
                  </div>

                  <div className="sm:col-span-2">
                    <label className="block text-xs font-semibold text-ink">Libellé métier</label>
                    <input
                      type="text"
                      value={ruleForm.category_rule}
                      onChange={(e) => setRuleForm({ ...ruleForm, category_rule: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm text-ink"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-ink">Taux TVA (%)</label>
                    <input
                      id="input-rule-tva"
                      type="number"
                      step="0.1"
                      value={ruleForm.tva_rate}
                      onChange={(e) => setRuleForm({ ...ruleForm, tva_rate: Number(e.target.value) })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Majoration temps de pose (%)</label>
                    <input
                      type="number"
                      step="0.5"
                      value={ruleForm.labor_surcharge_pct}
                      onChange={(e) =>
                        setRuleForm({ ...ruleForm, labor_surcharge_pct: Number(e.target.value) })
                      }
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-ink">Indicateur &amp; opérateur</label>
                    <div className="mt-1 grid grid-cols-2 gap-2">
                      <select
                        value={ruleForm.perf_kind || ''}
                        onChange={(e) => setRuleForm({ ...ruleForm, perf_kind: e.target.value })}
                        className="rounded-lg border border-hairline bg-canvas px-2.5 py-2 text-xs text-ink"
                      >
                        <option value="">Aucun</option>
                        <option value="Uw">Uw</option>
                        <option value="Ud">Ud</option>
                        <option value="DeltaR">DeltaR</option>
                      </select>
                      <select
                        value={ruleForm.perf_op || ''}
                        onChange={(e) => setRuleForm({ ...ruleForm, perf_op: e.target.value })}
                        className="rounded-lg border border-hairline bg-canvas px-2.5 py-2 font-mono text-xs text-ink"
                      >
                        <option value="">—</option>
                        <option value="<=">&lt;=</option>
                        <option value=">">&gt;</option>
                      </select>
                    </div>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Seuil chiffré (lu par le graphe)</label>
                    <input
                      id="input-rule-threshold"
                      type="number"
                      step="0.01"
                      value={ruleForm.perf_threshold ?? ''}
                      onChange={(e) =>
                        setRuleForm({
                          ...ruleForm,
                          perf_threshold: e.target.value === '' ? null : Number(e.target.value),
                        })
                      }
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>

                  <div className="sm:col-span-2">
                    <label className="block text-xs font-semibold text-ink">Catégories concernées</label>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {PRODUCT_CATEGORIES.map((cat) => {
                        const active = (ruleForm.applies_to ?? []).includes(cat)
                        return (
                          <button
                            key={cat}
                            type="button"
                            onClick={() => toggleCategoryOnRule(cat)}
                            className={`rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                              active
                                ? 'border-brand bg-brand-soft text-brand'
                                : 'border-hairline bg-canvas text-muted hover:text-ink'
                            }`}
                          >
                            {cat}
                          </button>
                        )
                      })}
                    </div>
                  </div>

                  <div className="sm:col-span-2">
                    <label className="block text-xs font-semibold text-ink">Condition d&apos;application</label>
                    <input
                      type="text"
                      value={ruleForm.trigger_condition}
                      onChange={(e) => setRuleForm({ ...ruleForm, trigger_condition: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink"
                    />
                  </div>

                  <div className="sm:col-span-2">
                    <label className="block text-xs font-semibold text-ink">Mention légale obligatoire sur le devis</label>
                    <input
                      type="text"
                      value={ruleForm.mandatory_mention}
                      onChange={(e) => setRuleForm({ ...ruleForm, mandatory_mention: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink"
                    />
                  </div>

                  <div className="sm:col-span-2">
                    <label className="block text-xs font-semibold text-ink">Source réglementaire</label>
                    <input
                      type="text"
                      value={ruleForm.regulatory_source}
                      onChange={(e) => setRuleForm({ ...ruleForm, regulatory_source: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink"
                    />
                  </div>
                </div>
              </div>
            </div>
          )}

          {editorSection === 'agreements' && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="rounded-lg border border-hairline bg-white p-4 lg:col-span-4">
                <div className="flex items-center justify-between">
                  <h3 className="font-heading text-sm font-bold text-ink">Accords fournisseurs</h3>
                  <button
                    id="btn-new-agreement"
                    type="button"
                    onClick={() => {
                      setIsNewAgreement(true)
                      setAgreementForm(emptyAgreement())
                      setFeedback(null)
                    }}
                    className="inline-flex items-center gap-1 rounded-md border border-hairline bg-canvas px-2.5 py-1 text-xs font-semibold text-ink hover:border-brand"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Nouvel accord</span>
                  </button>
                </div>
                <div className="mt-3 space-y-2">
                  {agreements.map((a) => {
                    const selected = !isNewAgreement && agreementForm.id === a.id
                    return (
                      <button
                        key={a.id}
                        type="button"
                        onClick={() => {
                          setIsNewAgreement(false)
                          setAgreementForm({ ...a })
                          setFeedback(null)
                        }}
                        className={`flex w-full items-center justify-between rounded-md border px-3 py-2.5 text-left text-xs transition ${
                          selected
                            ? 'border-brand bg-brand-soft/70 text-ink'
                            : 'border-hairline bg-canvas text-ink hover:bg-white'
                        }`}
                      >
                        <div>
                          <p className="font-semibold">{a.supplier}</p>
                          <p className="text-[11px] text-muted">Fin : {a.end_date}</p>
                        </div>
                        <span
                          className={`rounded px-2 py-0.5 font-mono text-[11px] font-semibold ${
                            a.active ? 'bg-emerald-50 text-emerald-700' : 'bg-red-100 text-red-700'
                          }`}
                        >
                          {a.active ? `-${a.discount_pct}%` : 'Expiré'}
                        </span>
                      </button>
                    )
                  })}
                </div>
              </div>

              <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-8">
                <div className="flex items-center justify-between border-b border-hairline pb-3">
                  <div>
                    <h3 className="font-heading text-base font-bold text-ink">
                      {isNewAgreement ? 'Ajouter un accord-cadre' : `Accord ${agreementForm.supplier}`}
                    </h3>
                    <p className="font-mono text-[11px] text-muted">
                      {agreementForm.okf_file || 'Nouvelle fiche dans data/okf/agreements/'}
                    </p>
                  </div>
                  <button
                    id="btn-save-okf-agreement"
                    type="button"
                    disabled={saving}
                    onClick={() => void handleSaveAgreement()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-hover disabled:opacity-60"
                  >
                    {saving ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                    <span>Enregistrer l&apos;accord</span>
                  </button>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-semibold text-ink">Fournisseur</label>
                    <input
                      type="text"
                      value={agreementForm.supplier}
                      onChange={(e) => setAgreementForm({ ...agreementForm, supplier: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm text-ink"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Identifiant fichier</label>
                    <input
                      type="text"
                      value={agreementForm.id}
                      disabled={!isNewAgreement}
                      onChange={(e) => setAgreementForm({ ...agreementForm, id: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-xs text-ink disabled:opacity-70"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-ink">Remise négociée (%)</label>
                    <input
                      type="number"
                      step="0.5"
                      value={agreementForm.discount_pct}
                      onChange={(e) =>
                        setAgreementForm({ ...agreementForm, discount_pct: Number(e.target.value) })
                      }
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Date de fin (AAAA-MM-JJ)</label>
                    <input
                      type="text"
                      value={agreementForm.end_date}
                      onChange={(e) => setAgreementForm({ ...agreementForm, end_date: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>

                  <div className="sm:col-span-2">
                    <label className="flex cursor-pointer items-center gap-2.5 rounded-lg border border-hairline bg-canvas px-3.5 py-2.5 text-sm font-medium text-ink">
                      <input
                        id="chk-agreement-active"
                        type="checkbox"
                        checked={agreementForm.active}
                        onChange={(e) =>
                          setAgreementForm({ ...agreementForm, active: e.target.checked })
                        }
                        className="h-4 w-4 accent-brand"
                      />
                      <span>Accord actif (appliquer la remise dans le calcul de marge des pré-devis)</span>
                    </label>
                  </div>

                  <div className="sm:col-span-2">
                    <label className="block text-xs font-semibold text-ink">Note / conditions</label>
                    <input
                      type="text"
                      value={agreementForm.note}
                      onChange={(e) => setAgreementForm({ ...agreementForm, note: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink"
                    />
                  </div>
                </div>
              </div>
            </div>
          )}

          {editorSection === 'products' && (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              <div className="rounded-lg border border-hairline bg-white p-4 lg:col-span-4">
                <div className="flex items-center justify-between">
                  <h3 className="font-heading text-sm font-bold text-ink">Catalogue produits</h3>
                  <button
                    id="btn-new-product"
                    type="button"
                    onClick={() => {
                      setIsNewProduct(true)
                      setProductForm(emptyProduct())
                      setFeedback(null)
                    }}
                    className="inline-flex items-center gap-1 rounded-md border border-hairline bg-canvas px-2.5 py-1 text-xs font-semibold text-ink hover:border-brand"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Nouveau produit</span>
                  </button>
                </div>
                <div className="mt-3 max-h-[480px] space-y-1.5 overflow-y-auto">
                  {products.map((p) => {
                    const selected = !isNewProduct && productForm.id === p.id
                    return (
                      <button
                        key={p.id}
                        type="button"
                        onClick={() => {
                          setIsNewProduct(false)
                          setProductForm({ ...p })
                          setFeedback(null)
                        }}
                        className={`flex w-full items-center justify-between rounded-md border px-3 py-2 text-left text-xs transition ${
                          selected
                            ? 'border-brand bg-brand-soft/70 text-ink'
                            : 'border-hairline bg-canvas text-ink hover:bg-white'
                        }`}
                      >
                        <div className="min-w-0 pr-2">
                          <p className="truncate font-mono font-semibold">{p.id}</p>
                          <p className="truncate text-[11px] text-muted">{p.designation}</p>
                        </div>
                        <span className="shrink-0 font-mono text-[11px] font-semibold">
                          {p.sale_price_ht.toLocaleString('fr-FR')} €
                        </span>
                      </button>
                    )
                  })}
                </div>
              </div>

              <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-8">
                <div className="flex items-center justify-between border-b border-hairline pb-3">
                  <div>
                    <h3 className="font-heading text-base font-bold text-ink">
                      {isNewProduct ? 'Ajouter une menuiserie OKF' : `Modifier ${productForm.id}`}
                    </h3>
                    <p className="font-mono text-[11px] text-muted">
                      {productForm.okf_file || 'Nouvelle fiche dans data/okf/products/'}
                    </p>
                  </div>
                  <button
                    id="btn-save-okf-product"
                    type="button"
                    disabled={saving}
                    onClick={() => void handleSaveProduct()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-brand px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-hover disabled:opacity-60"
                  >
                    {saving ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                    <span>Enregistrer le produit</span>
                  </button>
                </div>

                <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
                  <div>
                    <label className="block text-xs font-semibold text-ink">Référence</label>
                    <input
                      type="text"
                      value={productForm.id}
                      disabled={!isNewProduct}
                      onChange={(e) => setProductForm({ ...productForm, id: e.target.value.toUpperCase() })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-xs text-ink disabled:opacity-70"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Catégorie</label>
                    <select
                      value={productForm.category}
                      onChange={(e) => setProductForm({ ...productForm, category: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink"
                    >
                      {PRODUCT_CATEGORIES.map((c) => (
                        <option key={c} value={c}>
                          {c}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Fournisseur</label>
                    <input
                      type="text"
                      value={productForm.supplier}
                      onChange={(e) => setProductForm({ ...productForm, supplier: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink"
                    />
                  </div>

                  <div className="sm:col-span-2">
                    <label className="block text-xs font-semibold text-ink">Désignation</label>
                    <input
                      type="text"
                      value={productForm.designation}
                      onChange={(e) => setProductForm({ ...productForm, designation: e.target.value })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-sm text-ink"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Cotes standard</label>
                    <input
                      type="text"
                      value={productForm.standard_dimensions}
                      onChange={(e) =>
                        setProductForm({ ...productForm, standard_dimensions: e.target.value })
                      }
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 text-xs text-ink"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-ink">Prix d&apos;achat HT (€)</label>
                    <input
                      type="number"
                      step="1"
                      value={productForm.purchase_price_ht}
                      onChange={(e) => {
                        const pa = Number(e.target.value)
                        setProductForm({
                          ...productForm,
                          purchase_price_ht: pa,
                          sale_price_ht: Math.round(pa * productForm.margin_coeff * 100) / 100,
                        })
                      }}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Coefficient marge</label>
                    <input
                      type="number"
                      step="0.05"
                      value={productForm.margin_coeff}
                      onChange={(e) => {
                        const coeff = Number(e.target.value)
                        setProductForm({
                          ...productForm,
                          margin_coeff: coeff,
                          sale_price_ht: Math.round(productForm.purchase_price_ht * coeff * 100) / 100,
                        })
                      }}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Prix vente HT (€)</label>
                    <input
                      type="number"
                      step="1"
                      value={productForm.sale_price_ht}
                      onChange={(e) => setProductForm({ ...productForm, sale_price_ht: Number(e.target.value) })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-ink">Heures pose (h)</label>
                    <input
                      type="number"
                      step="0.5"
                      value={productForm.install_hours}
                      onChange={(e) => setProductForm({ ...productForm, install_hours: Number(e.target.value) })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Taux horaire pose (€ HT)</label>
                    <input
                      type="number"
                      step="1"
                      value={productForm.hourly_rate_ht}
                      onChange={(e) => setProductForm({ ...productForm, hourly_rate_ht: Number(e.target.value) })}
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-ink">Perf. Uw / Ud / ΔR</label>
                    <input
                      type="number"
                      step="0.01"
                      value={productForm.uw_or_delta_r ?? ''}
                      onChange={(e) =>
                        setProductForm({
                          ...productForm,
                          uw_or_delta_r: e.target.value === '' ? null : Number(e.target.value),
                        })
                      }
                      className="mt-1 w-full rounded-lg border border-hairline bg-canvas px-3 py-2 font-mono text-sm text-ink"
                    />
                  </div>
                </div>
              </div>
            </div>
          )}
        </section>
      ) : tabMode === 'expert' ? (
        /* Mode Expert: Cypher Neo4j Seed */
        <section className="rounded-lg border border-hairline bg-white p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-heading text-base font-bold text-ink">
                Requêtes Cypher MERGE prêtes pour Neo4j
              </h2>
              <p className="text-xs text-muted">
                Généré dynamiquement depuis les {products.length + rules.length + agreements.length} fiches Markdown + YAML de <code className="font-mono">data/okf/</code>
              </p>
            </div>
            <button
              type="button"
              onClick={() => void handleCopyCypher()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-hairline px-3 py-1.5 text-xs font-semibold text-ink hover:border-brand"
            >
              <Copy className="h-3.5 w-3.5" />
              <span>{copiedCypher ? 'Copié !' : 'Copier Cypher'}</span>
            </button>
          </div>
          <pre className="mt-4 max-h-80 overflow-x-auto rounded-lg bg-sidebar p-4 font-mono text-xs leading-relaxed text-stone-100">
            {cypher}
          </pre>
        </section>
      ) : (
        /* Vue Simple: OKF Rules & Supplier Agreements */
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-8">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-heading text-base font-bold text-ink">
                Catalogue des {rules.length} règles fiscales &amp; RGE (OKF)
              </h2>
              <button
                type="button"
                onClick={() => {
                  setEditorSection('rules')
                  setTabMode('editor')
                }}
                className="text-xs font-semibold text-brand hover:underline"
              >
                Éditer les règles →
              </button>
            </div>
            <div className="mt-4 divide-y divide-hairline">
              {rules.map((r) => (
                <div key={r.id} className="flex flex-col gap-1 py-3 first:pt-0 last:pb-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-ink">
                      {r.id} · {r.category_rule}
                    </span>
                    <div className="flex items-center gap-2">
                      <span className="shrink-0 rounded-md bg-canvas px-2.5 py-0.5 font-mono text-xs font-semibold text-ink">
                        {r.labor_surcharge_pct > 0
                          ? `+${r.labor_surcharge_pct} % pose`
                          : `TVA ${r.tva_rate.toFixed(1).replace('.', ',')} %`}
                      </span>
                      <button
                        type="button"
                        title={`Modifier ${r.id}`}
                        onClick={() => openRuleInEditor(r)}
                        className="rounded p-1 text-muted transition hover:bg-canvas hover:text-brand"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                  <p className="text-xs text-muted">{r.trigger_condition}</p>
                  <p className="font-mono text-[11px] text-muted/90">{r.okf_file}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-heading text-base font-bold text-ink">
                Accords fournisseurs OKF ({agreements.length})
              </h2>
              <button
                type="button"
                onClick={() => {
                  setEditorSection('agreements')
                  setTabMode('editor')
                }}
                className="text-xs font-semibold text-brand hover:underline"
              >
                Éditer →
              </button>
            </div>
            <div className="mt-4 space-y-3">
              {agreements.map((a) => (
                <div
                  key={a.id}
                  className={`rounded-lg border p-3.5 ${
                    a.active ? 'border-hairline bg-canvas' : 'border-red-200 bg-red-50/70'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-ink">{a.supplier}</span>
                    <div className="flex items-center gap-1.5">
                      <span
                        className={`rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold ${
                          a.active ? 'bg-emerald-50 text-emerald-700' : 'bg-red-100 text-red-700'
                        }`}
                      >
                        {a.active ? `-${a.discount_pct} %` : 'Expiré'}
                      </span>
                      <button
                        type="button"
                        title={`Modifier l'accord ${a.supplier}`}
                        onClick={() => openAgreementInEditor(a)}
                        className="rounded p-1 text-muted transition hover:bg-white hover:text-brand"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                  <p className="mt-1 text-xs text-muted">Échéance : {a.end_date}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}
    </div>
  )
}
