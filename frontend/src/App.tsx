import { Navigate, Route, Routes } from 'react-router-dom'
import MainLayout from './layouts/MainLayout'
import Analytics from './pages/Analytics'
import Dashboard from './pages/Dashboard'
import DataManagement from './pages/DataManagement'
import Devices from './pages/Devices'
import Inference from './pages/Inference'
import Review from './pages/Review'
import Settings from './pages/Settings'
import Training from './pages/Training'

export default function App() {
  return (
    <Routes>
      <Route element={<MainLayout />}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/devices" element={<Devices />} />
        <Route path="/data" element={<DataManagement />} />
        <Route path="/review" element={<Review />} />
        <Route path="/inference" element={<Inference />} />
        <Route path="/training" element={<Training />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Route>
    </Routes>
  )
}
