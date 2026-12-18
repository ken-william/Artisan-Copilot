export interface OkfProduct {
  id: string
  category: string
  supplier: string
  designation: string
  standard_dimensions: string
  purchase_price_ht: number
  margin_coeff: number
  sale_price_ht: number
  install_hours: number
  hourly_rate_ht: number
  uw_or_delta_r: number | null
  catalog_source: string
  okf_file: string
}

export interface OkfRule {
  id: string
  category_rule: string
  trigger_condition: string
  threshold_text: string
  tva_rate: number
  labor_surcharge_pct: number
  mandatory_mention: string
  regulatory_source: string
  okf_file: string
  kind?: string
  perf_kind?: string
  perf_op?: string
  perf_threshold?: number | null
  applies_to?: string[]
  min_building_age_years?: number | null
  trigger?: string
  min_floor?: number | null
}

export interface OkfAgreement {
  id: string
  supplier: string
  active: boolean
  discount_pct: number
  end_date: string
  note: string
  okf_file: string
}

export interface KpiSummary {
  ca_signe_ht: number
  ca_facture_compta_ht: number
  devis_total: number
  devis_signes: number
  devis_en_attente: number
  ca_attente_ht: number
  taux_signature_pct: number
  pose_heures_prevues: number
  pose_heures_reelles: number
  pose_depassement_heures: number
  pose_chantiers_depasses: number
  marge_moyenne_reelle_pct: number
  alertes_actives: number
  data_source?: "sql" | "demo"
  monthly_series: { month: string; signe_ht: number; facture_ht: number; previsionnel_ht?: number }[]
}

export interface AlertItem {
  id: number
  category: string
  severity: string
  title: string
  detail: string
  source_ref: string
  metric_value: string
}

export interface RuleResolution {
  product_ref: string | null
  rule_code: string
  tva_rate: number
  eligible_rge: boolean
  mandatory_mention: string
  regulatory_source: string
  okf_source: string
  proof_chain: string
  warnings: string[]
}

export interface SupplierAgreementStatus {
  supplier: string
  active: boolean
  discount_pct: number
  end_date: string | null
  status_label: string
  alert: string | null
}

