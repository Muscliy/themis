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
    const el = containerRef.current
    const chart = echarts.init(el)
    chartRef.current = chart

    // 窗口缩放 + 容器自身尺寸变化（侧栏折叠/展开、布局切换）都要重排。
    // 折叠动画期间 ResizeObserver 会连发多次，用 rAF 合并成一帧一次。
    let frame = 0
    const resize = () => {
      if (frame) return
      frame = window.requestAnimationFrame(() => {
        frame = 0
        chart.resize()
      })
    }
    window.addEventListener('resize', resize)
    const ro = new ResizeObserver(resize)
    ro.observe(el)

    return () => {
      window.removeEventListener('resize', resize)
      if (frame) window.cancelAnimationFrame(frame)
      ro.disconnect()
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
