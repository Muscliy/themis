import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type HealthInfo } from '../api/client'
import Icon from '../components/Icon'
import { navItems } from '../router/nav'

type Status = 'pending' | 'ok' | 'off'

export default function Dashboard() {
  const [status, setStatus] = useState<Status>('pending')
  const [health, setHealth] = useState<HealthInfo | null>(null)

  useEffect(() => {
    api
      .health()
      .then((res) => {
        setHealth(res.data)
        setStatus(res.data?.status === 'ok' ? 'ok' : 'off')
      })
      .catch(() => setStatus('off'))
  }, [])

  return (
    <div className="page">
      <h1 className="page__title">概览</h1>
      <p className="page__desc">Themis AI 智能复判系统 · 项目骨架已就绪</p>

      <div className="page__features" style={{ marginBottom: 24 }}>
        <div className="feature-card">
          <div className="feature-card__title">后端服务</div>
          <div className="status-row">
            <span className={`status-dot ${status}`} />
            <span>{status === 'ok' ? '连接正常' : status === 'off' ? '未连接' : '检测中…'}</span>
          </div>
          {health && (
            <div className="mono" style={{ marginTop: 8 }}>
              version {health.version}
            </div>
          )}
        </div>
        <div className="feature-card">
          <div className="feature-card__title">支持场景</div>
          <div className="feature-card__desc">PCB 炉前 / 炉后</div>
        </div>
      </div>

      <div className="page__features">
        {navItems
          .filter((item) => item.path !== '/dashboard')
          .map((item) => (
            <Link
              key={item.path}
              to={item.path}
              className="feature-card"
              style={{ textDecoration: 'none' }}
            >
              <div className="status-row" style={{ marginBottom: 8 }}>
                <span style={{ color: 'var(--brand)', display: 'flex' }}>
                  <Icon name={item.icon} />
                </span>
                <span className="feature-card__title" style={{ margin: 0 }}>
                  {item.label}
                </span>
              </div>
              <div className="feature-card__desc">模块占位，待开发</div>
            </Link>
          ))}
      </div>
    </div>
  )
}