export const OKF_PRODUCTS: OkfProduct[] = [
  {
    id: 'KL-BAIE-ALU-02',
    category: 'Baies Vitrées',
    supplier: 'K-Line',
    designation: 'Baie coulissante 2 vantaux alu à rupture thermique',
    standard_dimensions: '215 x 210 cm',
    purchase_price_ht: 980,
    margin_coeff: 1.5,
    sale_price_ht: 1470,
    install_hours: 4.5,
    hourly_rate_ht: 55,
    uw_or_delta_r: 1.4,
    catalog_source: 'Tarif K-Line 2025 p.78',
    okf_file: 'data/okf/products/kl-baie-alu-02.md',
  },
  {
    id: 'KL-FEN-ALU-01',
    category: 'Fenêtres Alu',
    supplier: 'K-Line',
    designation: 'Fenêtre 2 vantaux ouvrant caché KL-AIR',
    standard_dimensions: '115 x 100 cm',
    purchase_price_ht: 420,
    margin_coeff: 1.45,
    sale_price_ht: 609,
    install_hours: 2.5,
    hourly_rate_ht: 55,
    uw_or_delta_r: 1.3,
    catalog_source: 'Tarif K-Line 2025 p.42',
    okf_file: 'data/okf/products/kl-fen-alu-01.md',
  },
  {
    id: 'KL-PORTE-ALU-03',
    category: "Portes d'entrée",
    supplier: 'K-Line',
    designation: "Porte d'entrée monobloc alu 72mm modèle Graphik",
    standard_dimensions: '215 x 90 cm',
    purchase_price_ht: 1450,
    margin_coeff: 1.4,
    sale_price_ht: 2030,
    install_hours: 4.0,
    hourly_rate_ht: 55,
    uw_or_delta_r: 1.1,
    catalog_source: 'Tarif K-Line Collection Portes p.15',
    okf_file: 'data/okf/products/kl-porte-alu-03.md',
  },
  {
    id: 'PVC-FEN-CONF-04',
    category: 'Fenêtres PVC',
    supplier: 'Deceuninck',
    designation: 'Fenêtre PVC 2 vantaux profil Elegant ThermoFibra',
    standard_dimensions: '125 x 120 cm',
    purchase_price_ht: 290,
    margin_coeff: 1.5,
    sale_price_ht: 435,
    install_hours: 2.0,
    hourly_rate_ht: 55,
    uw_or_delta_r: 1.15,
    catalog_source: 'Catalogue Deceuninck Pro 2025',
    okf_file: 'data/okf/products/pvc-fen-conf-04.md',
  },
  {
    id: 'BOIS-FEN-CHENE-06',
    category: 'Fenêtres Bois',
    supplier: 'Atelier Michel (Fabrication)',
    designation: "Fenêtre bois Chêne de France à l'ancienne gueule-de-loup",
    standard_dimensions: '135 x 100 cm',
    purchase_price_ht: 720,
    margin_coeff: 1.6,
    sale_price_ht: 1152,
    install_hours: 3.5,
    hourly_rate_ht: 60,
    uw_or_delta_r: 1.3,
    catalog_source: 'Fiche Atelier Fabrication Interne 2025',
    okf_file: 'data/okf/products/bois-fen-chene-06.md',
  },
  {
    id: 'VR-ELEC-SOMFY-09',
    category: 'Volets Roulants',
    supplier: 'Somfy / Bubendorff',
    designation: 'Volet roulant motorisé radio io caisson bloc-baie',
    standard_dimensions: '215 x 210 cm',
    purchase_price_ht: 490,
    margin_coeff: 1.45,
    sale_price_ht: 710.5,
    install_hours: 2.0,
    hourly_rate_ht: 55,
    uw_or_delta_r: 0.25,
    catalog_source: 'Tarif Motorisation Io 2025',
    okf_file: 'data/okf/products/vr-elec-somfy-09.md',
  },
  {
    id: 'VR-SOLAIRE-BUB-08',
    category: 'Volets Roulants',
    supplier: 'Bubendorff',
    designation: 'Volet roulant solaire ID4 autonome alu extrudé',
    standard_dimensions: '120 x 120 cm',
    purchase_price_ht: 360,
    margin_coeff: 1.45,
    sale_price_ht: 522,
    install_hours: 1.5,
    hourly_rate_ht: 55,
    uw_or_delta_r: 0.22,
    catalog_source: 'Tarif Bubendorff Solaire 2025',
    okf_file: 'data/okf/products/vr-solaire-bub-08.md',
  },
  {
    id: 'AGENC-DRESSING-10',
    category: 'Agencement sur mesure',
    supplier: 'Atelier Michel (Fabrication)',
    designation: 'Dressing sur mesure mélaminé Egger 19mm avec penderie',
    standard_dimensions: '250 x 200 cm',
    purchase_price_ht: 1250,
    margin_coeff: 1.65,
    sale_price_ht: 2062.5,
    install_hours: 7.0,
    hourly_rate_ht: 60,
    uw_or_delta_r: null,
    catalog_source: 'Barème Agencement Interne 2025',
    okf_file: 'data/okf/products/agenc-dressing-10.md',
  },
]

