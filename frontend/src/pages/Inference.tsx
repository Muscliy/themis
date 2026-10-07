import PagePlaceholder from '../components/PagePlaceholder'

export default function Inference() {
  return (
    <PagePlaceholder
      title="模型推理"
      description="NG ROI 图片的 AI 推理：缺陷分类与定位。"
      phase="Phase 3"
      features={[
        '推理引擎抽象（ONNX / TensorRT）',
        '炉前 / 炉后场景路由',
        '图像预处理与后处理',
        '异步推理任务',
      ]}
    />
  )
}
