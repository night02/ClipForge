import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Badge, Button, Card, CardHeader, Skeleton } from '../components/ui'
import { toast } from '../lib/toast'

export default function Videos() {
  const [projects, setProjects] = useState<any[]>([])
  const [videos, setVideos] = useState<any[]>([])
  const [jobs, setJobs] = useState<any[]>([])
  const [error, setError] = useState<string | null>(null)
  const [busyProject, setBusyProject] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)

  async function load() {
    try {
      const [p, v, j] = await Promise.all([api.getProjects(), api.getVideos(), api.getJobs()])
      setProjects(p); setVideos(v); setJobs(j); setError(null)
    } catch (e: any) { setError(e.message) }
    finally { setLoading(false) }
  }
  useEffect(() => { load(); const t = setInterval(load, 4000); return () => clearInterval(t) }, [])

  async function generate(projectId: number) {
    setBusyProject(projectId); setError(null)
    try { await api.generateClips({ project_id: projectId, max_clips: 5, min_duration_sec: 15, max_duration_sec: 60 }); await load(); toast.success('Geração de cortes enfileirada.') }
    catch (e: any) { setError(e.message); toast.error(e.message || 'Falha ao gerar cortes') }
    finally { setBusyProject(null) }
  }

  async function cancelJob(jobId: number) {
    try { await api.cancelJobCooperative(jobId); await load() }
    catch (e: any) { setError(e.message); toast.error(e.message || 'Falha ao cancelar job') }
  }

  const videosByProject = new Map<number, any[]>()
  for (const v of videos) {
    const arr = videosByProject.get(v.project_id) || []
    arr.push(v); videosByProject.set(v.project_id, arr)
  }

  if (loading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-8 w-48" />
        <Card className="p-4 space-y-3">
          {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-20" />)}
        </Card>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Meus vídeos</h1>
        <p className="text-gray-400 mt-1">Projetos, vídeos importados e acionamento do pipeline de cortes.</p>
      </div>
      {error && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{error}</div>}

      <Card>
        <CardHeader title="Projetos e vídeos" subtitle="Gere cortes (transcrição + IA + render do primeiro corte MVP)" />
        <div className="p-4 space-y-3">
          {projects.length === 0 && <div className="text-sm text-gray-400">Nenhum projeto encontrado.</div>}
          {projects.map(p => {
            const pVideos = videosByProject.get(p.id) || []
            const pJobs = jobs.filter(j => j.project_id === p.id).slice(0, 3)
            return (
              <div key={p.id} className="p-4 rounded-xl border border-border/60 bg-white/[0.02] space-y-3">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                  <div>
                    <div className="font-medium text-white">{p.name} <span className="text-gray-500 text-xs">#{p.id}</span></div>
                    <div className="text-xs text-gray-400">{p.source_type} • {p.target_aspect} • {p.language}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={p.status === 'error' ? 'err' : p.status === 'imported' ? 'ok' : 'default'}>{p.status}</Badge>
                    <Button variant="ghost" disabled={busyProject === p.id || pVideos.length === 0} onClick={() => generate(p.id)}>
                      {busyProject === p.id ? 'Enfileirando...' : 'Gerar cortes'}
                    </Button>
                  </div>
                </div>
                <div className="grid md:grid-cols-2 gap-2">
                  <div className="text-xs text-gray-400">
                    <div className="text-gray-300 mb-1">Vídeos</div>
                    {pVideos.length === 0 ? <div>Nenhum vídeo.</div> : pVideos.map(v => (
                      <div key={v.id} className="flex items-center gap-2">
                        {v.thumbnail_path && <img src={`/api/media/file?path=${encodeURIComponent(v.thumbnail_path)}`} alt="" className="w-16 h-10 rounded object-cover bg-white/5" />}
                        <div className="flex-1 min-w-0">
                          <div className="truncate text-gray-300">#{v.id} • {v.original_filename} • {v.duration_sec ? `${v.duration_sec.toFixed(1)}s` : '-'} • {v.status}</div>
                        </div>
                        {v.status === 'ready' && (
                          <button onClick={async () => { try { await api.diarizeTranscript(v.id); setError(null) } catch (e: any) { setError(e.message) } }} className="text-xs text-blue-300 hover:text-blue-200 shrink-0">Diarizar</button>
                        )}
                      </div>
                    ))}
                  </div>
                  <div className="text-xs text-gray-400">
                    <div className="text-gray-300 mb-1">Jobs recentes</div>
                    {pJobs.length === 0 ? <div>Nenhum job.</div> : pJobs.map(j => (
                      <div key={j.id} className="flex items-center justify-between gap-2">
                        <span className="truncate">#{j.id} {j.type} • {j.status} • {Math.round((j.progress||0)*100)}% {j.message ? `• ${j.message}` : ''}</span>
                        {['running', 'queued', 'paused'].includes(j.status) && (
                          <button onClick={() => cancelJob(j.id)} className="text-xs text-red-300 hover:text-red-200 shrink-0">Cancelar</button>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      </Card>
    </div>
  )
}
