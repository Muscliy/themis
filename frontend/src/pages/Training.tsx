import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { EChartsOption } from 'echarts'
import Picker from '../components/Picker'
import {
  api,
  scenarioLabel,
  type DatasetItem,
  type EpochPoint,
  type ModelVersionItem,
  type TrainingHistory,
  type TrainingJobItem,
  type TrainingParams,
  type TrainingProgress,
  type TrainingStats,
} from '../api/client'
import Chart from '../components/Chart'
import { useChartTheme, type ChartTheme } from '../theme'

const pct = (v?: number) => (v === undefined || v === null ? '-' : `${(v * 100).toFixed(1)}%`)

const JOB_STATUS: Record<string, string> = {
  pending: '排队中',
  running: '训练中',
  done: '已完成',
  failed: '失败',
}

const INFERENCE_NODES = ['inference-1', 'inference-2', 'inference-3', 'inference-4']
// TensorBoard 风格鲜亮配色（Material 色阶，浅色背景下清晰）
const COLORS = [
  '#e53935',
  '#1e88e5',
  '#43a047',
  '#fb8c00',
  '#8e24aa',
  '#00acc1',
  '#f4511e',
  '#3949ab',
]
// 版本固定配色：按版本号（v1/v2…）取色，训练中的占位与训练完成后颜色保持一致
const versionColor = (version: string): string => {
  const n = parseInt(String(version).replace(/^v/i, ''), 10)
  return COLORS[Number.isFinite(n) && n > 0 ? (n - 1) % COLORS.length : 0]
}

// 勾选状态 / 当前 tab 本地缓存
const CHECK_KEY = 'themis.training.checked'
const TAB_KEY = 'themis.training.tab'

type ScenarioTab = 'pre_reflow' | 'post_reflow'

const readTab = (): ScenarioTab =>
  localStorage.getItem(TAB_KEY) === 'post_reflow' ? 'post_reflow' : 'pre_reflow'

const readCheckedMap = (): Record<string, number[]> => {
  try {
    const raw = localStorage.getItem(CHECK_KEY)
    return raw ? (JSON.parse(raw) as Record<string, number[]>) : {}
  } catch {
    return {}
  }
}

const kindLabel = (k: string): string =>
  ({ yesterday: '昨日 AOI', snapshot: '训练集', upload: '上传' })[k] ?? k

// 列表分页：每页 20 条
const PAGE_SIZE = 20

function Pager({
  page,
  total,
  onChange,
}: {
  page: number
  total: number
  onChange: (p: number) => void
}) {
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE))
  if (pages <= 1) return null
  return (
    <div className="pager">
      <button className="btn btn--sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        上一页
      </button>
      <span className="pager__info">
        第 {page} / {pages} 页 · 共 {total} 条
      </span>
      <button className="btn btn--sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        下一页
      </button>
    </div>
  )
}

function multiLineOption(
  title: string,
  histories: TrainingHistory[],
  key: keyof EpochPoint,
  ct: ChartTheme,
  step = false,
): EChartsOption {
  const maxLen = Math.max(0, ...histories.map((h) => h.history.epochs?.length ?? 0))
  const xData = Array.from({ length: maxLen }, (_, i) => i + 1)
  return {
    title: {
      text: title,
      left: 'center',
      textStyle: { fontSize: 13, fontWeight: 500, color: ct.title },
    },
    tooltip: {
      trigger: 'axis',
      backgroundColor: ct.tooltipBg,
      borderColor: ct.tooltipBorder,
      textStyle: { color: ct.tooltipText, fontSize: 12 },
    },
    legend: {
      bottom: 0,
      textStyle: { fontSize: 10, color: ct.label },
      itemWidth: 12,
      itemHeight: 8,
    },
    grid: { left: 48, right: 16, top: 34, bottom: 46 },
    xAxis: {
      type: 'category',
      data: xData,
      name: 'epoch',
      nameTextStyle: { fontSize: 10, color: ct.label },
      axisLabel: { fontSize: 10, color: ct.label },
      axisLine: { lineStyle: { color: ct.axis } },
    },
    yAxis: {
      type: 'value',
      scale: true,
      axisLabel: { fontSize: 10, color: ct.label },
      splitLine: { lineStyle: { color: ct.split } },
    },
    series: histories.map((h) => ({
      id: String(h.id),
      name: `${h.version}·${scenarioLabel(h.scenario)}`,
      type: 'line',
      data: (h.history.epochs ?? []).map((e) => Number(e[key])),
      smooth: !step,
      step: step ? 'end' : undefined,
      showSymbol: false,
      lineStyle: { width: 1.5 },
      itemStyle: { color: versionColor(h.version) },
    })),
  }
}

