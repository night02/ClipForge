import { Card, CardHeader } from '../components/ui'

export default function SimplePage({ title, subtitle, body }: { title: string; subtitle: string; body: string }) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">{title}</h1>
        <p className="text-gray-400 mt-1">{subtitle}</p>
      </div>
      <Card>
        <CardHeader title={title} subtitle="Módulo em implementação" />
        <div className="p-5 text-sm text-gray-300 leading-relaxed">{body}</div>
      </Card>
    </div>
  )
}