export const OKF_RULES: OkfRule[] = [
  {
    id: 'RGE-BAIE-02',
    category_rule: 'Eligibilité RGE Baies Coulissantes',
    trigger_condition: 'Remplacement baies vitrées coulissantes alu/PVC dans logement > 2 ans avec Uw <= 1.40 W/m²K',
    threshold_text: '<= 1.40 W/m²K',
    tva_rate: 5.5,
    labor_surcharge_pct: 0,
    mandatory_mention: 'Pose de baies vitrées performantes Uw <= 1.4 W/m²K - Eligible MaPrimeRénov & CEE - Qualification RGE Qualibat 3511',
    regulatory_source: 'Arrêté du 17 novembre 2020 modifié 2026',
    okf_file: 'data/okf/rules/rge-baie-02.md',
  },
  {
    id: 'RGE-FEN-01',
    category_rule: 'Eligibilité RGE Fenêtres',
    trigger_condition: 'Remplacement fenêtres ou portes-fenêtres dans logement > 2 ans avec Uw <= 1.30 W/m²K et Sw >= 0.3',
    threshold_text: '<= 1.30 W/m²K',
    tva_rate: 5.5,
    labor_surcharge_pct: 0,
    mandatory_mention: 'Fourniture et pose de fenêtres certifiées RGE - Uw <= 1.3 W/m²K, Sw >= 0.3 - TVA 5,5% art. 278-0 bis A du CGI',
    regulatory_source: 'CGI Art. 278-0 bis A / CITE-MaPrimeRénov 2026',
    okf_file: 'data/okf/rules/rge-fen-01.md',
  },
  {
    id: 'RGE-VOLET-04',
    category_rule: 'Eligibilité Volets Isolants',
    trigger_condition: 'Volets isolants battants ou roulants avec résistance thermique additionnelle Delta R > 0.22 m²K/W',
    threshold_text: 'Delta R > 0.22 m²K/W',
    tva_rate: 5.5,
    labor_surcharge_pct: 0,
    mandatory_mention: 'Volets roulants isolants Delta R > 0.22 m²K/W - TVA 5,5% - Conforme réglementation thermique',
    regulatory_source: 'CGI Annexe 4 Art. 18 bis',
    okf_file: 'data/okf/rules/rge-volet-04.md',
  },
  {
    id: 'TVA-NEUF-AGENC-06',
    category_rule: 'TVA Taux Normal 20%',
    trigger_condition: 'Logement de moins de 2 ans, locaux professionnels ou agencement mobilier pur (dressings, meubles sur mesure)',
    threshold_text: 'Non applicable',
    tva_rate: 20,
    labor_surcharge_pct: 0,
    mandatory_mention: "Prestation d'agencement intérieur sur mesure / travaux neufs - TVA au taux normal de 20%",
    regulatory_source: 'CGI Art. 256 et 278',
    okf_file: 'data/okf/rules/tva-neuf-agenc-06.md',
  },
  {
    id: 'TVA-RENO-STD-05',
    category_rule: 'TVA Rénovation Non-RGE',
    trigger_condition: "Travaux d'amélioration, transformation ou aménagement dans logement > 2 ans ne répondant pas aux critères RGE",
    threshold_text: 'Non requis',
    tva_rate: 10,
    labor_surcharge_pct: 0,
    mandatory_mention: "Travaux d'amélioration de l'habitat achevé depuis plus de 2 ans - TVA intermédiaire à 10% selon art. 279-0 bis du CGI",
    regulatory_source: 'CGI Art. 279-0 bis',
    okf_file: 'data/okf/rules/tva-reno-std-05.md',
  },
]

export const OKF_AGREEMENTS: OkfAgreement[] = [
  {
    id: 'k-line',
    supplier: 'K-Line',
    active: true,
    discount_pct: 8,
    end_date: '2026-12-31',
    note: 'Accord-cadre actif sur gammes aluminium K-Line.',
    okf_file: 'data/okf/agreements/k-line.md',
  },
  {
    id: 'deceuninck',
    supplier: 'Deceuninck',
    active: true,
    discount_pct: 5,
    end_date: '2026-12-31',
    note: 'Accord-cadre actif sur menuiseries PVC.',
    okf_file: 'data/okf/agreements/deceuninck.md',
  },
  {
    id: 'millet_portes_fen_tres',
    supplier: 'Millet Portes & Fenêtres',
    active: false,
    discount_pct: 0,
    end_date: '2026-06-30',
    note: "DONNÉES DE DÉMO — accord expiré, sert à montrer l'alerte hors accord.",
    okf_file: 'data/okf/agreements/millet_portes_fen_tres.md',
  },
]

export const SNAPSHOT_KPIS: KpiSummary = {
  ca_signe_ht: 148250,
  ca_facture_compta_ht: 124680,
  devis_total: 98,
  devis_signes: 49,
  devis_en_attente: 18,
  ca_attente_ht: 48400,
  taux_signature_pct: 50.0,
  pose_heures_prevues: 386,
  pose_heures_reelles: 483,
  pose_depassement_heures: 97,
  pose_chantiers_depasses: 42,
  marge_moyenne_reelle_pct: 34.2,
  alertes_actives: 5,
  monthly_series: [
    { month: 'Janvier', signe_ht: 22400, facture_ht: 18900 },
    { month: 'Février', signe_ht: 25100, facture_ht: 21200 },
    { month: 'Mars', signe_ht: 29800, facture_ht: 24600 },
    { month: 'Avril', signe_ht: 21900, facture_ht: 19400 },
    { month: 'Mai', signe_ht: 26450, facture_ht: 22380 },
    { month: 'Juin', signe_ht: 22600, facture_ht: 18200 },
  ],
}

