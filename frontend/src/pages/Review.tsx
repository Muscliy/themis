import PagePlaceholder from '../components/PagePlaceholder'

export default function Review() {
  return (
    <PagePlaceholder
      title="智能复盘"
      description="AI 二次确认 + 人工复核标注的核心工作台。"
      phase="Phase 4"
      features={[
        'ROI 图像查看（OpenSeadragon）',
        '缺陷标注（Konva）',
        '快捷键复核（确认/误报/改类）',
        '待复盘队列 + 键盘导航',
      ]}
    />
  )
}
