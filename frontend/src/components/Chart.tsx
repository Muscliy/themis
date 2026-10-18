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
    // replaceMerge：当 series 数量减少（取消勾选版本）时移除旧 series，避免曲线残留
    chartRef.current?.setOption(option, { replaceMerge: ['series'] })
  }, [option])

  return <div ref={containerRef} style={{ width: '100%', height }} />
}