export const SNAPSHOT_ALERTS: AlertItem[] = [
  {
    id: 1,
    category: 'TVA & RGE',
    severity: 'critical',
    title: 'Attestation TVA 5,5 % manquante · Mme Bertrand-Lemoine',
    detail: 'Logement > 2 ans déclaré mais attestation Cerfa non jointe au dossier (15 682 € HT).',
    source_ref: 'Devis B2C',
    metric_value: '15 682 €',
  },
  {
    id: 2,
    category: 'Marges & Factures',
    severity: 'warning',
    title: "Hausse tarif fournisseur +9,8 % · Facture FA5369 (MENUIZ'OUEST)",
    detail: 'FEN-ALU-1V facturée 367,68 € HT vs tarif Bruno 334,80 € HT — marge chute de 38,0 % à 31,9 %.',
    source_ref: 'Facture FA5369',
    metric_value: '+9,8 %',
  },
  {
    id: 3,
    category: 'Fournisseurs',
    severity: 'warning',
    title: 'Accord-cadre Millet expiré depuis le 30/06/2026',
    detail: 'Aucune remise applicable automatiquement — tarification standard ou renégociation requise.',
    source_ref: 'data/okf/agreements/millet_portes_fen_tres.md',
    metric_value: 'Expiré',
  },
  {
    id: 4,
    category: 'Chantiers & Poses',
    severity: 'warning',
    title: "+97 h d'écart cumulé sur 42 chantiers de pose",
    detail: 'Les déposes totales non chiffrées (+25 % temps) et accès difficiles expliquent 74 % des dérives.',
    source_ref: 'Planning Poses S01–S35',
    metric_value: '+97 h',
  },
  {
    id: 5,
    category: 'Comptabilité',
    severity: 'info',
    title: 'Doublons & avoirs FEC à rapprocher (export cabinet)',
    detail: 'Contrôle croisé Grand Livre / tableau devis à finaliser dans le pipeline ETL (#2).',
    source_ref: 'Grand Livre 2026',
    metric_value: 'À auditer (#2)',
  },
]

export interface QuoteItem {
  id: number
  quote_number: string
  quote_date: string
  client_name: string
  city: string
  object_summary: string
  total_ht: number
  total_ttc: number | null
  tva_rate: number | null
  gross_margin_pct: number | null
  status: string
  follow_up?: string
  remark?: string
}

export interface InstallationItem {
  id: number
  week: string
  day_of_week: string
  team: string
  client_name: string
  city: string
  work_item: string
  planned_hours: number
  actual_hours: number | null
  overrun_hours: number | null
  note: string
}

export interface InvoiceLineItem {
  id?: number
  invoice_number?: string
  raw_ref?: string
  canonical_ref: string
  designation: string
  quantity: number
  invoiced_pu_ht: number
  bruno_pu_ht: number | null
  drift_pct: number | null
  real_margin_pct: number | null
}

export interface InvoiceItem {
  invoice_number: string
  supplier: string
  invoice_date: string
  total_ht: number
  total_ttc: number
  payment_note: string
  scan_filename?: string
  max_drift_pct: number
  lines: InvoiceLineItem[]
}

export const SNAPSHOT_QUOTES: QuoteItem[] = [
  {
    id: 1,
    quote_number: 'DEV-2026-0041',
    quote_date: '2026-06-12',
    client_name: 'M. et Mme Gaudin',
    city: 'Les Ponts-de-Cé',
    object_summary: '1× Baie alu RAL 7016 + 1× Fenêtre PVC 2V + 3× VR Somfy',
    total_ht: 4895.0,
    total_ttc: 5164.23,
    tva_rate: 5.5,
    gross_margin_pct: 35.4,
    status: 'envoye',
  },
  {
    id: 2,
    quote_number: 'DEV-2026-0038',
    quote_date: '2026-06-08',
    client_name: 'Mme Bertrand-Lemoine',
    city: 'Angers',
    object_summary: '6× Fenêtre PVC confort + 2× Baies coulissantes alu',
    total_ht: 15682.0,
    total_ttc: 16544.51,
    tva_rate: 5.5,
    gross_margin_pct: 36.1,
    status: 'relance',
  },
  {
    id: 3,
    quote_number: 'DEV-2026-0034',
    quote_date: '2026-05-28',
    client_name: 'SCI Les Tilleuls',
    city: 'Beaucouzé',
    object_summary: '3× Baie alu logement + 2× Dressing sur-mesure agencement',
    total_ht: 9410.0,
    total_ttc: 10722.1,
    tva_rate: null,
    gross_margin_pct: 34.8,
    status: 'signe',
  },
  {
    id: 4,
    quote_number: 'DEV-2026-0029',
    quote_date: '2026-05-19',
    client_name: 'M. Delacroix',
    city: 'Cholet',
    object_summary: '4× Fenêtre bois chêne + dépose totale (trajet > 45 min)',
    total_ht: 6120.0,
    total_ttc: 6456.6,
    tva_rate: 5.5,
    gross_margin_pct: 31.2,
    status: 'signe',
  },
]

