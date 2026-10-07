import PagePlaceholder from '../components/PagePlaceholder'

export default function Training() {
  return (
    <PagePlaceholder
      title="模型训练"
      description="用复盘标注反哺模型，持续优化。"
      phase="Phase 5"
      features={[
        '数据集构建',
        '训练任务编排',
        '模型版本管理（MLflow）',
        '发布 / 灰度 / 回滚',
      ]}
    />
  )
}
