import { Route, Routes, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import ErrorBoundary from './components/ErrorBoundary'
import Dashboard from './pages/Dashboard'
import NewProject from './pages/NewProject'
import Videos from './pages/Videos'
import SettingsPage from './pages/SettingsPage'
import BatchProcessing from './pages/BatchProcessing'
import Clips from './pages/Clips'
import Editor from './pages/Editor'
import Lives from './pages/Lives'
import SocialAccounts from './pages/SocialAccounts'
import Wizard from './pages/Wizard'
import MediaLibrary from './pages/MediaLibrary'
import Toaster from './components/Toaster'

export default function App() {
  return (
    <>
      <ErrorBoundary>
        <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/new" element={<NewProject />} />
          <Route path="/videos" element={<Videos />} />
          <Route path="/clips" element={<Clips />} />
          <Route path="/batch" element={<BatchProcessing />} />
          <Route path="/editor" element={<Editor />} />
          <Route path="/lives" element={<Lives />} />
          <Route path="/publish" element={<SocialAccounts />} />
          <Route path="/media" element={<MediaLibrary />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/wizard" element={<Wizard />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
      </ErrorBoundary>
      <Toaster />
    </>
  )
}
