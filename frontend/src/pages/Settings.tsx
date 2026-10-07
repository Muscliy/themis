import PagePlaceholder from '../components/PagePlaceholder'

export default function Settings() {
  return (
    <PagePlaceholder
      title="系统设置"
      description="系统与模型相关配置。"
      phase="Phase 7"
      features={[
        '场景与缺陷字典配置',
        '模型路由与阈值',
        '用户与权限（RBAC）',
        '系统参数',
      ]}
    />
  )
}
