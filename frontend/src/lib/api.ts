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
  type KpiSummary,
  type OkfAgreement,
  type OkfProduct,
  type OkfRule,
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

export async function loadQuotes() {
  const res = await fetchJson<typeof SNAPSHOT_QUOTES>('/api/quotes')
  return res ? res.data : SNAPSHOT_QUOTES
}

export async function loadInstallations() {
  const res = await fetchJson<typeof SNAPSHOT_INSTALLATIONS>('/api/installations')
  return res ? res.data : SNAPSHOT_INSTALLATIONS
}

export async function loadInvoices() {
  const res = await fetchJson<typeof SNAPSHOT_INVOICES>('/api/invoices')
  return res ? res.data : SNAPSHOT_INVOICES
}