export const SNAPSHOT_INSTALLATIONS: InstallationItem[] = [
  {
    id: 1,
    week: 'S24',
    day_of_week: 'Mardi',
    team: 'Équipe A (Kévin & Léo)',
    client_name: 'M. Delacroix',
    city: 'Cholet',
    work_item: '4× Fenêtre bois chêne (dépose totale)',
    planned_hours: 14.0,
    actual_hours: 18.5,
    overrun_hours: 4.5,
    note: 'Dormant ancien scellé + trajet 62 min',
  },
  {
    id: 2,
    week: 'S24',
    day_of_week: 'Jeudi',
    team: 'Équipe B (Thomas & Lucas)',
    client_name: 'SCI Les Tilleuls',
    city: 'Beaucouzé',
    work_item: '3× Baie alu RAL 7016 + 2× Dressing',
    planned_hours: 16.0,
    actual_hours: 16.0,
    overrun_hours: 0.0,
    note: 'Conforme au temps prévu',
  },
  {
    id: 3,
    week: 'S25',
    day_of_week: 'Lundi',
    team: 'Équipe A (Kévin & Léo)',
    client_name: 'Mme Renaud',
    city: 'Angers (hyper-centre)',
    work_item: '5× Fenêtre PVC 2V · 3e étage sans ascenseur',
    planned_hours: 12.0,
    actual_hours: 15.0,
    overrun_hours: 3.0,
    note: 'Accès étroit + portage 3 étages non prévu initialement',
  },
]

export const SNAPSHOT_INVOICES: InvoiceItem[] = [
  {
    invoice_number: 'FA5369',
    supplier: "MENUIZ'OUEST",
    invoice_date: '2026-04-27',
    total_ht: 9818.19,
    total_ttc: 11781.83,
    payment_note: 'voir avoir',
    scan_filename: 'scan_DOC_20260452.jpg',
    max_drift_pct: 9.8,
    lines: [
      {
        canonical_ref: 'FEN-ALU-1V',
        designation: 'Fenêtre alu 1 vantail',
        quantity: 2,
        invoiced_pu_ht: 367.68,
        bruno_pu_ht: 334.8,
        drift_pct: 9.8,
        real_margin_pct: 31.9,
      },
      {
        canonical_ref: 'PF-PVC',
        designation: 'Porte-fenêtre PVC',
        quantity: 8,
        invoiced_pu_ht: 567.58,
        bruno_pu_ht: 551.8,
        drift_pct: 2.9,
        real_margin_pct: 36.2,
      },
    ],
  },
  {
    invoice_number: '2026/5758',
    supplier: 'KPRO Menuiseries',
    invoice_date: '2026-09-01',
    total_ht: 7317.1,
    total_ttc: 8780.52,
    payment_note: 'payé chq 12/03',
    scan_filename: 'scan_Numerisation_20260695.jpg',
    max_drift_pct: 8.7,
    lines: [
      {
        canonical_ref: 'PF-PVC',
        designation: 'Porte-fenêtre PVC',
        quantity: 7,
        invoiced_pu_ht: 600.02,
        bruno_pu_ht: 551.8,
        drift_pct: 8.7,
        real_margin_pct: 32.6,
      },
    ],
  },
  {
    invoice_number: 'FA9615',
    supplier: 'FENÊTRALU SAS',
    invoice_date: '2026-09-26',
    total_ht: 5637.37,
    total_ttc: 6764.84,
    payment_note: 'voir avoir',
    scan_filename: 'scan_IMG_20260256.jpg',
    max_drift_pct: 3.8,
    lines: [
      {
        canonical_ref: 'PF-PVC',
        designation: 'Porte-fenêtre PVC',
        quantity: 6,
        invoiced_pu_ht: 572.65,
        bruno_pu_ht: 551.8,
        drift_pct: 3.8,
        real_margin_pct: 35.6,
      },
    ],
  },
]

