import { useEffect, useState } from 'react'
import { CheckCircle2, Info, X, XCircle } from 'lucide-react'
import { dismissToast, getToasts, subscribeToasts, type Toast } from '../lib/toast'

const ICONS = {
  success: <CheckCircle2 size={18} className="text-emerald-400 shrink-0" />,
  error: <XCircle size={18} className="text-red-400 shrink-0" />,
  info: <Info size={18} className="text-accent shrink-0" />,
} as const

export default function Toaster() {
  const [items, setItems] = useState<Toast[]>(getToasts())

  useEffect(() => subscribeToasts(setItems), [])

  if (items.length === 0) return null

  return (
    <div className="fixed bottom-4 right-4 z-[100] flex flex-col gap-2 w-[min(92vw,380px)]" aria-live="polite" aria-atomic="false">
      {items.map((t) => (
        <div
          key={t.id}
          role="status"
          className={`flex items-start gap-3 rounded-xl border p-3 shadow-2xl backdrop-blur-md bg-[#0D1424]/95 ${
            t.kind === 'success' ? 'border-emerald-500/30' : t.kind === 'error' ? 'border-red-500/30' : 'border-border/80'
          }`}
        >
          <span className="mt-0.5">{ICONS[t.kind]}</span>
          <div className="flex-1 min-w-0">
            <div className="text-sm text-gray-100">{t.text}</div>
          </div>
          <button
            onClick={() => dismissToast(t.id)}
            aria-label="Fechar notificação"
            className="text-gray-500 hover:text-gray-300 transition shrink-0"
          >
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  )
}
