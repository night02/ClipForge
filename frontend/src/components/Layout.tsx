import { NavLink, Outlet } from 'react-router-dom'
import WhatsNew from './WhatsNew'
import {
  LayoutDashboard, PlusSquare, Video, Scissors, Film, Radio, Share2, CalendarClock, Users, Library, Settings, Activity
} from 'lucide-react'

const nav = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/new', label: 'Novo projeto', icon: PlusSquare },
  { to: '/videos', label: 'Meus vídeos', icon: Video },
  { to: '/clips', label: 'Cortes gerados', icon: Scissors },
  { to: '/batch', label: 'Processamento em lote', icon: Activity },
  { to: '/editor', label: 'Editor', icon: Film },
  { to: '/lives', label: 'Lives', icon: Radio },
  { to: '/publish', label: 'Publicações', icon: Share2 },
  { to: '/schedule', label: 'Agendamentos', icon: CalendarClock },
  { to: '/creators', label: 'Criadores', icon: Users },
  { to: '/library', label: 'Biblioteca de mídia', icon: Library },
  { to: '/settings', label: 'Configurações', icon: Settings },
]

export default function Layout() {
  return (
    <div className="min-h-screen flex bg-transparent text-gray-100">
      <aside className="w-[260px] shrink-0 border-r border-border/80 bg-[#090F1D]/80 backdrop-blur-md p-4 flex flex-col gap-4">
        <div className="px-2 py-2">
          <div className="flex items-center gap-2">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-accent to-accent2 grid place-items-center shadow-glow">
              <Scissors size={18} />
            </div>
            <div>
              <div className="font-semibold tracking-tight text-lg leading-none">ClipForge</div>
              <div className="text-xs text-gray-400">Edição automática com IA</div>
            </div>
          </div>
        </div>
        <nav className="flex-1 space-y-1 overflow-auto pr-1">
          {nav.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm transition border ${
                    isActive
                      ? 'bg-accent/15 border-accent/40 text-white'
                      : 'border-transparent text-gray-300 hover:bg-white/5 hover:border-border/70'
                  }`
                }
              >
                <Icon size={17} />
                <span>{item.label}</span>
              </NavLink>
            )
          })}
        </nav>
        <div className="rounded-xl border border-border/70 bg-panel/60 p-3 text-xs text-gray-400">
          <div className="flex items-center gap-2 text-gray-300 mb-1"><Activity size={14}/> Status local</div>
          Backend em <span className="text-gray-200">127.0.0.1:8765</span>
        </div>
      </aside>
      <main className="flex-1 min-w-0">
        <div className="p-6 md:p-8 max-w-[1600px] mx-auto">
          <Outlet />
        </div>
        <WhatsNew />
      </main>
    </div>
  )
}
