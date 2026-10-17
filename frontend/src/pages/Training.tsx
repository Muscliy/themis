import { useCallback, useEffect, useMemo, useState } from 'react'
import type { EChartsOption } from 'echarts'
import {
  api,
  scenarioLabel,
  type EpochPoint,
  type ModelVersionItem,
  type TrainingHistory,
  type TrainingJobItem,
  type TrainingStats,
} from '../api/client'
import Chart from '../components/Chart'

const pct = (v?: number) => (v === undefined || v === null ? '-' : `${(v * 100).toFixed(1)}%`)

const JOB_STATUS: Record<string, string> = {
  pending: '排队中',
  running: '训练中',
  done: '已完成',
  failed: '失败',
}

function lineOption(
  title: string,
  epochs: EpochPoint[],
  key: keyof EpochPoint,
  color: string,
  step = false,
): EChartsOption {
  return {
    title: { text: title, left: 'center', textStyle: { fontSize: 13, fontWeight: 500 } },
    tooltip: { trigger: 'axis' },
    grid: { left: 48, right: 16, top: 34, bottom: 24 },
    xAxis: {
      type: 'category',
      data: epochs.map((e) => e.epoch),
      name: 'epoch',
      nameTextStyle: { fontSize: 10 },
      axisLabel: { fontSize: 10 },
    },
    yAxis: { type: 'value', scale: true, axisLabel: { fontSize: 10 } },
    series: [
      {
        type: 'line',
        data: epochs.map((e) => Number(e[key])),
        smooth: !step,
        step: step ? 'end' : undefined,
        showSymbol: false,
        lineStyle: { width: 1.5 },
        itemStyle: { color },
        areaStyle: { color: `${color}18` },
      },
    ],
  }
}

function confusionOption(classes: string[], matrix: number[][]): EChartsOption {
  const data: [number, number, number][] = []
  let maxVal = 0
  matrix.forEach((row, i) =>
    row.forEach((v, j) => {
      data.push([j, i, v])
      if (v > maxVal) maxVal = v
    }),
  )
  return {
    title: {
      text: 'val/confusion_matrix',
      left: 'center',
      textStyle: { fontSize: 13, fontWeight: 500 },
    },
    tooltip: { position: 'top' },
    grid: { left: 74, right: 16, top: 34, bottom: 54 },
    xAxis: {
      type: 'category',
      data: classes,
      name: '预测',
      nameTextStyle: { fontSize: 10 },
      axisLabel: { fontSize: 10, rotate: 30 },
    },
    yAxis: {
      type: 'category',
      data: classes,
      name: '真实',
      nameTextStyle: { fontSize: 10 },
      axisLabel: { fontSize: 10 },
    },
    visualMap: {
      min: 0,
      max: maxVal,
      calculable: true,
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
      itemWidth: 10,
      itemHeight: 90,
      textStyle: { fontSize: 10 },
      inRange: { color: ['#E6F1FB', '#185FA5'] },
    },
    series: [{ type: 'heatmap', data, label: { show: false } }],
  }
}

