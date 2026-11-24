import { useMemo, useSyncExternalStore } from 'react'

/**
 * 主题系统：亮色 / 暗色 / 跟随系统 + 主题色（强调色）。
 *
 * 实现方式：
 * - `<html data-theme="light|dark">` 切换中性色与语义色（都在 global.css 里成对定义）
 * - 主题色只写 5 个 CSS 变量（--brand / --brand-rgb / --brand-hover / --brand-text / --on-brand），
 *   其余用色全部由它们派生，所以新增主题色只需要在 ACCENTS 里加一条
 * - 偏好存 localStorage，只影响本机浏览器
 */

export type ThemeMode = 'light' | 'dark' | 'system'
export type ResolvedTheme = 'light' | 'dark'

export interface AccentTone {
  /** 填充色：主按钮、进度条、开关等 */
  base: string
  /** 悬停 / 按下 */
  hover: string
  /** 文字与图标色（软底上的强调文字，两套主题各自调到可读） */
  text: string
  /** 品牌色底上的文字色 */
  onBrand: string
}

export interface Accent {
  id: string
  label: string
  light: AccentTone
  dark: AccentTone
}

/** 主题色候选：取 600 / 700 级，白字可读，暗色模式提亮一档 */
export const ACCENTS: Accent[] = [
  {
    id: 'indigo',
    label: '靛蓝',
    light: { base: '#4f46e5', hover: '#4338ca', text: '#4338ca', onBrand: '#ffffff' },
    dark: { base: '#6366f1', hover: '#818cf8', text: '#a5b4fc', onBrand: '#ffffff' },
  },
  {
    id: 'azure',
    label: '蔚蓝',
    light: { base: '#185fa5', hover: '#0c447c', text: '#0c447c', onBrand: '#ffffff' },
    dark: { base: '#3b8fd4', hover: '#5aa6e5', text: '#93c8f0', onBrand: '#08131f' },
  },
  {
    id: 'teal',
    label: '青碧',
    light: { base: '#0f766e', hover: '#115e59', text: '#0f766e', onBrand: '#ffffff' },
    dark: { base: '#14b8a6', hover: '#2dd4bf', text: '#5eead4', onBrand: '#06201c' },
  },
  {
    id: 'emerald',
    label: '翡翠',
    light: { base: '#047857', hover: '#065f46', text: '#047857', onBrand: '#ffffff' },
    dark: { base: '#10b981', hover: '#34d399', text: '#6ee7b7', onBrand: '#052018' },
  },
  {
    id: 'violet',
    label: '紫罗兰',
    light: { base: '#7c3aed', hover: '#6d28d9', text: '#6d28d9', onBrand: '#ffffff' },
    dark: { base: '#8b5cf6', hover: '#a78bfa', text: '#c4b5fd', onBrand: '#ffffff' },
  },
  {
    id: 'rose',
    label: '玫红',
    light: { base: '#e11d48', hover: '#be123c', text: '#be123c', onBrand: '#ffffff' },
    dark: { base: '#f43f5e', hover: '#fb7185', text: '#fda4af', onBrand: '#ffffff' },
  },
]

export const THEME_MODES: { value: ThemeMode; label: string; desc: string }[] = [
  { value: 'light', label: '亮色', desc: '浅色背景，适合明亮环境' },
  { value: 'dark', label: '暗色', desc: '深色背景，长时间盯屏更省眼' },
  { value: 'system', label: '跟随系统', desc: '随操作系统外观自动切换' },
]

const MODE_KEY = 'themis.theme-mode'
const ACCENT_KEY = 'themis.theme-accent'
const DEFAULT_MODE: ThemeMode = 'system'
const DEFAULT_ACCENT = 'indigo'

export interface ThemeState {
  mode: ThemeMode
  accent: string
  resolved: ResolvedTheme
}

function hexToRgbTriple(hex: string): string {
  const h = hex.replace('#', '')
  const full = h.length === 3 ? h.split('').map((c) => c + c).join('') : h
  const n = parseInt(full, 16)
  return `${(n >> 16) & 255} ${(n >> 8) & 255} ${n & 255}`
}

