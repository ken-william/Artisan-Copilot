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
          className="fixed inset-0 z-30 bg-black/40 print:hidden lg:hidden"
          onClick={onCloseMobile}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-60 shrink-0 flex-col border-r border-black/15 bg-sidebar text-white transition-transform duration-200 print:hidden lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-5">
          <div className="flex items-center gap-3">
            <span className="flex h-8 w-8 items-center justify-center rounded-md border border-brand/40 bg-brand/15 font-heading text-xs font-bold tracking-wider text-brand">
              AM
            </span>
            <div>
              <span className="block font-heading text-[14.5px] font-semibold tracking-tight text-white">
                Les Ateliers Michel
              </span>
              <span className="block text-[10.5px] font-medium tracking-wide text-[#9C978F]">
                Menuiserie RGE
              </span>
            </div>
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

        <nav className="flex-1 space-y-1 px-3 py-5">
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
                className={`flex w-full items-center gap-3 rounded-md border-l-2 px-3 py-2.5 text-left text-[13.5px] font-medium transition-colors ${
                  active
                    ? 'border-brand bg-white/10 text-white'
                    : 'border-transparent text-[#B8B4AE] hover:bg-white/5 hover:text-white'
                }`}
              >
                <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-brand' : 'text-[#9C978F]'}`} />
                <span>{label}</span>
              </button>
            )
          })}

          <div className="my-3 border-t border-white/10 pt-3">
            <button
              id="nav-settings"
              type="button"
              onClick={() => {
                onSelectTab('settings')
                onCloseMobile()
              }}
              className={`flex w-full items-center gap-3 rounded-md border-l-2 px-3 py-2.5 text-left text-[13.5px] font-medium transition-colors ${
                activeTab === 'settings'
                  ? 'border-brand bg-white/10 text-white'
                  : 'border-transparent text-[#B8B4AE] hover:bg-white/5 hover:text-white'
              }`}
            >
              <Settings
                className={`h-4 w-4 shrink-0 ${activeTab === 'settings' ? 'text-brand' : 'text-[#9C978F]'}`}
              />
              <span>Paramètres &amp; aide</span>
            </button>
          </div>
        </nav>

        <div className="border-t border-white/10 px-4 py-4 text-xs">
          <div className="mb-3 flex items-center gap-2 rounded-md border border-white/10 bg-white/5 px-2.5 py-1.5 text-[11.5px] text-white/85">
            <span
              className={`h-2 w-2 rounded-full ${
                mode === 'api' ? 'bg-emerald-400' : 'bg-amber-400'
              }`}
            />
            <span>{mode === 'api' ? 'Copilote connecté' : 'Mode démo OKF'}</span>
          </div>
          <p className="text-[11.5px] text-[#9C978F]">Le Lion-d&apos;Angers (49)</p>
          <div className="mt-2.5 flex items-center gap-2.5">
            <div className="flex h-7 w-7 items-center justify-center rounded-md border border-brand/30 bg-brand/15 text-xs font-semibold text-brand">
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
