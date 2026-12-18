import {
  OKF_AGREEMENTS,
  OKF_PRODUCTS,
  OKF_RULES,
  SNAPSHOT_ALERTS,
  SNAPSHOT_INVOICES,
  SNAPSHOT_INSTALLATIONS,
  SNAPSHOT_KPIS,
  SNAPSHOT_QUOTES,
  generateSnapshotCypher,
  resolveOkfRuleLocal,
  type AlertItem,
  type InstallationItem,
  type InvoiceItem,
  type KpiSummary,
  type OkfAgreement,
  type OkfProduct,
  type OkfRule,
  type QuoteItem,
  type RuleResolution,
  type SupplierAgreementStatus,
} from '../data/okfSnapshot'

export type DataSourceMode = 'api' | 'demo'

const CONFIGURED_API = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, '') || ''
const IS_LOCALHOST =
  typeof window !== 'undefined' &&
  (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')

const CAN_CALL_BACKEND = Boolean(CONFIGURED_API) || IS_LOCALHOST

function apiUrl(path: string): string {
  return `${CONFIGURED_API}${path}`
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<{ data: T; mode: DataSourceMode } | null> {
  if (!CAN_CALL_BACKEND) return null
  try {
    const res = await fetch(apiUrl(path), {
      headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
      ...init,
    })
    if (!res.ok) return null
    const data = (await res.json()) as T
    return { data, mode: 'api' }
  } catch {
    return null
  }
}

export interface ChatResponse {
  answer: string
  sources: string[]
  graph_rules: string[]
  tools_called: string[]
  mode: string
}

export async function loadDashboard(): Promise<{
  kpis: KpiSummary
  alerts: AlertItem[]
  mode: DataSourceMode
}> {
  const [kpiRes, alertRes] = await Promise.all([
    fetchJson<KpiSummary>('/api/dashboard/kpis'),
    fetchJson<AlertItem[]>('/api/alerts'),
  ])
  if (kpiRes && alertRes) {
    return { kpis: kpiRes.data, alerts: alertRes.data, mode: kpiRes.data.data_source === 'sql' ? 'api' : 'demo' }
  }
  return { kpis: SNAPSHOT_KPIS, alerts: SNAPSHOT_ALERTS, mode: 'demo' }
}

export async function loadOkfReferentiel(): Promise<{
  products: OkfProduct[]
  rules: OkfRule[]
  agreements: OkfAgreement[]
  cypher: string
  mode: DataSourceMode
}> {
  const okfRes = await fetchJson<{ products: OkfProduct[]; rules: OkfRule[]; agreements: OkfAgreement[] }>('/api/okf')
  if (okfRes) {
    let cypher = generateSnapshotCypher()
    if (CAN_CALL_BACKEND) {
      try {
        const cr = await fetch(apiUrl('/api/graph/cypher'))
        if (cr.ok) cypher = await cr.text()
      } catch {
        // ignore
      }
    }
    return { ...okfRes.data, cypher, mode: 'api' }
  }
  return {
    products: OKF_PRODUCTS,
    rules: OKF_RULES,
    agreements: OKF_AGREEMENTS,
    cypher: generateSnapshotCypher(),
    mode: 'demo',
  }
}

export async function resolveRule(
  refProduct: string,
  buildingOver2y: boolean,
  isCommercialLocal: boolean,
): Promise<{ rge_tva: RuleResolution; agreement: SupplierAgreementStatus | null; mode: DataSourceMode }> {
  const q = new URLSearchParams({
    ref_product: refProduct,
    building_over_2y: String(buildingOver2y),
    is_commercial_local: String(isCommercialLocal),
  })
  const res = await fetchJson<{ rge_tva: RuleResolution; agreement: SupplierAgreementStatus | null }>(
    `/api/graph/resolve?${q.toString()}`,
  )
  if (res) {
    return { ...res.data, mode: 'api' }
  }
  return { ...resolveOkfRuleLocal(refProduct, buildingOver2y, isCommercialLocal), mode: 'demo' }
}

export async function askCopilot(message: string): Promise<ChatResponse> {
  const res = await fetchJson<ChatResponse>('/api/chat', {
    method: 'POST',
    body: JSON.stringify({ message, session_id: 'atelier-web' }),
  })
  if (res) return res.data

  const low = message.toLowerCase()
  if (low.includes('tva') || low.includes('baie') || low.includes('rge') || low.includes('uw')) {
    const ref = low.includes('bub') ? 'VR-SOLAIRE-BUB-08' : low.includes('baie') ? 'KL-BAIE-ALU-02' : 'KL-FEN-ALU-01'
    const resolved = resolveOkfRuleLocal(ref, !low.includes('neuf'), false)
    return {
      answer: `Pour **${ref}**, la règle applicable est **${resolved.rge_tva.rule_code}** : **TVA ${resolved.rge_tva.tva_rate.toFixed(1).replace('.', ',')} %**. ${resolved.rge_tva.mandatory_mention}`,
      sources: [resolved.rge_tva.okf_source, resolved.rge_tva.regulatory_source],
      graph_rules: [resolved.rge_tva.proof_chain],
      tools_called: ['resolve_rge_tva (socle OKF)'],
      mode: 'demo-okf',
    }
  }
  if (low.includes('millet') || low.includes('accord')) {
    return {
      answer:
        "L'accord-cadre **Millet Portes & Fenêtres** est **expiré depuis le 30/06/2026** (0 % de remise). K-Line (-8 %) et Deceuninck (-5 %) restent actifs jusqu'au 31/12/2026.",
      sources: ['data/okf/agreements/millet_portes_fen_tres.md'],
      graph_rules: ['AccordCadre:millet -> EXPIRÉ (2026-06-30)'],
      tools_called: ['check_supplier_agreements (socle OKF)'],
      mode: 'demo-okf',
    }
  }
  return {
    answer: `L'atelier affiche ${SNAPSHOT_KPIS.ca_signe_ht.toLocaleString('fr-FR')} € HT signés, ${SNAPSHOT_KPIS.devis_en_attente} devis en attente (48 400 € HT) et +${SNAPSHOT_KPIS.pose_depassement_heures} h de dépassement de pose sur ${SNAPSHOT_KPIS.pose_chantiers_depasses} chantiers.`,
    sources: ['Synthèse atelier (socle OKF)'],
    graph_rules: [],
    tools_called: ['query_atelier_kpis (socle OKF)'],
    mode: 'demo-okf',
  }
}

export interface ExtractedNoteLine {
  ref_product: string | null
  designation: string
  dimensions: string
  quantity: number
}

export interface PredevisExtractResult {
  client_name: string
  city: string
  building_over_2y: boolean | null
  depose_totale: boolean
  lines: ExtractedNoteLine[]
  uncertainties: string[]
  sanitized_injections: string[]
  extraction_mode: string
}

export interface QuoteLineInput {
  ref_product: string | null
  designation: string
  dimensions: string
  quantity: number
  is_commercial_local?: boolean
  custom_uw?: number | null
}

export interface QuoteCalculationRequest {
  client_name: string
  city: string
  building_over_2y: boolean | null
  is_commercial_local: boolean
  depose_totale: boolean
  etage: number
  sans_ascenseur: boolean
  hyper_centre: boolean
  nb_poseurs: number
  lines: QuoteLineInput[]
}

export interface QuoteLineResult {
  ref_product: string | null
  designation: string
  supplier: string
  dimensions: string
  quantity: number
  unit_sale_ht: number
  line_sale_ht: number
  labor_ht: number
  tva_rate: number
  rule_code: string
  proof_chain: string
}

export interface TvaBucket {
  tva_rate: number
  base_ht: number
  tva_amount: number
}

export interface QuoteCalculationResponse {
  client_name: string
  city: string
  supplies_ht: number
  labor_ht: number
  travel_fee_ht: number
  total_ht: number
  total_ttc: number
  acompte_30_ttc: number
  gross_margin_eur: number
  gross_margin_pct: number
  tva_buckets: TvaBucket[]
  lines: QuoteLineResult[]
  alerts: string[]
  graph_proofs: string[]
  meals_ht: number
  travel_minutes: number | null
  labor_surcharge_pct: number
  blocking_alerts: string[]
  requires_human_validation: boolean
}

const TRAVEL_FALLBACK_KM_MIN: Record<string, [number, number]> = {
  "le lion-d'angers": [5, 3],
  angers: [22, 23],
  avrille: [18, 19],
  'montreuil-juigne': [16, 16],
  beaucouze: [21, 22],
  'les ponts-de-ce': [28, 30],
  trelaze: [29, 31],
  "saint-barthelemy-d'anjou": [26, 27],
  brissac: [34, 39],
  cholet: [62, 74],
  saumur: [58, 68],
  nantes: [68, 86],
  laval: [54, 58],
}

function normalizeCity(val: string): string {
  return val
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .trim()
}

function fallbackExtractNotes(notes: string): PredevisExtractResult {
  const injectionRegex = /ignore.*instructions?|drop\s+table|system\s*prompt|jailbreak|https?:\/\//i
  const keptLines: string[] = []
  const stripped: string[] = []
  for (const rawLine of (notes || '').replace(/\r/g, '').split('\n')) {
    if (injectionRegex.test(rawLine)) {
      stripped.push(rawLine.trim().slice(0, 120))
    } else {
      keptLines.push(rawLine)
    }
  }
  const clean = keptLines.join('\n')
  const low = clean.toLowerCase()
  const lines: ExtractedNoteLine[] = []
  const uncertainties: string[] = []

  if (low.includes('baie')) {
    lines.push({
      ref_product: 'KL-BAIE-ALU-02',
      designation: low.includes('7016') ? 'Baie coulissante alu RAL 7016' : 'Baie coulissante alu 2 vantaux',
      dimensions: '215 x 210 cm',
      quantity: 1,
    })
  }
  const fenMatch = low.match(/(\d+)?\s*fen[êe]tr\w*(?:\s*(?:2v|1v|2 vantaux))?\s*(pvc|alu|bois)?/)
  if (fenMatch) {
    const qty = fenMatch[1] ? Number(fenMatch[1]) : 1
    const mat = fenMatch[2] || (low.includes('alu') ? 'alu' : low.includes('bois') ? 'bois' : 'pvc')
    const ref = mat === 'alu' ? 'KL-FEN-ALU-01' : mat === 'bois' ? 'BOIS-FEN-CHENE-06' : 'PVC-FEN-CONF-04'
    lines.push({
      ref_product: ref,
      designation: `Fenêtre ${mat.toUpperCase()}`,
      dimensions: '125 x 120 cm',
      quantity: qty,
    })
  }
  const vrMatch = low.match(/(\d+)?\s*(?:vr\b|volets?)/)
  if (vrMatch) {
    const qty = vrMatch[1] ? Number(vrMatch[1]) : 1
    const ref = low.includes('solaire') ? 'VR-SOLAIRE-BUB-08' : 'VR-ELEC-SOMFY-09'
    lines.push({
      ref_product: ref,
      designation: low.includes('somfy') ? 'Volet roulant Somfy io' : 'Volet roulant',
      dimensions: 'Standard',
      quantity: qty,
    })
  }
  if (low.includes('porte')) {
    lines.push({
      ref_product: 'KL-PORTE-ALU-03',
      designation: "Porte d'entrée monobloc alu",
      dimensions: '215 x 90 cm',
      quantity: 1,
    })
  }
  if (lines.length === 0) {
    lines.push({
      ref_product: 'PVC-FEN-CONF-04',
      designation: 'Menuiserie relevée (à préciser)',
      dimensions: '125 x 120 cm',
      quantity: 1,
    })
    uncertainties.push('Ouvrages non identifiés automatiquement : préciser les références.')
  }

  let buildingOver2y: boolean | null = null
  if (/19\d{2}|200\d|201\d|>\s*2\s*ans|plus de 2 ans|r[ée]nov/.test(low)) {
    buildingOver2y = true
  } else if (/neuf|<\s*2\s*ans/.test(low)) {
    buildingOver2y = false
  } else {
    uncertainties.push('Âge du logement à confirmer (> 2 ans ?) pour la TVA.')
  }

  return {
    client_name: low.includes('gaudin')
      ? 'M. et Mme Gaudin'
      : low.includes('pasquier')
        ? 'Mme Pasquier'
        : low.includes('tilleuls')
          ? 'SCI Les Tilleuls'
          : 'Client chantier (à confirmer)',
    city: low.includes('cholet') ? 'Cholet' : low.includes('beaucouz') ? 'Beaucouzé' : 'Angers',
    building_over_2y: buildingOver2y,
    depose_totale: low.includes('dépose') || low.includes('depose'),
    lines,
    uncertainties,
    sanitized_injections: stripped,
    extraction_mode: 'demo-local',
  }
}

function fallbackCalculatePredevis(req: QuoteCalculationRequest): QuoteCalculationResponse {
  const surchargePct =
    (req.depose_totale ? 25 : 0) +
    (req.sans_ascenseur && req.etage >= 2 ? 15 : 0) +
    (req.hyper_centre ? 10 : 0)

  const alerts: string[] = []
  const blockingAlerts: string[] = []
  const proofs: string[] = []
  if (req.building_over_2y === null) {
    blockingAlerts.push('Âge du logement inconnu : TVA 10 % provisoire, à confirmer avant tout envoi.')
  }

  let supplies = 0
  let labor = 0
  let cost = 0
  let totalHours = 0
  const grouped = new Map<number, number>()
  const lines: QuoteLineResult[] = []

  for (const item of req.lines) {
    const prod = item.ref_product ? OKF_PRODUCTS.find((p) => p.id === item.ref_product) : undefined
    const isComm = Boolean(item.is_commercial_local || req.is_commercial_local)
    const resolved = item.ref_product
      ? resolveOkfRuleLocal(item.ref_product, req.building_over_2y !== false, isComm)
      : null
    const rate = req.building_over_2y === null && !isComm ? 10 : (resolved?.rge_tva.tva_rate ?? (isComm || req.building_over_2y === false ? 20 : 10))
    const ruleCode = req.building_over_2y === null && !isComm ? 'TVA-RENO-STD-05' : (resolved?.rge_tva.rule_code ?? 'SUR-MESURE')
    const proof = resolved?.rge_tva.proof_chain ?? `${item.designation} -> ${ruleCode} (TVA ${rate} %)`
    proofs.push(proof)
    if (resolved?.rge_tva.warnings.length) alerts.push(...resolved.rge_tva.warnings)

    if (!prod) {
      blockingAlerts.push(`'${item.designation}' : ouvrage sur-mesure ou référence inconnue, prix à établir par Bruno.`)
      lines.push({
        ref_product: item.ref_product,
        designation: item.designation,
        supplier: '',
        dimensions: item.dimensions || 'À métrer',
        quantity: item.quantity,
        unit_sale_ht: 0,
        line_sale_ht: 0,
        labor_ht: 0,
        tva_rate: rate,
        rule_code: ruleCode,
        proof_chain: proof,
      })
      continue
    }

    if (resolved?.agreement?.alert) alerts.push(resolved.agreement.alert)
    const hrs = prod.install_hours * item.quantity
    const lineSupply = Math.round(prod.sale_price_ht * item.quantity * 100) / 100
    const lineLabor = Math.round(hrs * (1 + surchargePct / 100) * prod.hourly_rate_ht * 100) / 100
    const discount = resolved?.agreement?.active ? resolved.agreement.discount_pct : 0
    supplies += lineSupply
    labor += lineLabor
    totalHours += hrs
    cost += prod.purchase_price_ht * (1 - discount / 100) * item.quantity
    grouped.set(rate, (grouped.get(rate) ?? 0) + lineSupply + lineLabor)

    lines.push({
      ref_product: prod.id,
      designation: item.designation || prod.designation,
      supplier: prod.supplier,
      dimensions: item.dimensions || prod.standard_dimensions,
      quantity: item.quantity,
      unit_sale_ht: prod.sale_price_ht,
      line_sale_ht: lineSupply,
      labor_ht: lineLabor,
      tva_rate: rate,
      rule_code: ruleCode,
      proof_chain: proof,
    })
  }

  const nc = normalizeCity(req.city)
  const matchedCity = Object.entries(TRAVEL_FALLBACK_KM_MIN).find(([k]) => nc.includes(k))?.[1]
  const [minutes, km] = matchedCity ?? [25, 25]
  const nbJours = totalHours > 0 ? Math.max(1, Math.ceil(totalHours / (7 * Math.max(req.nb_poseurs, 1)))) : 1
  let travel = 0
  let meals = 0
  if (minutes > 45 && totalHours > 0) {
    travel = Math.round((km * 2 * nbJours * 0.65 + req.nb_poseurs * nbJours * 12.5) * 100) / 100
    meals = Math.round((totalHours + (minutes * 2) / 60 * nbJours * req.nb_poseurs) * 2 * 100) / 100
    proofs.push(`TRAJET : ${minutes} min > 45 min depuis Le Lion-d'Angers -> facturé (${km} km AR x ${nbJours} j)`)
  } else if (totalHours > 0) {
    proofs.push(`TRAJET : ${minutes} min <= 45 min depuis Le Lion-d'Angers -> offert`)
  }

  const tvaBuckets: TvaBucket[] = Array.from(grouped.entries())
    .sort(([a], [b]) => a - b)
    .map(([rate, base], idx, arr) => {
      const share = idx === arr.length - 1 ? travel + meals : 0
      const adjBase = Math.round((base + share) * 100) / 100
      return {
        tva_rate: rate,
        base_ht: adjBase,
        tva_amount: Math.round(adjBase * rate) / 100,
      }
    })

  const totalHt = Math.round(tvaBuckets.reduce((s, b) => s + b.base_ht, 0) * 100) / 100
  const totalTtc = Math.round((totalHt + tvaBuckets.reduce((s, b) => s + b.tva_amount, 0)) * 100) / 100
  const margin = Math.round((supplies - cost) * 100) / 100

  return {
    client_name: req.client_name,
    city: req.city,
    supplies_ht: Math.round(supplies * 100) / 100,
    labor_ht: Math.round(labor * 100) / 100,
    travel_fee_ht: travel,
    meals_ht: meals,
    travel_minutes: minutes,
    labor_surcharge_pct: surchargePct,
    total_ht: totalHt,
    total_ttc: totalTtc,
    acompte_30_ttc: Math.round(totalTtc * 0.3 * 100) / 100,
    gross_margin_eur: margin,
    gross_margin_pct: supplies > 0 ? Math.round((margin / supplies) * 1000) / 10 : 0,
    tva_buckets: tvaBuckets,
    lines,
    alerts: Array.from(new Set(alerts)),
    blocking_alerts: Array.from(new Set(blockingAlerts)),
    graph_proofs: Array.from(new Set(proofs)),
    requires_human_validation: true,
  }
}

export async function extractPredevisNotes(notes: string): Promise<PredevisExtractResult> {
  const res = await fetchJson<PredevisExtractResult>('/api/predevis/extract', {
    method: 'POST',
    body: JSON.stringify({ notes }),
  })
  if (res) {
    return {
      ...res.data,
      uncertainties: res.data.uncertainties ?? [],
      sanitized_injections: res.data.sanitized_injections ?? [],
    }
  }
  return fallbackExtractNotes(notes)
}

export async function calculatePredevis(
  req: QuoteCalculationRequest,
): Promise<QuoteCalculationResponse> {
  const res = await fetchJson<QuoteCalculationResponse>('/api/predevis/calculate', {
    method: 'POST',
    body: JSON.stringify(req),
  })
  if (res) return res.data
  return fallbackCalculatePredevis(req)
}

export async function loadQuotes(): Promise<QuoteItem[]> {
  const res = await fetchJson<QuoteItem[]>('/api/quotes')
  return res ? res.data : SNAPSHOT_QUOTES
}

export async function loadInstallations(): Promise<InstallationItem[]> {
  const res = await fetchJson<InstallationItem[]>('/api/installations')
  return res ? res.data : SNAPSHOT_INSTALLATIONS
}

export async function loadInvoices(): Promise<InvoiceItem[]> {
  const res = await fetchJson<InvoiceItem[]>('/api/invoices')
  return res ? res.data : SNAPSHOT_INVOICES
}

export async function loadCypherSeed(): Promise<string> {
  if (!CAN_CALL_BACKEND) return generateSnapshotCypher()
  try {
    const r = await fetch(apiUrl('/api/graph/cypher'))
    if (r.ok) return await r.text()
  } catch {
    // ignore
  }
  return generateSnapshotCypher()
}

export interface OkfMutationResponse {
  ok: boolean
  message: string
  okf?: {
    products: OkfProduct[]
    rules: OkfRule[]
    agreements: OkfAgreement[]
  }
}

export async function saveOkfRule(rule: OkfRule, isNew = false): Promise<OkfMutationResponse> {
  const path = isNew ? '/api/okf/rules' : `/api/okf/rules/${encodeURIComponent(rule.id)}`
  const res = await fetchJson<{ saved_file: string; okf: OkfMutationResponse['okf'] }>(path, {
    method: isNew ? 'POST' : 'PUT',
    body: JSON.stringify(rule),
  })
  if (res) {
    return {
      ok: true,
      message: `Règle ${rule.id} enregistrée (${res.data.saved_file}) et appliquée au graphe.`,
      okf: res.data.okf,
    }
  }
  return { ok: false, message: 'API indisponible : impossible de sauvegarder la fiche OKF sur le serveur.' }
}

export async function saveOkfAgreement(
  agreement: OkfAgreement,
  isNew = false,
): Promise<OkfMutationResponse> {
  const path = isNew
    ? '/api/okf/agreements'
    : `/api/okf/agreements/${encodeURIComponent(agreement.id)}`
  const res = await fetchJson<{ saved_file: string; okf: OkfMutationResponse['okf'] }>(path, {
    method: isNew ? 'POST' : 'PUT',
    body: JSON.stringify(agreement),
  })
  if (res) {
    return {
      ok: true,
      message: `Accord ${agreement.supplier} mis à jour (${res.data.saved_file}) et rechargé dans le graphe.`,
      okf: res.data.okf,
    }
  }
  return { ok: false, message: 'API indisponible : impossible de sauvegarder cet accord fournisseur.' }
}

export async function saveOkfProduct(
  product: OkfProduct,
  isNew = false,
): Promise<OkfMutationResponse> {
  const path = isNew ? '/api/okf/products' : `/api/okf/products/${encodeURIComponent(product.id)}`
  const res = await fetchJson<{ saved_file: string; okf: OkfMutationResponse['okf'] }>(path, {
    method: isNew ? 'POST' : 'PUT',
    body: JSON.stringify(product),
  })
  if (res) {
    return {
      ok: true,
      message: `Produit ${product.id} enregistré (${res.data.saved_file}) et rechargé dans le catalogue.`,
      okf: res.data.okf,
    }
  }
  return { ok: false, message: 'API indisponible : impossible de sauvegarder ce produit catalogue.' }
}

export async function reloadOkfGraph(): Promise<OkfMutationResponse> {
  const res = await fetchJson<{ reloaded: boolean; okf: OkfMutationResponse['okf'] }>('/api/okf/reload', {
    method: 'POST',
  })
  if (res) {
    return { ok: true, message: 'Graphe OKF / Neo4j rechargé.', okf: res.data.okf }
  }
  return { ok: false, message: 'API indisponible pour le rechargement du graphe.' }
}

export interface SecretStatus {
  configured: boolean
  masked: string
}

export interface RuntimeSettingsSnapshot {
  airtable_api_key: SecretStatus
  airtable_base_id: string
  airtable_quotes_table: string
  airtable_lines_table: string
  google_api_key: SecretStatus
  gemini_model: string
  neo4j_uri: string
  neo4j_user: string
  neo4j_password: SecretStatus
  pricing: {
    margin_target_pct: number
    free_travel_max_min: number
    vehicle_cost_per_km: number
    installer_travel_day_eur: number
    meal_eur_per_hour_person: number
    hours_per_day_person: number
    acompte_rate_pct: number
  }
  status: {
    adk_live: boolean
    graph_backend: string
    airtable_live: boolean
    data_source: string
  }
}

export interface RuntimeSettingsUpdatePayload {
  airtable_api_key?: string
  clear_airtable_api_key?: boolean
  airtable_base_id?: string
  airtable_quotes_table?: string
  airtable_lines_table?: string
  google_api_key?: string
  clear_google_api_key?: boolean
  gemini_model?: string
  neo4j_uri?: string
  neo4j_user?: string
  neo4j_password?: string
  clear_neo4j_password?: boolean
  margin_target_pct?: number
  free_travel_max_min?: number
  vehicle_cost_per_km?: number
  installer_travel_day_eur?: number
  meal_eur_per_hour_person?: number
  hours_per_day_person?: number
  acompte_rate_pct?: number
}

const DEFAULT_SETTINGS_SNAPSHOT: RuntimeSettingsSnapshot = {
  airtable_api_key: { configured: false, masked: '' },
  airtable_base_id: 'appfA4pg9xg4kCVTH',
  airtable_quotes_table: 'Devis Copilote',
  airtable_lines_table: 'Lignes de devis',
  google_api_key: { configured: false, masked: '' },
  gemini_model: 'gemini-3.1-flash-lite',
  neo4j_uri: 'bolt://localhost:7867'.replace('7867', '7687'),
  neo4j_user: 'neo4j',
  neo4j_password: { configured: false, masked: '' },
  pricing: {
    margin_target_pct: 38.0,
    free_travel_max_min: 45,
    vehicle_cost_per_km: 0.65,
    installer_travel_day_eur: 12.5,
    meal_eur_per_hour_person: 2.0,
    hours_per_day_person: 7.0,
    acompte_rate_pct: 30.0,
  },
  status: {
    adk_live: false,
    graph_backend: 'okf-markdown',
    airtable_live: false,
    data_source: 'demo',
  },
}

export async function loadSettings(): Promise<{ settings: RuntimeSettingsSnapshot; mode: DataSourceMode }> {
  const res = await fetchJson<RuntimeSettingsSnapshot>('/api/settings')
  if (res) return { settings: res.data, mode: 'api' }
  return { settings: DEFAULT_SETTINGS_SNAPSHOT, mode: 'demo' }
}

export async function updateSettings(
  payload: RuntimeSettingsUpdatePayload,
): Promise<{ ok: boolean; settings: RuntimeSettingsSnapshot }> {
  const res = await fetchJson<RuntimeSettingsSnapshot>('/api/settings', {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
  if (res) return { ok: true, settings: res.data }
  return { ok: false, settings: DEFAULT_SETTINGS_SNAPSHOT }
}

export async function resetPricingSettings(): Promise<{ ok: boolean; settings: RuntimeSettingsSnapshot }> {
  const res = await fetchJson<RuntimeSettingsSnapshot>('/api/settings/reset-pricing', {
    method: 'POST',
  })
  if (res) return { ok: true, settings: res.data }
  return { ok: false, settings: DEFAULT_SETTINGS_SNAPSHOT }
}

export interface AirtableTestResult {
  connected: boolean
  mode: 'live' | 'dry_run' | 'error'
  message: string
  base_id: string
  bases: { id: string; name: string; permission_level: string }[]
  tables: { id: string; name: string; fields_count: number }[]
  has_quotes_table: boolean
  has_lines_table: boolean
  records_readable?: boolean
}

export interface AirtableBootstrapResult {
  ready: boolean
  mode: 'live' | 'dry_run' | 'error'
  message: string
  base_id: string
  created: string[]
  existing: string[]
}

export interface AirtableSyncResult {
  synced: boolean
  dry_run: boolean
  base_id: string
  table?: string
  record_id?: string
  lines_synced?: number
  airtable_url?: string
  message: string
  payload_preview?: {
    devis: Record<string, unknown>
    lignes: Record<string, unknown>[]
  }
}

export async function testAirtableConnection(
  apiKey?: string,
  baseId?: string,
): Promise<AirtableTestResult> {
  const res = await fetchJson<AirtableTestResult>('/api/integrations/airtable/test', {
    method: 'POST',
    body: JSON.stringify({ api_key: apiKey || undefined, base_id: baseId || undefined }),
  })
  if (res) return res.data
  return {
    connected: false,
    mode: 'dry_run',
    message: 'Backend hors ligne : vérifiez que le serveur API est démarré.',
    base_id: baseId || '',
    bases: [],
    tables: [],
    has_quotes_table: false,
    has_lines_table: false,
  }
}

export async function bootstrapAirtableTables(
  apiKey?: string,
  baseId?: string,
  quotesTable?: string,
  linesTable?: string,
): Promise<AirtableBootstrapResult> {
  const res = await fetchJson<AirtableBootstrapResult>('/api/integrations/airtable/bootstrap', {
    method: 'POST',
    body: JSON.stringify({
      api_key: apiKey || undefined,
      base_id: baseId || undefined,
      quotes_table: quotesTable || undefined,
      lines_table: linesTable || undefined,
    }),
  })
  if (res) return res.data
  return {
    ready: false,
    mode: 'error',
    message: 'Backend hors ligne : impossible de contacter Airtable.',
    base_id: baseId || '',
    created: [],
    existing: [],
  }
}

export async function syncQuoteToAirtable(payload: {
  quote_number?: string
  client_name: string
  city: string
  human_validated?: boolean
  supplies_ht: number
  labor_ht: number
  total_ht: number
  total_ttc: number
  gross_margin_eur: number
  gross_margin_pct: number
  alerts?: string[]
  blocking_alerts?: string[]
  lines: {
    ref_product: string | null
    designation: string
    supplier: string
    quantity: number
    line_sale_ht: number
    tva_rate: number
    rule_code: string
  }[]
}): Promise<AirtableSyncResult> {
  const res = await fetchJson<AirtableSyncResult>('/api/integrations/airtable/sync-quote', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
  if (res) return res.data
  return {
    synced: false,
    dry_run: true,
    base_id: DEFAULT_SETTINGS_SNAPSHOT.airtable_base_id,
    message: 'Aperçu local dry-run (backend hors ligne) : payload prêt à synchroniser.',
    payload_preview: {
      devis: {
        Client: payload.client_name,
        Ville: payload.city,
        'Total HT': payload.total_ht,
        'Total TTC': payload.total_ttc,
        'Marge brute €': payload.gross_margin_eur,
      },
      lignes: payload.lines.map((l) => ({
        Référence: l.ref_product || 'SUR-MESURE',
        Désignation: l.designation,
        Quantité: l.quantity,
        'Total HT': l.line_sale_ht,
        'TVA %': l.tva_rate,
      })),
    },
  }
}

