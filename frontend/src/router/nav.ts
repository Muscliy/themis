import type { IconName } from '../components/Icon'

export interface NavItem {
  path: string
  label: string
  icon: IconName
}

export const navItems: NavItem[] = [
  { path: '/dashboard', label: '概览', icon: 'dashboard' },
  { path: '/devices', label: '设备管理', icon: 'devices' },
  { path: '/data', label: '数据管理', icon: 'data' },
  { path: '/review', label: '智能复判', icon: 'review' },
  { path: '/inference', label: '模型推理', icon: 'inference' },
  { path: '/training', label: '模型训练', icon: 'training' },
  { path: '/analytics', label: '可视化分析', icon: 'analytics' },
  { path: '/settings', label: '系统设置', icon: 'settings' },
]

export function navTitle(pathname: string): string {
  const hit = navItems.find((item) => item.path === pathname)
  return hit ? hit.label : 'Themis'
}
