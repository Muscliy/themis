import PagePlaceholder from '../components/PagePlaceholder'

export default function Analytics() {
  return (
    <PagePlaceholder
      title="可视化分析"
      description="缺陷 Pareto、趋势、过杀率与模型指标。"
      phase="Phase 6"
      features={[
        '缺陷 Pareto 图',
        '缺陷趋势分析',
        '过杀率 / 漏检率看板',
        '模型指标看板',
      ]}
    />
  )
}
