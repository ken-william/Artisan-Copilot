import {
  FileText,
  Hammer,
  Home,
  Receipt,
  Settings,
  ShieldCheck,
  X,
} from 'lucide-react'
import type { DataSourceMode } from '../lib/api'

export type NavTab = 'home' | 'quotes' | 'sites' | 'invoices' | 'rules' | 'settings'

interface SidebarProps {
  activeTab: NavTab
  onSelectTab: (tab: NavTab) => void
  mode: DataSourceMode
  mobileOpen: boolean
  onCloseMobile: () => void
}

const ATELIER_ITEMS: { id: NavTab; label: string; icon: typeof Home }[] = [
  { id: 'home', label: 'Accueil', icon: Home },
  { id: 'quotes', label: 'Mes devis', icon: FileText },
  { id: 'sites', label: 'Chantiers & poses', icon: Hammer },
]

const PILOTAGE_ITEMS: { id: NavTab; label: string; icon: typeof Home }[] = [
  { id: 'invoices', label: 'Tarifs & factures', icon: Receipt },
  { id: 'rules', label: 'Règles & transparence', icon: ShieldCheck },
  { id: 'settings', label: 'Paramètres & aide', icon: Settings },
]

export function Sidebar({
  activeTab,
  onSelectTab,
  mode,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  function renderItem({ id, label, icon: Icon }: { id: NavTab; label: string; icon: typeof Home }) {
    const active = activeTab === id
    return (
      <button
        key={id}
        id={`nav-${id}`}
        type="button"
        onClick={() => {
          onSelectTab(id)
          onCloseMobile()
        }}
        className={`flex w-full items-center gap-3 rounded-full px-3.5 py-2 text-left text-[13.5px] font-medium transition-colors ${
          active
            ? 'bg-railActive text-ink'
            : 'text-muted hover:bg-black/[0.04] hover:text-ink'
        }`}
      >
        <Icon
          strokeWidth={1.75}
          className={`h-4 w-4 shrink-0 ${active ? 'text-ink' : 'text-muted'}`}
        />
        <span>{label}</span>
      </button>
    )
  }

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/25 print:hidden lg:hidden"
          onClick={onCloseMobile}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-60 shrink-0 flex-col border-r border-hairline bg-rail text-ink transition-transform duration-200 print:hidden lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between px-4 py-4">
          <button
            type="button"
            onClick={() => {
              onSelectTab('home')
              onCloseMobile()
            }}
            className="flex items-center gap-2.5 text-left"
          >
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-brand text-[11px] font-semibold text-white">
              AM
            </span>
            <span className="text-[14.5px] font-medium tracking-tight text-ink">
              Ateliers Michel
            </span>
          </button>
          <button
            type="button"
            aria-label="Fermer le menu"
            onClick={onCloseMobile}
            className="rounded-full p-1 text-muted hover:bg-black/5 lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-4 px-3 py-2">
          <div>
            <p className="px-3 pb-1 pt-2 text-[11px] font-medium text-muted">Atelier</p>
            <div className="space-y-0.5">{ATELIER_ITEMS.map(renderItem)}</div>
          </div>

          <div>
            <p className="px-3 pb-1 pt-2 text-[11px] font-medium text-muted">Pilotage</p>
            <div className="space-y-0.5">{PILOTAGE_ITEMS.map(renderItem)}</div>
          </div>
        </nav>

        <div className="border-t border-hairline px-4 py-3.5 text-xs">
          <div className="mb-3 flex items-center gap-2 text-xs text-muted">
            <span
              className={`h-2 w-2 rounded-full ${
                mode === 'api' ? 'bg-emerald-500' : 'bg-amber-400'
              }`}
            />
            <span>{mode === 'api' ? 'Copilote connecté' : 'Mode démo OKF'}</span>
          </div>
          <div className="flex items-center gap-2.5">
            <div className="flex h-7 w-7 items-center justify-center rounded-full border border-hairline bg-white text-[11px] font-semibold text-ink">
              BL
            </div>
            <div className="min-w-0">
              <p className="truncate text-[12.5px] font-medium text-ink">Bruno</p>
              <p className="truncate text-[11px] text-muted">Le Lion-d&apos;Angers (49)</p>
            </div>
          </div>
        </div>
      </aside>
    </>
  )
}
