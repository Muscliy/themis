import { useEffect, useState } from 'react'
import { NavLink } from 'react-router-dom'
import Icon from '../components/Icon'
import { navItems } from '../router/nav'

const COLLAPSE_KEY = 'themis.sidebar-collapsed'

function readCollapsed(): boolean {
  try {
    return window.localStorage.getItem(COLLAPSE_KEY) === '1'
  } catch {
    return false
  }
}

export default function Sidebar() {
  const [collapsed, setCollapsed] = useState(readCollapsed)

  useEffect(() => {
    try {
      window.localStorage.setItem(COLLAPSE_KEY, collapsed ? '1' : '0')
    } catch {
      /* 记不住偏好不影响使用 */
    }
  }, [collapsed])

  return (
    <aside className={collapsed ? 'sidebar sidebar--collapsed' : 'sidebar'}>
      <div className="sidebar__logo">
        <span className="sidebar__logo-mark">T</span>
        <span className="sidebar__logo-text">Themis</span>
      </div>

      <nav className="sidebar__nav">
        {navItems.map((item) => (
          <NavLink
            key={item.path}
            to={item.path}
            title={item.label}
            className={({ isActive }) => (isActive ? 'nav-item active' : 'nav-item')}
          >
            <span className="nav-item__icon">
              <Icon name={item.icon} />
            </span>
            <span className="nav-item__label">{item.label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sidebar__footer">
        <span className="sidebar__version">Themis v0.1.0 · AOI 智能复判</span>
        <button
          type="button"
          className="sidebar__collapse"
          onClick={() => setCollapsed((v) => !v)}
          title={collapsed ? '展开侧栏' : '收起侧栏'}
          aria-label={collapsed ? '展开侧栏' : '收起侧栏'}
          aria-expanded={!collapsed}
        >
          <Icon name="collapse" size={16} />
        </button>
      </div>
    </aside>
  )
}
