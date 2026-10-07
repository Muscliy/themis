import PagePlaceholder from '../components/PagePlaceholder'

export default function DataManagement() {
  return (
    <PagePlaceholder
      title="数据管理"
      description="AOI 检测记录与 ROI 图片的接入、存储与检索，支持炉前 / 炉后两种场景。"
      phase="Phase 2"
      features={[
        '设备适配器（Canonical Schema）',
        '记录 / ROI 上传与检索',
        '对象存储（MinIO）',
        '缺陷类型注册表',
      ]}
    />
  )
}