export default function Training() {
  const [stats, setStats] = useState<TrainingStats | null>(null)
  const [jobs, setJobs] = useState<TrainingJobItem[]>([])
  const [versions, setVersions] = useState<ModelVersionItem[]>([])
  const [filterScenario, setFilterScenario] = useState('')
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [history, setHistory] = useState<TrainingHistory | null>(null)
  const [scenario, setScenario] = useState('pre_reflow')
  const [training, setTraining] = useState(false)
  const [notice, setNotice] = useState('')

  const loadStats = useCallback(() => {
    api.trainingStats().then((r) => setStats(r.data))
  }, [])

  const loadJobs = useCallback(() => {
    api.trainingJobs(filterScenario || undefined).then((r) => setJobs(r.data?.items ?? []))
  }, [filterScenario])

  const loadVersions = useCallback(
    (autoSelect = false) => {
      api.modelVersions(filterScenario || undefined).then((r) => {
        const items = r.data?.items ?? []
        setVersions(items)
        if (autoSelect && items.length) {
          const pick = items.find((v) => v.is_active) || items.find((v) => v.has_history) || items[0]
          setSelectedId(pick.id)
        }
      })
    },
    [filterScenario],
  )

  const reloadAll = useCallback(() => {
    loadStats()
    loadJobs()
    loadVersions(false)
  }, [loadStats, loadJobs, loadVersions])

  useEffect(() => {
    loadStats()
    loadJobs()
    loadVersions(true)
  }, [loadStats, loadJobs, loadVersions])

  useEffect(() => {
    if (selectedId === null) {
      setHistory(null)
      return
    }
    api.versionHistory(selectedId).then((r) => setHistory(r.data ?? null))
  }, [selectedId])

  const startTraining = useCallback(async () => {
    setTraining(true)
    setNotice(`正在为「${scenarioLabel(scenario)}」提交训练任务…`)
    try {
      await api.createTrainingJob(scenario)
      setNotice('训练中（mock 训练机异步训练）…')
      window.setTimeout(() => {
        loadStats()
        loadJobs()
        loadVersions(true)
        setNotice('')
        setTraining(false)
      }, 5000)
    } catch {
      setNotice('提交失败，请重试')
      setTraining(false)
    }
  }, [scenario, loadStats, loadJobs, loadVersions])

  const publish = useCallback(
    async (id: number) => {
      await api.publishVersion(id)
      setSelectedId(id)
      reloadAll()
    },
    [reloadAll],
  )

  const rollback = useCallback(async () => {
    if (!filterScenario) {
      setNotice('请先选择要回滚的场景')
      return
    }
    try {
      const r = await api.rollbackVersion(filterScenario)
      setNotice(`已回滚到 ${r.data?.version ?? ''}`)
      reloadAll()
    } catch {
      setNotice('暂无可回滚的历史版本')
    }
  }, [filterScenario, reloadAll])

  const deploy = useCallback(
    async (id: number) => {
      await api.deployVersion(id)
      reloadAll()
    },
    [reloadAll],
  )

  const epochs = history?.history.epochs ?? []
  const classes = history?.history.classes ?? []
  const matrix = history?.history.confusion_matrix ?? []

  const chartOptions = useMemo<Record<string, EChartsOption> | null>(() => {
    if (!epochs.length) return null
    return {
      accTrain: lineOption('acc/train', epochs, 'acc_train', '#185FA5'),
      accVal: lineOption('acc/val', epochs, 'acc_val', '#0F6E56'),
      lossTrain: lineOption('loss/train', epochs, 'loss_train', '#185FA5'),
      lossVal: lineOption('loss/val', epochs, 'loss_val', '#0F6E56'),
      lr: lineOption('lr', epochs, 'lr', '#854F0B', true),
      confusion: confusionOption(classes, matrix),
    }
  }, [epochs, classes, matrix])

  return (
    <div className="page">
      <div className="page__head">
        <div>
          <h1 className="page__title">模型训练</h1>
          <p className="page__desc">TensorBoard 式训练过程 · 多版本管理 · 发布 / 回滚 / 下发推理机</p>
        </div>
        <div className="review-toolbar">
          <select
            className="select"
            value={filterScenario}
            onChange={(e) => {
              setFilterScenario(e.target.value)
              setSelectedId(null)
              api
                .modelVersions(e.target.value || undefined)
                .then((r) => {
                  const items = r.data?.items ?? []
                  setVersions(items)
                  const pick = items.find((v) => v.is_active) || items.find((v) => v.has_history) || items[0]
                  if (pick) setSelectedId(pick.id)
                })
            }}
          >
            <option value="">全部场景</option>
            <option value="pre_reflow">炉前</option>
            <option value="post_reflow">炉后</option>
          </select>
          <button className="btn" onClick={rollback} disabled={!filterScenario}>
            回滚上一版本
          </button>
        </div>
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
          <div className="stat-card__label">生产版本</div>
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

      <div className="training-split">
        <div className="panel training-versions">
          <div className="review-queue__head">
            <span className="panel__title" style={{ margin: 0 }}>
              模型版本
            </span>
            <span className="muted">{versions.length} 个</span>
          </div>
          <div className="training-version-list">
            {versions.map((v) => (
              <div
                key={v.id}
                className={`training-version-item ${v.id === selectedId ? 'active' : ''}`}
                onClick={() => setSelectedId(v.id)}
              >
                <div className="training-version-item__top">
                  <span className="version-card__ver">{v.version}</span>
                  <span className={`tag ${v.scenario}`}>{scenarioLabel(v.scenario)}</span>
                  {v.is_active && <span className="tag active-tag">生产</span>}
                  {!v.is_active && v.status === 'archived' && <span className="tag pending">历史</span>}
                </div>
                <div className="training-version-item__metrics mono">
                  mAP {pct(v.metrics?.map)} · 过杀 {pct(v.metrics?.overkill_rate)}
                </div>
                <div className="training-version-item__actions">
                  {!v.is_active && (
                    <button
                      className="btn btn--sm btn--primary"
                      onClick={(e) => {
                        e.stopPropagation()
                        publish(v.id)
                      }}
                    >
                      发布
                    </button>
                  )}
                  <button
                    className="btn btn--sm"
                    onClick={(e) => {
                      e.stopPropagation()
                      deploy(v.id)
                    }}
                  >
                    下发
                  </button>
                </div>
              </div>
            ))}
            {!versions.length && <div className="empty-hint">暂无模型版本</div>}
          </div>
        </div>

        <div className="training-charts">
          {chartOptions ? (
            <>
              <div className="panel chart-panel">
                <Chart option={chartOptions.accTrain} height={220} />
              </div>
              <div className="panel chart-panel">
                <Chart option={chartOptions.accVal} height={220} />
              </div>
              <div className="panel chart-panel">
                <Chart option={chartOptions.lossTrain} height={220} />
              </div>
              <div className="panel chart-panel">
                <Chart option={chartOptions.lossVal} height={220} />
              </div>
              <div className="panel chart-panel">
                <Chart option={chartOptions.lr} height={220} />
              </div>
              <div className="panel chart-panel">
                <Chart option={chartOptions.confusion} height={220} />
              </div>
            </>
          ) : (
            <div className="panel">
              <div className="empty-hint">
                该版本暂无训练过程数据
                <br />
                （历史版本或训练未完成；重新训练可生成曲线）
              </div>
            </div>
          )}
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
                    暂无训练任务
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
