import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Button, Card, CardHeader } from '../components/ui'

export default function Clips() {
  const [clips, setClips] = useState<any[]>([])
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState<number | null>(null)

  async function load() {
    try { setClips(await api.getClips()); setErr(null) }
    catch (e: any) { setErr(e.message) }
  }
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t) }, [])

  async function render(id: number) {
    setBusy(id)
    try { await api.renderClip(id); await load() }
    catch (e: any) { setErr(e.message) }
    finally { setBusy(null) }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Cortes gerados</h1>
        <p className="text-gray-400 mt-1">Sugestões da IA e clipes renderizados. Renderização real via FFmpeg.</p>
      </div>
      {err && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{err}</div>}
      <Card>
        <CardHeader title="Clipes" subtitle="Sugestões, status e exportação" />
        <div className="p-4 space-y-3">
          {clips.length === 0 && <div className="text-sm text-gray-400">Nenhum corte ainda. Crie um projeto, importe vídeo e gere cortes.</div>}
          {clips.map(c => (
            <div key={c.id} className="p-4 rounded-xl border border-border/60 bg-white/[0.02] flex flex-col md:flex-row md:items-center gap-3 justify-between">
              <div className="min-w-0">
                <div className="font-medium text-white truncate">{c.title} <span className="text-gray-500 text-xs">#{c.id}</span></div>
                <div className="text-xs text-gray-400 mt-0.5">{c.start_sec?.toFixed?.(2)}s - {c.end_sec?.toFixed?.(2)}s • score {c.score ?? '-'} • {c.aspect}</div>
                {c.rationale && <div className="text-xs text-gray-500 mt-1 line-clamp-2">{c.rationale}</div>}
                {c.output_path && <div className="text-xs text-emerald-300/80 mt-1 break-all">{c.output_path}</div>}
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <Badge tone={c.status === 'ready' ? 'ok' : c.status === 'failed' ? 'err' : 'default'}>{c.status}</Badge>
                <Button variant="ghost" onClick={() => render(c.id)} disabled={busy === c.id || c.status === 'rendering'}>{busy === c.id ? 'Renderizando...' : 'Renderizar'}</Button>
                {c.output_path && <a className="text-sm px-3 py-2 rounded-xl bg-white/5 border border-border/70 hover:bg-white/10" href={`/api/media/file?path=${encodeURIComponent(c.output_path)}`} target="_blank">Abrir</a>}
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  )
}