export function resolveOkfRuleLocal(
  productRef: string,
  buildingOver2y: boolean,
  isCommercialLocal: boolean,
): { rge_tva: RuleResolution; agreement: SupplierAgreementStatus | null } {
  const prod = OKF_PRODUCTS.find((p) => p.id === productRef)
  const category = prod?.category ?? 'Fenêtres'
  const uw = prod?.uw_or_delta_r ?? null
  const warnings: string[] = []

  let ruleCode = 'TVA-RENO-STD-05'
  let eligible = false

  if (isCommercialLocal || category.toLowerCase().includes('agencement') || !buildingOver2y) {
    ruleCode = 'TVA-NEUF-AGENC-06'
    eligible = false
  } else {
    const catL = category.toLowerCase()
    if (catL.includes('baie')) {
      eligible = uw !== null && uw <= 1.4
      ruleCode = eligible ? 'RGE-BAIE-02' : 'TVA-RENO-STD-05'
    } else if (catL.includes('volet')) {
      eligible = uw !== null && uw > 0.22
      if (uw === 0.22) {
        warnings.push(
          `${productRef} : ΔR = 0,22 m²K/W exactement égal au seuil (RGE-VOLET-04 exige strictement > 0,22).`,
        )
      }
      ruleCode = eligible ? 'RGE-VOLET-04' : 'TVA-RENO-STD-05'
    } else {
      eligible = uw !== null && uw <= 1.3
      ruleCode = eligible ? 'RGE-FEN-01' : 'TVA-RENO-STD-05'
    }
  }

  const rule = OKF_RULES.find((r) => r.id === ruleCode)
  const tvaRate = rule?.tva_rate ?? (ruleCode === 'TVA-NEUF-AGENC-06' ? 20 : 10)
  const source = rule?.regulatory_source ?? 'CGI Art. 278-0 bis A'
  const okfSource = rule?.okf_file ?? `data/okf/rules/${ruleCode.toLowerCase()}.md`
  const agr = prod
    ? OKF_AGREEMENTS.find((a) => prod.supplier.toLowerCase().includes(a.supplier.toLowerCase()))
    : undefined

  return {
    rge_tva: {
      product_ref: productRef,
      rule_code: ruleCode,
      tva_rate: tvaRate,
      eligible_rge: eligible,
      mandatory_mention: rule?.mandatory_mention ?? '',
      regulatory_source: source,
      okf_source: okfSource,
      proof_chain: `${productRef} (${category}, perf=${uw ?? 'N/A'}) -> ${ruleCode} (TVA ${tvaRate.toFixed(1)} %, source: ${source} | ${okfSource})`,
      warnings,
    },
    agreement: agr
      ? {
          supplier: agr.supplier,
          active: agr.active,
          discount_pct: agr.discount_pct,
          end_date: agr.end_date,
          status_label: agr.active ? `Actif (-${agr.discount_pct} %, fin ${agr.end_date})` : `EXPIRÉ (${agr.end_date})`,
          alert: agr.active ? null : `Accord-cadre ${agr.supplier} expiré le ${agr.end_date}.`,
        }
      : null,
  }
}

export function generateSnapshotCypher(): string {
  const lines = ['// Seed Neo4j généré depuis les 16 fiches OKF (data/okf/) — Issue #3 (Harald)']
  for (const r of OKF_RULES) {
    lines.push(`MERGE (r:RegleRGE {id: '${r.id}'}) SET r.tva_rate = ${r.tva_rate};`)
  }
  for (const p of OKF_PRODUCTS) {
    lines.push(
      `MERGE (p:Produit {id: '${p.id}'}) SET p.sale_price_ht = ${p.sale_price_ht} MERGE (c:Categorie {name: '${p.category}'}) MERGE (p)-[:APPARTIENT_A]->(c);`,
    )
  }
  return lines.join('\n')
}
