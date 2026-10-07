import { useLocation } from 'react-router-dom'
import { navTitle } from '../router/nav'

export default function Header() {
  const { pathname } = useLocation()
  return (
    <header className="app-header">
      <span className="app-header__title">{navTitle(pathname)}</span>
      <span className="app-header__meta">AOI 智能复盘系统</span>
    </header>
  )
}