function confusionOption(history: TrainingHistory, ct: ChartTheme): EChartsOption {
  const classes = history.history.classes ?? []
  const matrix = history.history.confusion_matrix ?? []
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
      text: `val/confusion_matrix · ${history.version}·${scenarioLabel(history.scenario)}`,
      left: 'center',
      textStyle: { fontSize: 12, fontWeight: 500, color: ct.title },
    },
    tooltip: {
      position: 'top',
      backgroundColor: ct.tooltipBg,
      borderColor: ct.tooltipBorder,
      textStyle: { color: ct.tooltipText, fontSize: 12 },
    },
    grid: { left: 70, right: 16, top: 34, bottom: 54 },
    xAxis: {
      type: 'category',
      data: classes,
      name: '预测',
      nameTextStyle: { fontSize: 10, color: ct.label },
      axisLabel: { fontSize: 10, rotate: 30, color: ct.label },
      axisLine: { lineStyle: { color: ct.axis } },
    },
    yAxis: {
      type: 'category',
      data: classes,
      name: '真实',
      nameTextStyle: { fontSize: 10, color: ct.label },
      axisLabel: { fontSize: 10, color: ct.label },
      axisLine: { lineStyle: { color: ct.axis } },
    },
    visualMap: {
      min: 0,
      max: maxVal,
      calculable: true,
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
      itemWidth: 10,
      itemHeight: 80,
      textStyle: { fontSize: 10, color: ct.label },
      inRange: { color: [ct.brandSoft, ct.brand] },
    },
    series: [
      {
        type: 'heatmap',
        data,
        label: {
          show: true,
          fontSize: 10,
          formatter: (p: any) => String((p.value as number[])[2]),
          color: ct.isDark ? '#0b1020' : '#1a237e',
        },
      },
    ],
  }
}

