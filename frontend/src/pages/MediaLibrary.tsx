import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Button, Card, CardHeader } from '../components/ui'
import { Skeleton } from '../components/ui'
import { toast } from '../lib/toast'

export default function MediaLibrary() {
  const [items, setItems] = useState<any[]>([])
  const [filter, setFilter] = useState<'all' | 'video' | 'image' | 'audio'>('all')
  const [loading, setLoading] = useState(true)
  const [err, setErr] = useState<string | null>(null)
  const [preview, setPreview] = useState<any>(null)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [deleting, setDeleting] = useState(false)

  async function load() {
    setLoading(true)
    try {
      const r = await api.getMediaLibrary()
      setItems(r.items || [])
      setErr(null)
    } catch (e: any) { setErr(e.message) }
    finally { setLoading(false) }
  }
  useEffect(() => { load() }, [])

  const filtered = filter === 'all' ? items : items.filter(i => i.kind === filter)

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Biblioteca de mídia</h1>
        <p className="text-gray-400 mt-1">Arquivos gerados e armazenados localmente.</p>
      </div>
      {err && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{err}</div>}

      <div className="flex items-center gap-2 flex-wrap">
        {(['all', 'video', 'image', 'audio'] as const).map(k => (
          <button
            key={k}
            onClick={() => setFilter(k)}
            className={`px-3 py-1.5 rounded-lg text-xs border transition ${filter === k ? 'border-accent/50 bg-accent/15 text-white' : 'border-border/70 bg-white/5 text-gray-300 hover:bg-white/10'}`}
          >
            {k === 'all' ? 'Todos' : k === 'video' ? 'Vídeos' : k === 'image' ? 'Imagens' : 'Áudios'}
          </button>
        ))}
        <div className="flex-1" />
        <Button variant="ghost" onClick={() => setSelected(new Set(filtered.map(i => i.path)))} className="text-xs">Selecionar todos</Button>
        <Button variant="ghost" onClick={() => setSelected(new Set())} className="text-xs">Limpar seleção</Button>
        <Button variant="ghost" disabled={selected.size === 0 || deleting} onClick={async () => {
          if (!confirm(`Excluir ${selected.size} arquivo(s)?`)) return
          setDeleting(true)
          try {
            for (const p of selected) await api.deleteMediaFile(p)
            setSelected(new Set())
            await load()
            toast.success('Arquivos excluídos.')
          } catch (e: any) { setErr(e.message); toast.error(e.message || 'Falha ao excluir') }
          finally { setDeleting(false) }
        }} className="text-xs text-red-300">
          {deleting ? 'Excluindo...' : `Excluir selecionados (${selected.size})`}
        </Button>
        <Button variant="ghost" onClick={load} className="text-xs">Atualizar</Button>
      </div>

      {loading ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="aspect-video" />)}
        </div>
      ) : filtered.length === 0 ? (
        <Card className="p-8 text-center text-sm text-gray-400">Nenhum arquivo encontrado.</Card>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {filtered.map(it => (
            <div
              key={it.path}
              className={`text-left rounded-xl border overflow-hidden transition ${selected.has(it.path) ? 'border-accent/60 bg-accent/10' : 'border-border/60 bg-white/[0.02] hover:border-accent/40'}`}
            >
              <div className="relative">
                <input
                  type="checkbox"
                  checked={selected.has(it.path)}
                  onChange={e => {
                    const s = new Set(selected)
                    if (e.target.checked) s.add(it.path); else s.delete(it.path)
                    setSelected(s)
                  }}
                  className="absolute top-2 left-2 z-10 rounded border-border/80 bg-[#0B1222] text-accent"
                  aria-label={`Selecionar ${it.path}`}
                />
                <button onClick={() => setPreview(it)} className="w-full">
                  <div className="aspect-video bg-black grid place-items-center overflow-hidden">
                    {it.kind === 'image' ? (
                      <img src={it.url} alt="" className="w-full h-full object-cover" onError={e => { (e.target as HTMLImageElement).style.display = 'none' }} />
                    ) : it.kind === 'video' ? (
                      <video src={it.url} className="w-full h-full object-cover" muted preload="metadata" />
                    ) : (
                      <Badge>{it.kind}</Badge>
                    )}
                  </div>
                </button>
              </div>
              <div className="p-2">
                <div className="text-xs text-white truncate">{it.path.split('/').pop()}</div>
                <div className="text-[10px] text-gray-500">{(it.size / 1024 / 1024).toFixed(2)} MB</div>
              </div>
            </div>
          ))}
        </div>
      )}

      {preview && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/70 p-6" onClick={() => setPreview(null)}>
          <div className="w-full max-w-3xl rounded-2xl border border-border bg-[#0d1424] p-4" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between mb-3">
              <div className="text-sm text-white truncate">{preview.path}</div>
              <button onClick={() => setPreview(null)} className="text-gray-400 hover:text-gray-200">✕</button>
            </div>
            <div className="aspect-video bg-black rounded-xl overflow-hidden">
              {preview.kind === 'video' ? (
                <video src={preview.url} controls className="w-full h-full" />
              ) : preview.kind === 'image' ? (
                <img src={preview.url} alt="" className="w-full h-full object-contain" />
              ) : (
                <div className="w-full h-full grid place-items-center text-gray-400">Preview indisponível</div>
              )}
            </div>
            <div className="mt-3 text-xs text-gray-400 break-all">{preview.path}</div>
          </div>
        </div>
      )}
    </div>
  )
}