function safeRead(key: string): string | null {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

function safeWrite(key: string, value: string) {
  try {
    window.localStorage.setItem(key, value)
  } catch {
    /* 隐私模式 / 配额满：只是记不住偏好，不影响使用 */
  }
}

function systemPrefersDark(): boolean {
  return typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches
}

function resolve(mode: ThemeMode): ResolvedTheme {
  if (mode === 'system') return systemPrefersDark() ? 'dark' : 'light'
  return mode
}

function readMode(): ThemeMode {
  const raw = safeRead(MODE_KEY)
  return raw === 'light' || raw === 'dark' || raw === 'system' ? raw : DEFAULT_MODE
}

function readAccent(): string {
  const raw = safeRead(ACCENT_KEY)
  return ACCENTS.some((a) => a.id === raw) ? (raw as string) : DEFAULT_ACCENT
}

export function accentOf(id: string): Accent {
  return ACCENTS.find((a) => a.id === id) ?? ACCENTS[0]
}

function applyTheme(state: ThemeState) {
  if (typeof document === 'undefined') return
  const root = document.documentElement
  const tone = state.resolved === 'dark' ? accentOf(state.accent).dark : accentOf(state.accent).light
  root.dataset.theme = state.resolved
  root.style.colorScheme = state.resolved
  root.style.setProperty('--brand', tone.base)
  root.style.setProperty('--brand-rgb', hexToRgbTriple(tone.base))
  root.style.setProperty('--brand-hover', tone.hover)
  root.style.setProperty('--brand-text', tone.text)
  root.style.setProperty('--on-brand', tone.onBrand)
}

let state: ThemeState = {
  mode: readMode(),
  accent: readAccent(),
  resolved: 'light',
}
state.resolved = resolve(state.mode)

const listeners = new Set<() => void>()

function emit() {
  listeners.forEach((l) => l())
}

/** 把当前状态写到 DOM；启动时与系统外观变化时调用 */
export function syncTheme() {
  const next: ThemeState = { ...state, resolved: resolve(state.mode) }
  if (next.resolved !== state.resolved) {
    state = next
    emit()
  }
  applyTheme(state)
}

export function setThemeMode(mode: ThemeMode) {
  if (state.mode === mode) return
  state = { ...state, mode, resolved: resolve(mode) }
  safeWrite(MODE_KEY, mode)
  applyTheme(state)
  emit()
}

export function setAccent(id: string) {
  if (state.accent === id) return
  state = { ...state, accent: accentOf(id).id }
  safeWrite(ACCENT_KEY, state.accent)
  applyTheme(state)
  emit()
}

export function getThemeState(): ThemeState {
  return state
}

export function subscribeTheme(listener: () => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

/** 组件里读主题：state 变化（含系统外观切换）都会触发重渲染 */
export function useTheme(): ThemeState {
  return useSyncExternalStore(subscribeTheme, getThemeState, getThemeState)
}

/**
 * 图表配色：ECharts 不认 CSS 变量，渲染前把当前主题换算成具体色值。
 * 依赖 useTheme，所以切主题时 option 会重新计算并重绘。
 */
export interface ChartTheme {
  isDark: boolean
  brand: string
  brandSoft: string
  title: string
  label: string
  axis: string
  split: string
  tooltipBg: string
  tooltipBorder: string
  tooltipText: string
}

export function useChartTheme(): ChartTheme {
  const { resolved, accent } = useTheme()
  return useMemo<ChartTheme>(() => {
    const tone = resolved === 'dark' ? accentOf(accent).dark : accentOf(accent).light
    const isDark = resolved === 'dark'
    return {
      isDark,
      brand: tone.base,
      /** 面积图填充：品牌色低透明度 */
      brandSoft: `rgba(${hexToRgbTriple(tone.base).replace(/ /g, ', ')}, ${isDark ? 0.22 : 0.16})`,
      title: isDark ? '#e7e9ef' : '#1f2937',
      label: isDark ? '#a2a9b7' : '#6b7280',
      axis: isDark ? '#2b313b' : '#e5e7eb',
      split: isDark ? 'rgba(255, 255, 255, 0.06)' : '#f1f3f6',
      tooltipBg: isDark ? '#1f242d' : '#ffffff',
      tooltipBorder: isDark ? '#2b313b' : '#e5e7eb',
      tooltipText: isDark ? '#e7e9ef' : '#1f2937',
    }
  }, [resolved, accent])
}

/** 跟随系统：操作系统切换外观时同步（只在 mode=system 时生效） */
if (typeof window !== 'undefined' && window.matchMedia) {
  const mq = window.matchMedia('(prefers-color-scheme: dark)')
  const onChange = () => {
    if (state.mode === 'system') syncTheme()
  }
  if (mq.addEventListener) mq.addEventListener('change', onChange)
  else mq.addListener(onChange)
}

// 模块加载即生效：React 首屏渲染前就把 data-theme 与变量写进 <html>，避免闪白
syncTheme()
