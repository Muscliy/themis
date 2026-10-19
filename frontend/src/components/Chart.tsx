import { useEffect, useRef } from 'react'
import * as echarts from 'echarts'

interface Props {
  option: echarts.EChartsOption
  height?: number
}

export default function Chart({ option, height = 320 }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<echarts.ECharts | null>(null)

  useEffect(() => {
    if (!containerRef.current) return
    const chart = echarts.init(containerRef.current)
    chartRef.current = chart
    const onResize = () => chart.resize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      chart.dispose()
    }
  }, [])

  useEffect(() => {
    const chart = chartRef.current
    if (!chart) return
    const prevCount = ((chart.getOption() as { series?: unknown[] }).series ?? []).length
    const nextCount = Array.isArray(option.series) ? option.series.length : option.series ? 1 : 0
    // series 减少（取消勾选）时才 replaceMerge 移除旧曲线；
    // 训练中 data 逐 epoch 增长（series 数不变）用 merge，让曲线平滑追加、不重置重画
    chart.setOption(option, nextCount < prevCount ? { replaceMerge: ['series'] } : {})
  }, [option])

  return <div ref={containerRef} style={{ width: '100%', height }} />
}
