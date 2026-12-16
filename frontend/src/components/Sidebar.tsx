import {
  FileText,
  Hammer,
  Home,
  Receipt,
  ShieldCheck,
  X,
} from 'lucide-react'
import type { DataSourceMode } from '../lib/api'

export type NavTab = 'home' | 'quotes' | 'sites' | 'invoices' | 'rules'

interface SidebarProps {
  activeTab: NavTab
  onSelectTab: (tab: NavTab) => void
  mode: DataSourceMode
  mobileOpen: boolean
  onCloseMobile: () => void
}

const NAV_ITEMS: { id: NavTab; label: string; icon: typeof Home }[] = [
  { id: 'home', label: 'Accueil', icon: Home },
  { id: 'quotes', label: 'Mes devis', icon: FileText },
  { id: 'sites', label: 'Chantiers & poses', icon: Hammer },
  { id: 'invoices', label: 'Tarifs & factures', icon: Receipt },
  { id: 'rules', label: 'Règles & transparence', icon: ShieldCheck },
]

export function Sidebar({
  activeTab,
  onSelectTab,
  mode,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/40 lg:hidden"
          onClick={onCloseMobile}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-60 flex-col bg-sidebar text-white transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-5">
          <div className="flex items-center gap-2.5">
            <span className="font-heading text-lg font-bold tracking-tight text-brand">AM</span>
            <span className="font-heading text-[15px] font-semibold tracking-tight text-white">
              Les Ateliers Michel
            </span>
          </div>
          <button
            type="button"
            aria-label="Fermer le menu"
            onClick={onCloseMobile}
            className="rounded p-1 text-white/70 hover:bg-white/10 lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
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
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-[13.5px] font-medium transition-colors ${
                  active
                    ? 'bg-white/12 text-white shadow-sm'
                    : 'text-[#B8B4AE] hover:bg-white/6 hover:text-white'
                }`}
              >
                <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-brand' : 'text-[#9C978F]'}`} />
                <span>{label}</span>
              </button>
            )
          })}
        </nav>

        <div className="border-t border-white/10 px-4 py-4 text-xs">
          <div className="mb-3 flex items-center gap-2 rounded-md bg-white/5 px-2.5 py-1.5 text-[11.5px] text-white/80">
            <span
              className={`h-2 w-2 rounded-full ${
                mode === 'api' ? 'bg-emerald-400' : 'bg-amber-400'
              }`}
            />
            <span>{mode === 'api' ? 'Copilote connecté' : 'Mode démo OKF'}</span>
          </div>
          <p className="text-[11.5px] text-[#9C978F]">Le Lion-d&apos;Angers (49)</p>
          <div className="mt-2.5 flex items-center gap-2.5">
            <div className="flex h-7 w-7 items-center justify-center rounded-full bg-brand/20 text-xs font-semibold text-brand">
              BL
            </div>
            <div>
              <p className="text-[12.5px] font-medium text-white">Bruno</p>
              <p className="text-[11px] text-[#9C978F]">Dirigeant · Menuiserie RGE</p>
            </div>
          </div>
        </div>
      </aside>
    </>
  )
}
