import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Button, Card, CardHeader } from '../components/ui'

export default function BatchProcessing() {
  const [batches, setBatches] = useState<any[]>([])
  const [resources, setResources] = useState<any>(null)
  const [err, setErr] = useState<string | null>(null)
  const [expanded, setExpanded] = useState<number | null>(null)
  const [batchDetail, setBatchDetail] = useState<any>(null)

  async function load() {
    try {
      const [b, r] = await Promise.all([api.getBatches(), api.getSystemResources()])
      setBatches(b)
      setResources(r)
      setErr(null)
    } catch (e: any) { setErr(e.message) }
  }
  useEffect(() => { load(); const t = setInterval(load, 3000); return () => clearInterval(t) }, [])

  async function loadDetail(id: number) {
    try { setBatchDetail(await api.getBatch(id)); setExpanded(id) }
    catch (e: any) { setErr(e.message) }
  }

  async function pause(id: number) { try { await api.pauseBatch(id); await load() } catch (e: any) { setErr(e.message) } }
  async function resume(id: number) { try { await api.resumeBatch(id); await load() } catch (e: any) { setErr(e.message) } }
  async function cancel(id: number) { if (!confirm('Cancelar lote?')) return; try { await api.cancelBatch(id); await load() } catch (e: any) { setErr(e.message) } }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Processamento em lote</h1>
        <p className="text-gray-400 mt-1">Fila persistente com progresso, cancelamento cooperativo e recuperação após reinício.</p>
      </div>

      {err && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{err}</div>}

      {resources && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <Card className="p-3">
            <div className="text-xs text-gray-400">CPU</div>
            <div className="text-lg font-semibold text-white">{resources.resources?.cpu_percent ?? '-'}%</div>
          </Card>
          <Card className="p-3">
            <div className="text-xs text-gray-400">RAM</div>
            <div className="text-lg font-semibold text-white">{resources.resources?.ram_percent ?? '-'}%</div>
            <div className="text-xs text-gray-500">{resources.resources?.ram_used_gb}GB / {resources.resources?.ram_total_gb}GB</div>
          </Card>
          <Card className="p-3">
            <div className="text-xs text-gray-400">Storage livre</div>
            <div className="text-lg font-semibold text-white">{resources.storage?.free_gb ?? '-'} GB</div>
          </Card>
          <Card className="p-3">
            <div className="text-xs text-gray-400">Storage usado</div>
            <div className="text-lg font-semibold text-white">{resources.storage?.percent ?? '-'}%</div>
          </Card>
        </div>
      )}

      <Card>
        <CardHeader title="Lotes" subtitle="Criados via API ou programaticamente. Use /api/batches para criar." />
        <div className="p-4 space-y-3">
          {batches.length === 0 && <div className="text-sm text-gray-400">Nenhum lote criado ainda.</div>}
          {batches.map(b => (
            <div key={b.id} className="p-4 rounded-xl border border-border/60 bg-white/[0.02] space-y-2">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                <div>
                  <div className="font-medium text-white">{b.name} <span className="text-gray-500 text-xs">#{b.id}</span></div>
                  <div className="text-xs text-gray-400">{b.completed_items}/{b.total_items} concluídos • {b.failed_items} falhas • {b.canceled_items} cancelados</div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={b.status === 'completed' ? 'ok' : b.status === 'failed' ? 'err' : b.status === 'running' ? 'warn' : 'default'}>{b.status}</Badge>
                  <div className="text-xs text-gray-400 w-12 text-right">{Math.round((b.progress || 0) * 100)}%</div>
                </div>
              </div>
              <div className="h-2 bg-white/5 rounded-full overflow-hidden">
                <div className="h-full bg-gradient-to-r from-accent to-[#9333EA] transition-all" style={{ width: `${Math.round((b.progress || 0) * 100)}%` }} />
              </div>
              <div className="flex gap-2">
                <Button variant="ghost" onClick={() => loadDetail(b.id)} className="text-xs">Ver jobs</Button>
                {b.status === 'running' && <Button variant="ghost" onClick={() => pause(b.id)} className="text-xs">Pausar</Button>}
                {b.status === 'paused' && <Button variant="ghost" onClick={() => resume(b.id)} className="text-xs">Retomar</Button>}
                {['running', 'paused', 'queued'].includes(b.status) && <Button variant="ghost" onClick={() => cancel(b.id)} className="text-xs text-red-300">Cancelar</Button>}
              </div>
              {expanded === b.id && batchDetail && (
                <div className="mt-2 space-y-1 border-t border-border/40 pt-2">
                  {batchDetail.jobs?.map((j: any) => (
                    <div key={j.id} className="text-xs text-gray-400 flex justify-between">
                      <span>#{j.id} {j.type} — {j.stage || '—'} {j.message ? `• ${j.message}` : ''}</span>
                      <span>{Math.round((j.progress || 0) * 100)}% • {j.status}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <CardHeader title="Como criar um lote" subtitle="Via API ou script" />
        <div className="p-4 text-xs text-gray-400 space-y-2">
          <p>Use <code className="text-gray-300">POST /api/batches</code> com body:</p>
          <pre className="bg-[#0B1222] p-3 rounded-lg text-gray-300 overflow-auto">{`{
  "name": "Meu lote",
  "max_concurrent": 1,
  "items": [
    {"type": "generate_clips", "project_id": 1, "video_id": 1, "payload": {"max_clips": 5}},
    {"type": "generate_clips", "project_id": 2, "video_id": 2, "payload": {"max_clips": 3}}
  ]
}`}</pre>
          <p>Jobs são processados com concorrência limitada. Cancelamento interrompe subprocessos FFmpeg/Whisper.</p>
        </div>
      </Card>
    </div>
  )
}