export default function Training() {
  const ct = useChartTheme()
  const [datasets, setDatasets] = useState<DatasetItem[]>([])
  const [selectedDatasetId, setSelectedDatasetId] = useState(0)
  const [params, setParams] = useState<TrainingParams>({
    epochs: 100,
    batch_size: 32,
    learning_rate: 0.001,
    optimizer: 'Adam',
    model_arch: 'YOLOv8',
    augmentation: true,
  })
  const [jobs, setJobs] = useState<TrainingJobItem[]>([])
  const [versions, setVersions] = useState<ModelVersionItem[]>([])
  const [stats, setStats] = useState<TrainingStats | null>(null)
  const [jobPage, setJobPage] = useState(1)
  const [versionPage, setVersionPage] = useState(1)
  const [activeTab, setActiveTab] = useState<ScenarioTab>(readTab)
  const [checkedMap, setCheckedMap] = useState<Record<string, number[]>>(readCheckedMap)
  const checkedIds = checkedMap[activeTab] ?? []
  const [histories, setHistories] = useState<TrainingHistory[]>([])
  const [training, setTraining] = useState(false)
  const [liveProgress, setLiveProgress] = useState<TrainingProgress | null>(null)
  const [liveVersion, setLiveVersion] = useState('')
  const [liveChecked, setLiveChecked] = useState(true)
  const [notice, setNotice] = useState('')
  const [deployTarget, setDeployTarget] = useState<ModelVersionItem | null>(null)
  const [deployNode, setDeployNode] = useState('inference-1')
  const [confirmAction, setConfirmAction] = useState<{
    type: 'publish' | 'rollback' | 'delete'
    version: ModelVersionItem
  } | null>(null)
  const [uploadOpen, setUploadOpen] = useState(false)
  const [uploadForm, setUploadForm] = useState({
    name: '',
    scenario: 'pre_reflow',
    sample_count: 100,
    description: '',
  })

  // 更新当前 tab 的勾选，并写入 localStorage（刷新后保留）
  const updateChecked = (updater: number[] | ((prev: number[]) => number[])) => {
    setCheckedMap((prevMap) => {
      const cur = prevMap[activeTab] ?? []
      const next = typeof updater === 'function' ? updater(cur) : updater
      const map = { ...prevMap, [activeTab]: next }
      try {
        localStorage.setItem(CHECK_KEY, JSON.stringify(map))
      } catch {
        /* ignore */
      }
      return map
    })
  }

  const toggleChecked = (id: number) => {
    updateChecked((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  const selectAll = () =>
    updateChecked(versions.filter((v) => v.scenario === activeTab).map((v) => v.id))

  const clearAll = () => updateChecked([])

  const loadDatasets = useCallback(() => {
    api.datasets().then((r) => {
      const items = r.data?.items ?? []
      setDatasets(items)
      setSelectedDatasetId((prev) => (items.some((d) => d.id === prev) ? prev : items[0]?.id ?? 0))
    })
  }, [])

  const loadStats = useCallback(() => {
    api.trainingStats().then((r) => setStats(r.data))
  }, [])

  const loadJobs = useCallback(() => {
    api.trainingJobs().then((r) => setJobs(r.data?.items ?? []))
  }, [])

  const loadVersions = useCallback(() => {
    api.modelVersions().then((r) => setVersions(r.data?.items ?? []))
  }, [])

  useEffect(() => {
    loadDatasets()
    loadStats()
    loadJobs()
    loadVersions()
    api.trainingParams().then((r) => r.data && setParams((p) => ({ ...p, ...r.data })))
  }, [loadDatasets, loadStats, loadJobs, loadVersions])

  useEffect(() => {
    if (!versions.length || checkedIds.length) return
    const latest = versions.find((v) => v.has_history && v.scenario === activeTab)
    if (latest) updateChecked((prev) => (prev.includes(latest.id) ? prev : [...prev, latest.id]))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [versions, checkedIds, activeTab])

  useEffect(() => {
    if (!checkedIds.length) {
      setHistories([])
      return
    }
    // 防止切换 tab 时旧请求晚返回、覆盖当前场景的数据
    let cancelled = false
    api.versionsHistory(checkedIds).then((r) => {
      if (!cancelled) setHistories(r.data?.items ?? [])
    })
    return () => {
      cancelled = true
    }
  }, [checkedIds])

  const pollRef = useRef<number | null>(null)

  useEffect(
    () => () => {
      if (pollRef.current) window.clearInterval(pollRef.current)
    },
    [],
  )

  const startTraining = useCallback(async () => {
    setTraining(true)
    setNotice('训练中（mock 训练机逐 epoch 训练）…')
    setLiveProgress(null)
    try {
      const created = await api.createTrainingJob(selectedDatasetId, params)
      const job = created.data
      if (!job) {
        setTraining(false)
        return
      }
      // 立即把预分配版本号显示到左侧列表（训练中）
      const assignedVersion = String((job.params as Record<string, unknown>)?._version ?? '')
      setLiveVersion(assignedVersion)
      setLiveChecked(true)

      if (pollRef.current) window.clearInterval(pollRef.current)
      pollRef.current = window.setInterval(async () => {
        const r = await api.jobProgress(job.id)
        const p = r.data
        if (!p) return
        setLiveProgress(p)
        if (p.status === 'done' || p.status === 'not_found') {
          if (pollRef.current) window.clearInterval(pollRef.current)
          pollRef.current = null
          const vr = await api.modelVersions()
          const items = vr.data?.items ?? []
          setVersions(items)
          // 训练完成：切到该版本所属场景的 tab 并勾选（颜色沿用预分配版本号）
          const createdVer = items.find((v) => v.version === assignedVersion)
          if (createdVer) {
            const sc = createdVer.scenario as ScenarioTab
            switchTab(sc)
            setCheckedMap((prevMap) => {
              const cur = prevMap[sc] ?? []
              const next = cur.includes(createdVer.id) ? cur : [...cur, createdVer.id]
              const map = { ...prevMap, [sc]: next }
              try {
                localStorage.setItem(CHECK_KEY, JSON.stringify(map))
              } catch {
                /* ignore */
              }
              return map
            })
          }
          loadStats()
          loadJobs()
          setLiveProgress(null)
          setLiveVersion('')
          setTraining(false)
          setNotice('')
        }
      }, 400)
    } catch {
      setNotice('提交失败，请重试')
      setTraining(false)
    }
  }, [selectedDatasetId, params, loadStats, loadJobs])

  const runConfirmAction = useCallback(async () => {
    if (!confirmAction) return
    const { type, version } = confirmAction
    if (type === 'publish') {
      await api.publishVersion(version.id)
    } else if (type === 'rollback') {
      await api.rollbackVersion(version.id)
    } else {
      await api.deleteVersion(version.id)
      // 从所有场景的勾选中移除已删除的版本，避免图表请求已删除版本
      setCheckedMap((prevMap) => {
        const map: Record<string, number[]> = {}
        let changed = false
        for (const [k, ids] of Object.entries(prevMap)) {
          const filtered = ids.filter((id) => id !== version.id)
          if (filtered.length !== ids.length) changed = true
          map[k] = filtered
        }
        if (changed) {
          try {
            localStorage.setItem(CHECK_KEY, JSON.stringify(map))
          } catch {
            /* ignore */
          }
        }
        return changed ? map : prevMap
      })
    }
    setConfirmAction(null)
    loadVersions()
    loadStats()
  }, [confirmAction, loadVersions, loadStats])

  const confirmDeployTest = useCallback(async () => {
    if (!deployTarget) return
    await api.deployTest(deployTarget.id, deployNode)
    setDeployTarget(null)
    loadVersions()
    loadStats()
  }, [deployTarget, deployNode, loadVersions, loadStats])

  const submitUpload = useCallback(async () => {
    if (!uploadForm.name.trim()) {
      setNotice('请填写数据集名称')
      return
    }
    await api.uploadDataset({
      name: uploadForm.name,
      scenario: uploadForm.scenario,
      sample_count: uploadForm.sample_count,
      description: uploadForm.description,
    })
    setUploadOpen(false)
    setUploadForm({ name: '', scenario: 'pre_reflow', sample_count: 100, description: '' })
    loadDatasets()
  }, [uploadForm, loadDatasets])

  const selectedDataset = datasets.find((d) => d.id === selectedDatasetId)

  // 按场景（炉前 / 炉后）分组展示，两类型版本号各自累加
  const filteredVersions = useMemo(
    () => versions.filter((v) => v.scenario === activeTab),
    [versions, activeTab],
  )

  // 分页切片（每页 20 条）
  const pagedJobs = useMemo(
    () => jobs.slice((jobPage - 1) * PAGE_SIZE, jobPage * PAGE_SIZE),
    [jobs, jobPage],
  )
  const pagedVersions = useMemo(
    () => filteredVersions.slice((versionPage - 1) * PAGE_SIZE, versionPage * PAGE_SIZE),
    [filteredVersions, versionPage],
  )

  // 数据变少（如筛选/tab 切换）时修正页码，避免停留在空白页
  useEffect(() => {
    const pages = Math.max(1, Math.ceil(jobs.length / PAGE_SIZE))
    if (jobPage > pages) setJobPage(pages)
  }, [jobs.length, jobPage])

  useEffect(() => {
    const pages = Math.max(1, Math.ceil(filteredVersions.length / PAGE_SIZE))
    if (versionPage > pages) setVersionPage(pages)
  }, [filteredVersions.length, versionPage])

  const switchTab = (tab: ScenarioTab) => {
    setActiveTab(tab)
    setVersionPage(1)
    try {
      localStorage.setItem(TAB_KEY, tab)
    } catch {
      /* ignore */
    }
  }

  const displayHistories = useMemo<TrainingHistory[]>(() => {
    if (training && liveChecked && liveProgress?.epochs?.length) {
      return [
        {
          id: -1,
          version: liveVersion || '训练中',
          scenario: selectedDataset?.scenario ?? 'pre_reflow',
          name: '',
          metrics: {},
          status: 'running',
          history: { epochs: liveProgress.epochs },
        },
      ]
    }
    // 只显示当前 tab 场景的曲线，避免切换类型后残留上一类版本
    return histories.filter((h) => h.scenario === activeTab)
  }, [training, liveChecked, liveProgress, histories, selectedDataset, liveVersion, activeTab])

  const chartOptions = useMemo(() => {
    if (!displayHistories.length) return null
    return {
      accTrain: multiLineOption('acc/train', displayHistories, 'acc_train', ct),
      accVal: multiLineOption('acc/val', displayHistories, 'acc_val', ct),
      lossTrain: multiLineOption('loss/train', displayHistories, 'loss_train', ct),
      lossVal: multiLineOption('loss/val', displayHistories, 'loss_val', ct),
      lr: multiLineOption('lr', displayHistories, 'lr', ct, true),
    }
  }, [displayHistories, ct])

  return (
    <div className="page">
      <div className="page__head">
        <div>
          <h1 className="page__title">模型训练</h1>
          <p className="page__desc">数据集 → 训练参数 → 训练过程对比 → 模型管理（发布 / 回滚 / 下发测试）</p>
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
          <div className="stat-card__label">正式线上</div>
          <div className="stat-card__value">{stats?.active_versions ?? '-'}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">测试下发</div>
          <div className="stat-card__value">{stats?.test_deployed ?? '-'}</div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            1. 训练数据集
          </h3>
          <button className="btn btn--sm" onClick={() => setUploadOpen(true)}>
            上传数据集
          </button>
        </div>
        <div className="dataset-list">
          {datasets.map((d) => (
            <div
              key={d.id}
              className={`dataset-card ${d.id === selectedDatasetId ? 'active' : ''}`}
              onClick={() => setSelectedDatasetId(d.id)}
            >
              <div className="dataset-card__name">{d.name}</div>
              <div className="dataset-card__meta">
                <span className="tag neutral">{kindLabel(d.kind)}</span>
                <span className="muted">
                  {scenarioLabel(d.scenario)} · {d.sample_count} 样本
                </span>
              </div>
            </div>
          ))}
          {!datasets.length && <div className="empty-hint">暂无数据集</div>}
        </div>
      </div>

      <div className="panel">
        <h3 className="panel__title">2. 训练</h3>
        <div className="training-form">
          <div className="training-form__dataset">
            当前数据集：
            <strong>{selectedDataset?.name ?? '-'}</strong>
            <span className="muted">
              （{selectedDataset?.sample_count ?? 0} 样本
              {selectedDataset?.kind === 'yesterday' ? ' · 增量训练' : ' · 基础训练'}）
            </span>
          </div>
          <div className="param-grid">
            <label className="param-item">
              <span>训练轮数 epochs</span>
              <input
                type="number"
                min={8}
                max={200}
                value={params.epochs}
                onChange={(e) => setParams({ ...params, epochs: Number(e.target.value) })}
              />
            </label>
            <label className="param-item">
              <span>批大小 batch_size</span>
              <input
                type="number"
                min={1}
                value={params.batch_size}
                onChange={(e) => setParams({ ...params, batch_size: Number(e.target.value) })}
              />
            </label>
            <label className="param-item">
              <span>学习率 learning_rate</span>
              <input
                type="number"
                step="0.0001"
                value={params.learning_rate}
                onChange={(e) => setParams({ ...params, learning_rate: Number(e.target.value) })}
              />
            </label>
            <div className="param-item">
              <span>优化器 optimizer</span>
              <Picker
                value={params.optimizer}
                ariaLabel="优化器"
                onChange={(v) => setParams({ ...params, optimizer: v })}
                options={[
                  { value: 'Adam', label: 'Adam' },
                  { value: 'AdamW', label: 'AdamW' },
                  { value: 'SGD', label: 'SGD' },
                ]}
              />
            </div>
            <div className="param-item">
              <span>数据增强</span>
              <div
                className={`switch ${params.augmentation ? 'on' : ''}`}
                onClick={() => setParams({ ...params, augmentation: !params.augmentation })}
              />
            </div>
          </div>
          <div className="infer-control" style={{ marginTop: 12 }}>
            <button className="btn btn--primary" onClick={startTraining} disabled={training}>
              {training ? '训练中…' : '开始训练'}
            </button>
            <span className="muted">参数保持默认即为默认配置训练；修改即为定制化训练</span>
          </div>
        </div>

        <div className="tensorboard">
          <div className="tb-versions">
            <div className="tb-versions__head">
              模型版本
              {training && liveProgress && (
                <span className="muted" style={{ marginLeft: 8 }}>
                  {liveProgress.epoch}/{liveProgress.total}
                </span>
              )}
            </div>
            <div className="tb-versions__tools">
              <div className="tab-bar tab-bar--sm">
                <button
                  className={`tab ${activeTab === 'pre_reflow' ? 'active' : ''}`}
                  onClick={() => switchTab('pre_reflow')}
                >
                  炉前
                </button>
                <button
                  className={`tab ${activeTab === 'post_reflow' ? 'active' : ''}`}
                  onClick={() => switchTab('post_reflow')}
                >
                  炉后
                </button>
              </div>
              <div className="tb-select-actions">
                <button className="text-btn" onClick={selectAll}>
                  全选
                </button>
                <button className="text-btn" onClick={clearAll}>
                  取消全选
                </button>
              </div>
            </div>
            <div className="tb-versions__list">
              {training && (
                <label className="tb-version-item live">
                  <input
                    type="checkbox"
                    checked={liveChecked}
                    onChange={() => setLiveChecked((v) => !v)}
                  />
                  <span className="tb-dot" style={{ background: versionColor(liveVersion || 'v1') }} />
                  <span className="tb-version-item__name">{liveVersion || '训练中…'}</span>
                  <span className="muted tb-version-item__scenario">
                    {liveProgress ? `${liveProgress.epoch}/${liveProgress.total}` : '提交中'}
                  </span>
                </label>
              )}
              {filteredVersions.map((v) => (
                <label key={v.id} className="tb-version-item">
                  <input
                    type="checkbox"
                    checked={checkedIds.includes(v.id)}
                    onChange={() => toggleChecked(v.id)}
                  />
                  <span className="tb-dot" style={{ background: versionColor(v.version) }} />
                  <span className="tb-version-item__name">{v.version}</span>
                  {v.is_active && <span className="tag active-tag">线上</span>}
                </label>
              ))}
              {!versions.length && !training && <div className="empty-hint">暂无版本</div>}
            </div>
          </div>

          <div className="tb-charts">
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
                {!training &&
                  histories.map((h) => (
                    <div className="panel chart-panel" key={`cm-${h.id}`}>
                      <Chart option={confusionOption(h, ct)} height={220} />
                    </div>
                  ))}
              </>
            ) : (
              <div className="panel">
                <div className="empty-hint">勾选左侧版本查看训练曲线</div>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="panel">
        <h3 className="panel__title">3. 训练任务</h3>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>任务</th>
                <th>数据集</th>
                <th>参数</th>
                <th>状态</th>
                <th>产出模型</th>
                <th>创建时间</th>
              </tr>
            </thead>
            <tbody>
              {pagedJobs.map((j) => (
                <tr key={j.id} style={{ cursor: 'default' }}>
                  <td>#{j.id}</td>
                  <td>{j.dataset_name}</td>
                  <td className="mono">
                    epochs {String(j.params?.epochs ?? '-')} · {String(j.params?.optimizer ?? '-')}
                  </td>
                  <td>
                    <span className={`tag ${j.status}`}>{JOB_STATUS[j.status] ?? j.status}</span>
                  </td>
                  <td>
                    {j.model_version ? (
                      <span className="tag neutral">{j.model_version}</span>
                    ) : (
                      <span className="muted">-</span>
                    )}
                  </td>
                  <td className="mono">{j.created_at?.replace('T', ' ')}</td>
                </tr>
              ))}
              {!jobs.length && (
                <tr>
                  <td colSpan={6} className="table-empty">
                    暂无训练任务
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <Pager page={jobPage} total={jobs.length} onChange={setJobPage} />
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            4. 模型管理
          </h3>
          <div className="tab-bar tab-bar--sm">
            <button
              className={`tab ${activeTab === 'pre_reflow' ? 'active' : ''}`}
              onClick={() => switchTab('pre_reflow')}
            >
              炉前
            </button>
            <button
              className={`tab ${activeTab === 'post_reflow' ? 'active' : ''}`}
              onClick={() => switchTab('post_reflow')}
            >
              炉后
            </button>
          </div>
        </div>
        <div className="model-list">
          {pagedVersions.map((v) => (
            <div key={v.id} className={`model-row ${v.is_active ? 'active' : ''}`}>
              <div className="model-row__main">
                <div className="model-row__title">
                  <span className="version-card__ver">{v.version}</span>
                  <span className={`tag ${v.scenario}`}>{scenarioLabel(v.scenario)}</span>
                  <span className="tag neutral">{v.training_mode === 'incremental' ? '增量' : '基础'}</span>
                  {v.is_active && <span className="tag active-tag">正式线上</span>}
                </div>
                <div className="model-row__metrics">
                  <span>acc {pct(v.metrics?.acc)}</span>
                  <span>mAP {pct(v.metrics?.map)}</span>
                  <span>精确率 {pct(v.metrics?.precision)}</span>
                  <span>召回率 {pct(v.metrics?.recall)}</span>
                  <span>过杀率 {pct(v.metrics?.overkill_rate)}</span>
                </div>
                {v.deployed_to && (
                  <div className="muted model-row__deploy">已发布：{v.deployed_to}</div>
                )}
                {v.test_deployed_to && (
                  <div className="muted model-row__deploy">测试分发：{v.test_deployed_to}</div>
                )}
              </div>
              <div className="model-row__actions">
                {!v.is_active && v.status === 'candidate' && (
                  <button
                    className="btn btn--sm btn--primary"
                    onClick={() => setConfirmAction({ type: 'publish', version: v })}
                  >
                    发布
                  </button>
                )}
                {!v.is_active && v.status === 'archived' && (
                  <button
                    className="btn btn--sm"
                    onClick={() => setConfirmAction({ type: 'rollback', version: v })}
                  >
                    回滚
                  </button>
                )}
                <button
                  className="btn btn--sm"
                  onClick={() => {
                    setDeployNode('inference-1')
                    setDeployTarget(v)
                  }}
                >
                  下发测试
                </button>
                <button
                  className="btn btn--sm btn--danger-ghost"
                  title="删除版本"
                  onClick={() => setConfirmAction({ type: 'delete', version: v })}
                >
                  删除
                </button>
              </div>
            </div>
          ))}
          {!versions.length && <div className="empty-hint">暂无模型版本</div>}
        </div>
        <Pager page={versionPage} total={filteredVersions.length} onChange={setVersionPage} />
      </div>

      {deployTarget && (
        <div className="modal-mask" onClick={() => setDeployTarget(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3 className="modal__title">
              下发测试 · {deployTarget.version}（{scenarioLabel(deployTarget.scenario)}）
            </h3>
            <p className="muted" style={{ marginBottom: 12 }}>
              选择一台推理机进行测试，测试机器不参与后续正式发布
            </p>
            <Picker
              up
              value={deployNode}
              ariaLabel="目标推理机"
              onChange={setDeployNode}
              style={{ width: '100%', marginBottom: 16 }}
              options={INFERENCE_NODES.map((n) => ({ value: n, label: n }))}
            />
            <div className="modal__actions">
              <button className="btn" onClick={() => setDeployTarget(null)}>
                取消
              </button>
              <button className="btn btn--primary" onClick={confirmDeployTest}>
                确认下发
              </button>
            </div>
          </div>
        </div>
      )}

      {confirmAction && (
        <div className="modal-mask" onClick={() => setConfirmAction(null)}>
          <div
            className={`modal ${confirmAction.type === 'delete' ? 'modal--danger' : ''}`}
            onClick={(e) => e.stopPropagation()}
          >
            <h3 className="modal__title">
              {confirmAction.type === 'publish'
                ? '发布模型'
                : confirmAction.type === 'rollback'
                  ? '回滚模型'
                  : '删除模型版本'}
            </h3>
            {confirmAction.type === 'delete' ? (
              <div className="danger-notice">
                <svg
                  width="18"
                  height="18"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="danger-notice__icon"
                >
                  <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
                  <line x1="12" y1="9" x2="12" y2="13" />
                  <line x1="12" y1="17" x2="12.01" y2="17" />
                </svg>
                <div>
                  <p style={{ margin: '0 0 6px' }}>
                    确定要删除{' '}
                    <strong>
                      {confirmAction.version.version}（
                      {scenarioLabel(confirmAction.version.scenario)}）
                    </strong>{' '}
                    吗？此操作不可恢复。
                  </p>
                  {confirmAction.version.is_active && (
                    <p className="danger-notice__sub" style={{ margin: 0 }}>
                      该版本为当前正式线上版本，删除后
                      {scenarioLabel(confirmAction.version.scenario)}将没有激活模型。
                    </p>
                  )}
                </div>
              </div>
            ) : (
              <p className="muted" style={{ marginBottom: 16 }}>
                确定要将{' '}
                <strong>
                  {confirmAction.version.version}（{scenarioLabel(confirmAction.version.scenario)}）
                </strong>{' '}
                {confirmAction.type === 'publish'
                  ? '发布到全部推理机吗？'
                  : '回滚为正式线上并下发全部推理机吗？当前正式线上版本将被归档。'}
              </p>
            )}
            <div className="modal__actions">
              <button className="btn" onClick={() => setConfirmAction(null)}>
                取消
              </button>
              <button
                className={`btn ${confirmAction.type === 'delete' ? 'btn--danger' : 'btn--primary'}`}
                onClick={runConfirmAction}
              >
                {confirmAction.type === 'delete'
                  ? '确认删除'
                  : `确认${confirmAction.type === 'publish' ? '发布' : '回滚'}`}
              </button>
            </div>
          </div>
        </div>
      )}

      {uploadOpen && (
        <div className="modal-mask" onClick={() => setUploadOpen(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3 className="modal__title">上传数据集</h3>
            <label className="param-item" style={{ display: 'block', marginBottom: 12 }}>
              <span>数据集名称</span>
              <input
                value={uploadForm.name}
                onChange={(e) => setUploadForm({ ...uploadForm, name: e.target.value })}
                placeholder="如：炉前 10 月数据集"
              />
            </label>
            <div className="param-item" style={{ display: 'block', marginBottom: 12 }}>
              <span>场景</span>
              <Picker
                up
                value={uploadForm.scenario}
                ariaLabel="场景"
                onChange={(v) => setUploadForm({ ...uploadForm, scenario: v })}
                style={{ width: '100%' }}
                options={[
                  { value: 'pre_reflow', label: '炉前' },
                  { value: 'post_reflow', label: '炉后' },
                ]}
              />
            </div>
            <label className="param-item" style={{ display: 'block', marginBottom: 16 }}>
              <span>样本数</span>
              <input
                type="number"
                min={1}
                value={uploadForm.sample_count}
                onChange={(e) =>
                  setUploadForm({ ...uploadForm, sample_count: Number(e.target.value) })
                }
              />
            </label>
            <div className="modal__actions">
              <button className="btn" onClick={() => setUploadOpen(false)}>
                取消
              </button>
              <button className="btn btn--primary" onClick={submitUpload}>
                上传
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
