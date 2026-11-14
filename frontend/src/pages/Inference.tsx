import { useCallback, useEffect, useState } from 'react'
import { api, scenarioLabel, type InferenceJob } from '../api/client'
import Picker from '../components/Picker'

export default function Inference() {
  const [scenario, setScenario] = useState('pre_reflow')
  const [jobs, setJobs] = useState<InferenceJob[]>([])
  const [running, setRunning] = useState(false)
  const [lastJob, setLastJob] = useState<InferenceJob | null>(null)

  const loadJobs = useCallback(() => {
    api.listJobs().then((r) => setJobs(r.data?.items ?? []))
  }, [])

  useEffect(() => {
    loadJobs()
  }, [loadJobs])

  const trigger = async () => {
    setRunning(true)
    try {
      const res = await api.createJob({ scenario })
      setLastJob(res.data)
      loadJobs()
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="page">
      <h1 className="page__title">模型推理</h1>
      <p className="page__desc">Mock 推理引擎 · 炉前 / 炉后场景路由</p>

      <div className="panel">
        <h3 className="panel__title">触发推理</h3>
        <div className="infer-control">
          <Picker
            value={scenario}
            onChange={setScenario}
            ariaLabel="场景"
            options={[
              { value: 'pre_reflow', label: '炉前' },
              { value: 'post_reflow', label: '炉后' },
            ]}
          />
          <button className="btn btn--primary" onClick={trigger} disabled={running}>
            {running ? '推理中…' : '开始推理'}
          </button>
        </div>
        {lastJob && (
          <div className="infer-result">
            任务 #{lastJob.id} 完成：共 {lastJob.total} 条，判定过杀 {lastJob.overkill_count} 条
            （模型 {lastJob.model_version}）
          </div>
        )}
      </div>

      <div className="panel">
        <h3 className="panel__title">推理任务列表</h3>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>任务 ID</th>
                <th>场景</th>
                <th>模型版本</th>
                <th>记录数</th>
                <th>过杀数</th>
                <th>状态</th>
                <th>创建时间</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={j.id}>
                  <td>#{j.id}</td>
                  <td>{scenarioLabel(j.scenario)}</td>
                  <td className="mono">{j.model_version}</td>
                  <td>{j.total}</td>
                  <td>{j.overkill_count}</td>
                  <td>
                    <span className={`tag ${j.status}`}>{j.status}</span>
                  </td>
                  <td className="mono">{j.created_at?.replace('T', ' ')}</td>
                </tr>
              ))}
              {!jobs.length && (
                <tr>
                  <td colSpan={7} className="table-empty">
                    暂无任务，点击「开始推理」创建
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
