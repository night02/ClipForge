import { Route, Routes, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import NewProject from './pages/NewProject'
import Videos from './pages/Videos'
import SettingsPage from './pages/SettingsPage'
import BatchProcessing from './pages/BatchProcessing'
import Clips from './pages/Clips'
import SocialAccounts from './pages/SocialAccounts'
import SimplePage from './pages/SimplePage'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/new" element={<NewProject />} />
        <Route path="/videos" element={<Videos />} />
        <Route path="/clips" element={<Clips />} />
        <Route path="/batch" element={<BatchProcessing />} />
        <Route path="/editor" element={<SimplePage title="Editor" subtitle="Ajuste fino dos clipes" body="Editor visual com timeline/player será implementado após o pipeline de corte automático estar funcional." />} />
        <Route path="/lives" element={<SimplePage title="Lives" subtitle="Captura e cortes em transmissões" body="Módulo de lives será implementado como subsistema independente (buffer circular + gravação + análise assíncrona)." />} />
        <Route path="/publish" element={<SocialAccounts />} />
        <Route path="/schedule" element={<SimplePage title="Agendamentos" subtitle="Fila de publicação" body="Agendamento dependerá das integrações de publicação e de um scheduler local persistente." />} />
        <Route path="/creators" element={<SimplePage title="Criadores" subtitle="Perfis e presets" body="Área para presets por criador/canal (estilo de legenda, formato, prompts) será adicionada após MVP de corte." />} />
        <Route path="/library" element={<SimplePage title="Biblioteca de mídia" subtitle="Assets reutilizáveis" body="Biblioteca de músicas, fundos, marcas d'água e templates será adicionada com indexação local." />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
