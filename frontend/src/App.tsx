import { useEffect, useState } from 'react'
import { Menu } from 'lucide-react'
import { Sidebar, type NavTab } from './components/Sidebar'
import {
  SNAPSHOT_ALERTS,
  SNAPSHOT_INVOICES,
  SNAPSHOT_INSTALLATIONS,
  SNAPSHOT_KPIS,
  SNAPSHOT_QUOTES,
  OKF_AGREEMENTS,
  OKF_PRODUCTS,
  OKF_RULES,
  generateSnapshotCypher,
  type OkfAgreement,
  type OkfProduct,
  type OkfRule,
} from './data/okfSnapshot'
import {
  loadCypherSeed,
  loadDashboard,
  loadInstallations,
  loadInvoices,
  loadOkfReferentiel,
  loadQuotes,
  type DataSourceMode,
} from './lib/api'
import { HomePage } from './pages/HomePage'
import { QuotesPage } from './pages/QuotesPage'
import { SitesPage } from './pages/SitesPage'
import { InvoicesPage } from './pages/InvoicesPage'
import { RulesPage } from './pages/RulesPage'
import { SettingsPage } from './pages/SettingsPage'

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('home')
  const [quotesView, setQuotesView] = useState<'atelier' | 'list'>('list')
  const [quotesLaunchKey, setQuotesLaunchKey] = useState(0)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [mode, setMode] = useState<DataSourceMode>('demo')

  const [kpis, setKpis] = useState(SNAPSHOT_KPIS)
  const [alerts, setAlerts] = useState(SNAPSHOT_ALERTS)
  const [quotes, setQuotes] = useState(SNAPSHOT_QUOTES)
  const [installations, setInstallations] = useState(SNAPSHOT_INSTALLATIONS)
  const [invoices, setInvoices] = useState(SNAPSHOT_INVOICES)

  const [okfProducts, setOkfProducts] = useState(OKF_PRODUCTS)
  const [okfRules, setOkfRules] = useState(OKF_RULES)
  const [okfAgreements, setOkfAgreements] = useState(OKF_AGREEMENTS)
  const [cypher, setCypher] = useState(generateSnapshotCypher())

  function handleSelectTab(tab: NavTab) {
    if (tab === 'quotes') {
      setQuotesView('list')
      setQuotesLaunchKey((k) => k + 1)
    }
    setActiveTab(tab)
  }

  function handleOpenNewQuote() {
    setQuotesView('atelier')
    setQuotesLaunchKey((k) => k + 1)
    setActiveTab('quotes')
  }

  async function handleOkfUpdated(next: {
    products: OkfProduct[]
    rules: OkfRule[]
    agreements: OkfAgreement[]
  }) {
    setOkfProducts(next.products)
    setOkfRules(next.rules)
    setOkfAgreements(next.agreements)
    const freshCypher = await loadCypherSeed()
    setCypher(freshCypher)
  }

  useEffect(() => {
    void (async () => {
      const [dash, okf, q, inst, inv] = await Promise.all([
        loadDashboard(),
        loadOkfReferentiel(),
        loadQuotes(),
        loadInstallations(),
        loadInvoices(),
      ])
      setKpis(dash.kpis)
      setAlerts(dash.alerts)
      setMode(dash.mode)
      setOkfProducts(okf.products)
      setOkfRules(okf.rules)
      setOkfAgreements(okf.agreements)
      setCypher(okf.cypher)
      setQuotes(q)
      setInstallations(inst)
      setInvoices(inv)
    })()
  }, [])

  return (
    <div className="flex min-h-screen bg-canvas text-ink">
      <Sidebar
        activeTab={activeTab}
        onSelectTab={handleSelectTab}
        mode={mode}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile header bar */}
        <div className="flex items-center justify-between border-b border-hairline bg-white px-4 py-3 print:hidden lg:hidden">
          <div className="flex items-center gap-2.5">
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-brand text-[11px] font-semibold text-white">
              AM
            </span>
            <span className="text-sm font-medium text-ink">Ateliers Michel</span>
          </div>
          <button
            type="button"
            aria-label="Ouvrir le menu"
            onClick={() => setMobileOpen(true)}
            className="rounded-full border border-hairline p-2 text-ink"
          >
            <Menu className="h-4 w-4" />
          </button>
        </div>

        <main className="flex-1 px-4 py-6 sm:px-8 lg:py-8">
          {activeTab === 'home' && (
            <HomePage
              kpis={kpis}
              alerts={alerts}
              onNavigate={handleSelectTab}
              onNewQuote={handleOpenNewQuote}
            />
          )}
          {activeTab === 'quotes' && (
            <QuotesPage
              quotes={quotes}
              products={okfProducts}
              initialView={quotesView}
              launchKey={quotesLaunchKey}
              onNavigate={handleSelectTab}
            />
          )}
          {activeTab === 'sites' && <SitesPage installations={installations} />}
          {activeTab === 'invoices' && (
            <InvoicesPage invoices={invoices} agreements={okfAgreements} />
          )}
          {activeTab === 'rules' && (
            <RulesPage
              products={okfProducts}
              rules={okfRules}
              agreements={okfAgreements}
              cypher={cypher}
              onOkfUpdated={handleOkfUpdated}
            />
          )}
          {activeTab === 'settings' && <SettingsPage onNavigate={handleSelectTab} />}
        </main>
      </div>
    </div>
  )
}
