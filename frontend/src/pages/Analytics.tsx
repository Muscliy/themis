import { useEffect, useMemo, useState } from 'react'
import type { EChartsOption } from 'echarts'
import {
  api,
  type DefectItem,
  type ModelMetrics,
  type Overkill,
  type TrendItem,
} from '../api/client'
import Chart from '../components/Chart'
import Picker from '../components/Picker'
import { useChartTheme } from '../theme'

export default function Analytics() {
  const ct = useChartTheme()
  const [scenario, setScenario] = useState('')
  const [overkill, setOverkill] = useState<Overkill | null>(null)
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null)
  const [defects, setDefects] = useState<DefectItem[]>([])
  const [trend, setTrend] = useState<TrendItem[]>([])

  useEffect(() => {
    api.overkill().then((r) => setOverkill(r.data))
    api.modelMetrics().then((r) => setMetrics(r.data))
  }, [])

  useEffect(() => {
    api.defects(scenario || undefined).then((r) => setDefects(r.data?.items ?? []))
    api.trend(scenario || undefined, 7).then((r) => setTrend(r.data?.items ?? []))
  }, [scenario])

  const paretoOption: EChartsOption = useMemo(
    () => ({
      title: {
        text: '缺陷分布 Pareto',
        left: 'center',
        textStyle: { fontSize: 14, fontWeight: 500, color: ct.title },
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText, fontSize: 12 },
      },
      grid: { left: 70, right: 30, top: 40, bottom: 24 },
      xAxis: {
        type: 'value',
        axisLabel: { color: ct.label },
        axisLine: { lineStyle: { color: ct.axis } },
        splitLine: { lineStyle: { color: ct.split } },
      },
      yAxis: {
        type: 'category',
        data: [...defects].reverse().map((d) => d.name),
        axisLabel: { color: ct.label },
        axisLine: { lineStyle: { color: ct.axis } },
      },
      series: [
        {
          type: 'bar',
          data: [...defects].reverse().map((d) => d.count),
          itemStyle: { color: ct.brand, borderRadius: [0, 4, 4, 0] },
          barMaxWidth: 20,
        },
      ],
    }),
    [defects, ct],
  )

  const trendOption: EChartsOption = useMemo(
    () => ({
      title: {
        text: '缺陷趋势（近 7 天）',
        left: 'center',
        textStyle: { fontSize: 14, fontWeight: 500, color: ct.title },
      },
      tooltip: {
        trigger: 'axis',
        backgroundColor: ct.tooltipBg,
        borderColor: ct.tooltipBorder,
        textStyle: { color: ct.tooltipText, fontSize: 12 },
      },
      grid: { left: 40, right: 20, top: 40, bottom: 24 },
      xAxis: {
        type: 'category',
        data: trend.map((t) => t.date.slice(5)),
        axisLabel: { color: ct.label },
        axisLine: { lineStyle: { color: ct.axis } },
      },
      yAxis: {
        type: 'value',
        axisLabel: { color: ct.label },
        axisLine: { lineStyle: { color: ct.axis } },
        splitLine: { lineStyle: { color: ct.split } },
      },
      series: [
        {
          type: 'line',
          data: trend.map((t) => t.count),
          smooth: true,
          itemStyle: { color: ct.brand },
          areaStyle: { color: ct.brandSoft },
        },
      ],
    }),
    [trend, ct],
  )

  const pct = (v?: number) => (v === undefined ? '-' : `${(v * 100).toFixed(1)}%`)

  return (
    <div className="page">
      <div className="page__head">
        <div>
          <h1 className="page__title">可视化分析</h1>
          <p className="page__desc">缺陷 Pareto · 趋势 · 过杀率 · 模型指标（mock）</p>
        </div>
        <Picker
          value={scenario}
          onChange={setScenario}
          ariaLabel="场景筛选"
          options={[
            { value: '', label: '全部场景' },
            { value: 'pre_reflow', label: '炉前' },
            { value: 'post_reflow', label: '炉后' },
          ]}
        />
      </div>

      <div className="stat-grid">
        <div className="stat-card">
          <div className="stat-card__label">AI 过杀率</div>
          <div className="stat-card__value">{pct(overkill?.overkill_rate)}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">漏检率</div>
          <div className="stat-card__value">{pct(overkill?.miss_rate)}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">精确率</div>
          <div className="stat-card__value">{pct(metrics?.precision)}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">召回率</div>
          <div className="stat-card__value">{pct(metrics?.recall)}</div>
        </div>
        <div className="stat-card">
          <div className="stat-card__label">mAP</div>
          <div className="stat-card__value">{pct(metrics?.map)}</div>
        </div>
      </div>

      <div className="two-col">
        <div className="panel">
          <Chart option={paretoOption} height={340} />
        </div>
        <div className="panel">
          <Chart option={trendOption} height={340} />
        </div>
      </div>
    </div>
  )
}
