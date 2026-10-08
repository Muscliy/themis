import { useCallback, useEffect, useState } from 'react'
import {
  api,
  scenarioLabel,
  type ModelVersionItem,
  type TrainingJobItem,
  type TrainingStats,
} from '../api/client'

const pct = (v?: number) => (v === undefined || v === null ? '-' : `${(v * 100).toFixed(1)}%`)

const JOB_STATUS: Record<string, string> = {
  pending: '排队中',
  running: '训练中',
  done: '已完成',
  failed: '失败',
}

export default function Training() {
  const [stats, setStats] = useState<TrainingStats | null>(null)
  const [jobs, setJobs] = useState<TrainingJobItem[]>([])
  const [versions, setVersions] = useState<ModelVersionItem[]>([])
  const [scenario, setScenario] = useState('pre_reflow')
  const [filterScenario, setFilterScenario] = useState('')
  const [training, setTraining] = useState(false)
  const [notice, setNotice] = useState('')

  const loadStats = useCallback(() => {
    api.trainingStats().then((r) => setStats(r.data))
  }, [])

  const loadJobs = useCallback(() => {
    api.trainingJobs(filterScenario || undefined).then((r) => setJobs(r.data?.items ?? []))
  }, [filterScenario])

  const loadVersions = useCallback(() => {
    api.modelVersions(filterScenario || undefined).then((r) => setVersions(r.data?.items ?? []))
  }, [filterScenario])

  useEffect(() => {
    loadStats()
    loadJobs()
    loadVersions()
  }, [loadStats, loadJobs, loadVersions])

  const startTraining = useCallback(async () => {
    setTraining(true)
    setNotice(`正在为「${scenarioLabel(scenario)}」提交训练任务…`)
    try {
      await api.createTrainingJob(scenario)
      setNotice('训练中（mock 训练机异步训练）…')
      window.setTimeout(() => {
        loadStats()
        loadJobs()
        loadVersions()
        setNotice('')
        setTraining(false)
      }, 5000)
    } catch {
      setNotice('提交失败，请重试')
      setTraining(false)
    }
  }, [scenario, loadStats, loadJobs, loadVersions])

  const activate = useCallback(
    async (id: number) => {
      await api.activateVersion(id)
      loadStats()
      loadVersions()
    },
    [loadStats, loadVersions],
  )

  const deploy = useCallback(
    async (id: number) => {
      await api.deployVersion(id)
      loadStats()
      loadVersions()
    },
    [loadStats, loadVersions],
  )

  return (
    <div className="page">
      <div className="page__head">
        <div>
          <h1 className="page__title">模型训练</h1>
          <p className="page__desc">异步训练（mock 训练机）· 多版本管理 · 激活 / 回退 / 下发推理机</p>
        </div>
        <select
          className="select"
          value={filterScenario}
          onChange={(e) => setFilterScenario(e.target.value)}
        >
          <option value="">全部场景</option>
          <option value="pre_reflow">炉前</option>
          <option value="post_reflow">炉后</option>
        </select>
      </div>

      {notice && <div className="notice">{notice}</div>}

      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-card__label">训练任务</div>
          <div className="stat-card__value">{stats?.jobs ?? '-'}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">模型版本</div>
          <div className="stat-card__value">{stats?.versions ?? '-'}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">激活版本</div>
          <div className="stat-card__value">{stats?.active_versions ?? '-'}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">已下发</div>
          <div className="stat-card__value">{stats?.deployed ?? '-'}</div>
        </div>
      </div>

      <div className="panel">
        <h3 className="panel__title">发起训练</h3>
        <div className="infer-control">
          <select className="select" value={scenario} onChange={(e) => setScenario(e.target.value)}>
            <option value="pre_reflow">炉前</option>
            <option value="post_reflow">炉后</option>
          </select>
          <button className="btn btn--primary" onClick={startTraining} disabled={training}>
            {training ? '训练中…' : '开始训练'}
          </button>
          <span className="muted">数据集规模由已复判记录自动推导</span>
        </div>
      </div>

      <div className="panel">
        <h3 className="panel__title">训练任务</h3>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>任务 ID</th>
                <th>场景</th>
                <th>数据集</th>
                <th>状态</th>
                <th>mAP</th>
                <th>精确率</th>
                <th>召回率</th>
                <th>创建时间</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={j.id} style={{ cursor: 'default' }}>
                  <td>#{j.id}</td>
                  <td>
                    <span className={`tag ${j.scenario}`}>{scenarioLabel(j.scenario)}</span>
                  </td>
                  <td>{j.dataset_size}</td>
                  <td>
                    <span className={`tag ${j.status}`}>{JOB_STATUS[j.status] ?? j.status}</span>
                  </td>
                  <td className="mono">{pct(j.metrics?.map)}</td>
                  <td className="mono">{pct(j.metrics?.precision)}</td>
                  <td className="mono">{pct(j.metrics?.recall)}</td>
                  <td className="mono">{j.created_at?.replace('T', ' ')}</td>
                </tr>
              ))}
              {!jobs.length && (
                <tr>
                  <td colSpan={8} className="table-empty">
                    暂无训练任务，点击「开始训练」发起
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel">
        <h3 className="panel__title">模型版本</h3>
        <div className="version-list">
          {versions.map((v) => (
            <div key={v.id} className={`version-card ${v.is_active ? 'active' : ''}`}>
              <div className="version-card__main">
                <div className="version-card__title">
                  <span className="version-card__ver">{v.version}</span>
                  <span className={`tag ${v.scenario}`}>{scenarioLabel(v.scenario)}</span>
                  {v.is_active && <span className="tag active-tag">当前激活</span>}
                  {v.status === 'archived' && <span className="tag pending">历史</span>}
                </div>
                <div className="version-card__name mono">{v.name}</div>
                <div className="version-card__metrics">
                  <span>mAP {pct(v.metrics?.map)}</span>
                  <span>精确率 {pct(v.metrics?.precision)}</span>
                  <span>召回率 {pct(v.metrics?.recall)}</span>
                  <span>过杀率 {pct(v.metrics?.overkill_rate)}</span>
                </div>
                {v.deployed_to && (
                  <div className="version-card__deployed muted">
                    已下发：{v.deployed_to}
                  </div>
                )}
              </div>
              <div className="version-card__actions">
                {!v.is_active && (
                  <button className="btn" onClick={() => activate(v.id)}>
                    激活
                  </button>
                )}
                <button className="btn btn--primary" onClick={() => deploy(v.id)}>
                  下发推理机
                </button>
              </div>
            </div>
          ))}
          {!versions.length && (
            <div className="empty-hint">暂无模型版本，训练完成后自动生成</div>
          )}
        </div>
      </div>
    </div>
  )
}
