import { useEffect, useRef } from 'react'
import * as echarts from 'echarts'

interface Props {
  option: echarts.EChartsOption
  height?: number
}

export default function Chart({ option, height = 320 }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<echarts.ECharts | null>(null)
  const prevSeriesRef = useRef(0)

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
    const nextCount = Array.isArray(option.series) ? option.series.length : option.series ? 1 : 0
    // series 减少（取消勾选）时替换以移除旧曲线；否则 merge，训练中曲线平滑追加、不重置重画
    chart.setOption(option, nextCount < prevSeriesRef.current ? { replaceMerge: ['series'] } : {})
    prevSeriesRef.current = nextCount
  }, [option])

  return <div ref={containerRef} style={{ width: '100%', height }} />
}
