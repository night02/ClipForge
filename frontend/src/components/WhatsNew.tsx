import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Button } from './ui'

type Entry = { version: string; body: string }

export default function WhatsNew() {
  const [entries, setEntries] = useState<Entry[]>([])
  const [version, setVersion] = useState('')

  useEffect(() => {
    let alive = true
    ;(async () => {
      try {
        const [health, notes] = await Promise.all([api.health(), api.getWhatsNew()])
        const current = String(health.version || '')
        const previous = localStorage.getItem('clipforge.lastVersion')
        localStorage.setItem('clipforge.lastVersion', current)
        if (!alive || !previous || previous === current) return
        const relevant: Entry[] = []
        for (const e of (notes.entries || [])) {
          if (e.version === previous) break
          relevant.push(e)
          if (relevant.length >= 3) break
        }
        if (relevant.length) { setEntries(relevant); setVersion(current) }
      } catch { /* offline: nothing to show */ }
    })()
    return () => { alive = false }
  }, [])

  if (!entries.length) return null
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-6">
      <div className="w-full max-w-xl rounded-2xl border border-border bg-[#0d1424] p-6 shadow-2xl">
        <div className="flex items-center justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold text-white">Novidades do ClipForge</h2>
            <p className="text-sm text-gray-400 mt-1">Atualizado para a versão {version}</p>
          </div>
          <Badge>{version}</Badge>
        </div>
        <div className="mt-5 space-y-4 max-h-[55vh] overflow-auto pr-1">
          {entries.map(e => (
            <div key={e.version} className="rounded-xl border border-border/70 bg-white/[0.02] p-4">
              <div className="text-sm font-medium text-accent">v{e.version}</div>
              <pre className="mt-2 whitespace-pre-wrap text-sm text-gray-300 font-sans leading-relaxed">{e.body}</pre>
            </div>
          ))}
        </div>
        <div className="mt-5 flex justify-end">
          <Button onClick={() => setEntries([])}>Entendi</Button>
        </div>
      </div>
    </div>
  )
}

function Badge({ children }: { children: React.ReactNode }) {
  return <span className="rounded-lg border border-accent/40 bg-accent/15 px-2.5 py-1 text-xs text-white">{children}</span>
}
