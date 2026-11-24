import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, scenarioLabel, type DashboardStats } from '../api/client'
import Icon from '../components/Icon'
import { navItems } from '../router/nav'

export default function Dashboard() {
  const [stats, setStats] = useState<DashboardStats | null>(null)
  const [backendUp, setBackendUp] = useState(true)

  useEffect(() => {
    api
      .dashboardStats()
      .then((res) => setStats(res.data))
      .catch(() => setBackendUp(false))
  }, [])

  const overkillPct = stats ? (stats.overkill_rate * 100).toFixed(1) : null
  const maxDefect = stats?.top_defects[0]?.count ?? 1

  return (
    <div className="page">
      <div className="page__head">
        <div>
          <h1 className="page__title">概览</h1>
          <p className="page__desc">AOI 智能复判 · mock 数据全景</p>
        </div>
        <span className={`status-chip ${backendUp ? 'ok' : 'off'}`}>
          <span className="status-dot" />
          {backendUp ? '后端已连接' : '后端未连接'}
        </span>
      </div>

      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-card__label">今日 NG</div>
          <div className="stat-card__value">{stats?.today_ng ?? '-'}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">记录总数</div>
          <div className="stat-card__value">{stats?.total_records ?? '-'}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">AI 过杀率</div>
          <div className="stat-card__value">{overkillPct ? `${overkillPct}%` : '-'}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">待处理</div>
          <div className="stat-card__value">{stats?.pending ?? '-'}</div>
        </div>
      </div>

      <div className="two-col">
        <div className="panel">
          <h3 className="panel__title">缺陷 Top 5</h3>
          {(stats?.top_defects ?? []).map((d, i) => (
            <div key={d.name} className="rank-row">
              <span className="rank-row__idx">{i + 1}</span>
              <span className="rank-row__name">{d.name}</span>
              <div className="rank-row__track">
                <div
                  className="rank-row__bar"
                  style={{ width: `${(d.count / maxDefect) * 100}%` }}
                />
              </div>
              <span className="rank-row__count">{d.count}</span>
            </div>
          ))}
        </div>

        <div className="panel">
          <h3 className="panel__title">场景分布</h3>
          {stats && (
            <div className="scenario-split">
              {(['pre_reflow', 'post_reflow'] as const).map((s) => {
                const count = stats.scenario[s]
                const total = stats.total_records || 1
                return (
                  <div key={s} className="scenario-row">
                    <span className="scenario-row__name">{scenarioLabel(s)}</span>
                    <div className="scenario-row__track">
                      <div
                        className="scenario-row__bar"
                        style={{ width: `${(count / total) * 100}%` }}
                      />
                    </div>
                    <span className="scenario-row__count">{count}</span>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>

      <div className="page__features">
        {navItems
          .filter((i) => i.path !== '/dashboard')
          .map((item) => (
            <Link
              key={item.path}
              to={item.path}
              className="feature-card"
              style={{ textDecoration: 'none' }}
            >
              <div className="feature-card__head">
                <span className="nav-item__icon" style={{ color: 'var(--brand-text)' }}>
                  <Icon name={item.icon} />
                </span>
                <span className="feature-card__title">{item.label}</span>
              </div>
              <div className="feature-card__desc">点击进入模块</div>
            </Link>
          ))}
      </div>
    </div>
  )
}
