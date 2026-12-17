import { useEffect, useState } from 'react'
import { CheckCircle2, Code2, Copy, Eye, ShieldCheck, XCircle } from 'lucide-react'
import { resolveRule } from '../lib/api'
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
}

export function RulesPage({ products, rules, agreements, cypher }: RulesPageProps) {
  const [expertMode, setExpertMode] = useState(false)
  const [selectedProductId, setSelectedProductId] = useState(products[0]?.id ?? 'KL-BAIE-ALU-02')
  const [over2Years, setOver2Years] = useState(true)
  const [commercialLocal, setCommercialLocal] = useState(false)
  const [resolution, setResolution] = useState<{
    rge_tva: RuleResolution
    agreement: SupplierAgreementStatus | null
  } | null>(null)
  const [copiedCypher, setCopiedCypher] = useState(false)

  useEffect(() => {
    let cancelled = false
    if (!selectedProductId) return
    void resolveRule(selectedProductId, over2Years, commercialLocal).then((res) => {
      if (!cancelled) setResolution({ rge_tva: res.rge_tva, agreement: res.agreement })
    })
    return () => {
      cancelled = true
    }
  }, [selectedProductId, over2Years, commercialLocal])

  async function handleCopyCypher() {
    try {
      await navigator.clipboard.writeText(cypher)
      setCopiedCypher(true)
      setTimeout(() => setCopiedCypher(false), 1800)
    } catch {
      // clipboard unavailable
    }
  }

  return (
    <div className="mx-auto max-w-[1280px] space-y-6">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-editorial text-[28px] font-semibold leading-tight tracking-tight text-ink">
              Règles métier &amp; transparence des calculs
            </h1>
            <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" />
              {products.length + rules.length + agreements.length} fiches OKF actives
            </span>
          </div>
          <p className="mt-1 text-sm text-muted">
            Référentiel OKF &amp; graphe Neo4j · simulation en direct des seuils RGE, TVA et accords fournisseurs
          </p>
        </div>

        {/* Toggle Vue Simple vs Mode Expert */}
        <div className="inline-flex rounded-lg border border-hairline bg-white p-1">
          <button
            id="btn-vue-simple"
            type="button"
            onClick={() => setExpertMode(false)}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
              !expertMode ? 'bg-sidebar text-white' : 'text-muted hover:text-ink'
            }`}
          >
            <Eye className="h-3.5 w-3.5" />
            Vue simple (Métier)
          </button>
          <button
            id="btn-mode-expert"
            type="button"
            onClick={() => setExpertMode(true)}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
              expertMode ? 'bg-sidebar text-white' : 'text-muted hover:text-ink'
            }`}
          >
            <Code2 className="h-3.5 w-3.5" />
            Mode expert (Neo4j / Cypher)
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

      {expertMode ? (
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
            <h2 className="font-heading text-base font-bold text-ink">
              Catalogue des {rules.length} règles fiscales &amp; RGE (OKF)
            </h2>
            <div className="mt-4 divide-y divide-hairline">
              {rules.map((r) => (
                <div key={r.id} className="flex flex-col gap-1 py-3 first:pt-0 last:pb-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-ink">
                      {r.id} · {r.category_rule}
                    </span>
                    <span className="shrink-0 rounded-md bg-canvas px-2.5 py-0.5 font-mono text-xs font-semibold text-ink">
                      {r.labor_surcharge_pct > 0
                        ? `+${r.labor_surcharge_pct} % pose`
                        : `TVA ${r.tva_rate.toFixed(1).replace('.', ',')} %`}
                    </span>
                  </div>
                  <p className="text-xs text-muted">{r.trigger_condition}</p>
                  <p className="font-mono text-[11px] text-muted/90">{r.okf_file}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-lg border border-hairline bg-white p-5 lg:col-span-4">
            <h2 className="font-heading text-base font-bold text-ink">
              Accords fournisseurs OKF ({agreements.length})
            </h2>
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
                    <span
                      className={`rounded-md px-2 py-0.5 font-mono text-[11px] font-semibold ${
                        a.active ? 'bg-emerald-50 text-emerald-700' : 'bg-red-100 text-red-700'
                      }`}
                    >
                      {a.active ? `-${a.discount_pct} %` : 'Expiré'}
                    </span>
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
