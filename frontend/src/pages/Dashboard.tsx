import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { Card, CardHeader, StatCard, Badge, Skeleton } from '../components/ui'
import Wizard from './Wizard'

export default function Dashboard() {
  const [health, setHealth] = useState<any>(null)
  const [projects, setProjects] = useState<any[]>([])
  const [jobs, setJobs] = useState<any[]>([])
  const [clips, setClips] = useState<any[]>([])
  const [resources, setResources] = useState<any>(null)
  const [error, setError] = useState<string | null>(null)
  const [showWizard, setShowWizard] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let mounted = true
    async function load() {
      try {
        const [h, p, j, c, r] = await Promise.all([api.health(), api.getProjects(), api.getJobs(), api.getClips(), api.getSystemResources()])
        if (!mounted) return
        setHealth(h); setProjects(p); setJobs(j); setClips(c); setResources(r)
      } catch (e: any) {
        if (mounted) setError(e.message || 'Erro ao carregar dashboard')
      } finally {
        if (mounted) setLoading(false)
      }
    }
    load()
    const t = setInterval(load, 5000)
    return () => { mounted = false; clearInterval(t) }
  }, [])

  // Primeira execução desta versão: exibe o assistente de configuração
  useEffect(() => {
    const v = health?.version ? String(health.version) : null
    if (!v) return
    const seen = localStorage.getItem('clipforge.wizardVersion')
    if (seen !== v) setShowWizard(true)
  }, [health?.version])

  const activeJobs = jobs.filter(j => ['queued', 'running', 'paused'].includes(j.status)).length
  const completedJobs = jobs.filter(j => j.status === 'completed').length

  if (loading) {
    return (
      <div className="space-y-6">
        {showWizard && <Wizard onClose={() => setShowWizard(false)} />}
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <Card key={i} className="p-4"><Skeleton className="h-24" /></Card>
          ))}
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {showWizard && <Wizard onClose={() => setShowWizard(false)} />}

      <div>
        <h1 className="text-2xl font-semibold text-white">Dashboard</h1>
        <p className="text-gray-400 mt-1">Visão geral do ClipForge e status do processamento local.</p>
      </div>

      {error && <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{error}</div>}

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        <StatCard label="Projetos" value={projects.length} hint="Total cadastrados" />
        <StatCard label="Processamentos ativos" value={activeJobs} hint="Fila / em execução" />
        <StatCard label="Jobs concluídos" value={completedJobs} hint="Histórico recente" />
        <StatCard label="Clips gerados" value={clips.length} hint="Sugestões e renders" />
        <StatCard label="FFmpeg" value={health?.ffmpeg ? 'Disponível' : 'Ausente'} hint={health?.ffprobe ? 'FFprobe OK' : 'FFprobe indisponível'} />
        <StatCard
          label="Armazenamento"
          value={resources?.storage ? `${resources.storage.used_gb} / ${resources.storage.total_gb} GB` : '—'}
          hint={resources?.storage ? `${resources.storage.percent ?? 0}% usado` : 'Sem dados'}
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        <Card className="xl:col-span-2">
          <CardHeader title="Últimos projetos" subtitle="Projetos criados recentemente" />
          <div className="p-4">
            {projects.length === 0 ? (
              <div className="text-sm text-gray-400 py-8 text-center border border-dashed border-border/70 rounded-xl">Nenhum projeto ainda. Crie um em “Novo projeto”.</div>
            ) : (
              <div className="space-y-2">
                {projects.slice(0, 8).map(p => (
                  <div key={p.id} className="flex items-center justify-between gap-3 p-3 rounded-xl bg-white/[0.02] border border-border/50">
                    <div className="min-w-0">
                      <div className="font-medium text-white truncate">{p.name}</div>
                      <div className="text-xs text-gray-400">{p.source_type} • {p.target_aspect} • {p.language}</div>
                    </div>
                    <Badge tone={p.status === 'error' ? 'err' : p.status === 'imported' ? 'ok' : 'default'}>{p.status}</Badge>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Status dos serviços" subtitle="Ambiente local" />
          <div className="p-4 space-y-3 text-sm">
            <Row label="Backend" value={health ? <Badge tone="ok">Online</Badge> : <Badge tone="warn">Verificando</Badge>} />
            <Row label="FFmpeg" value={health?.ffmpeg ? <Badge tone="ok">OK</Badge> : <Badge tone="err">Não encontrado</Badge>} />
            <Row label="FFprobe" value={health?.ffprobe ? <Badge tone="ok">OK</Badge> : <Badge tone="err">Não encontrado</Badge>} />
            <Row label="Storage" value={<span className="text-gray-300 text-xs break-all">{health?.storage_dir || '—'}</span>} />
          </div>
        </Card>
      </div>

      <Card>
        <CardHeader title="Atividades recentes" subtitle="Últimos jobs registrados" />
        <div className="p-4">
          {jobs.length === 0 ? (
            <div className="text-sm text-gray-400">Nenhuma atividade registrada ainda.</div>
          ) : (
            <div className="space-y-2">
              {jobs.slice(0, 10).map(j => (
                <div key={j.id} className="flex items-center justify-between gap-3 p-3 rounded-xl border border-border/50 bg-white/[0.02]">
                  <div className="min-w-0">
                    <div className="text-sm text-white">#{j.id} • {j.type} <span className="text-gray-400">({j.stage || '—'})</span></div>
                    <div className="text-xs text-gray-400 truncate">{j.message || j.error || 'Sem mensagem'}</div>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="text-xs text-gray-400 w-12 text-right">{Math.round((j.progress || 0) * 100)}%</div>
                    <Badge tone={j.status === 'completed' ? 'ok' : j.status === 'failed' ? 'err' : j.status === 'running' ? 'warn' : 'default'}>{j.status}</Badge>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </Card>
    </div>
  )
}

function Row({ label, value }: { label: string; value: any }) {
  return <div className="flex items-center justify-between gap-3 py-1 border-b border-border/30 last:border-0"><span className="text-gray-400">{label}</span><span>{value}</span></div>
}
