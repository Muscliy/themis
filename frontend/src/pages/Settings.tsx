import { useCallback, useEffect, useState } from 'react'
import Icon, { type IconName } from '../components/Icon'
import Picker from '../components/Picker'
import { api, type SystemConfigSnapshot } from '../api/client'
import { ACCENTS, THEME_MODES, setAccent, setThemeMode, useTheme } from '../theme'

/** 运行模式 → 图标 */
const MODE_ICON: Record<string, IconName> = {
  dynamic_load: 'balance',
  direct: 'direct',
}

/** 主题模式 → 图标 */
const THEME_ICON: Record<string, IconName> = {
  light: 'sun',
  dark: 'moon',
  system: 'auto',
}

/** 兜底模式定义（接口未返回时使用） */
const FALLBACK_MODES = [
  {
    value: 'dynamic_load',
    label: '动态负载',
    desc: 'AOI 的推理请求先发给主服务，由主服务按「负载策略」转发到对应推理机。',
    detail: '',
  },
  {
    value: 'direct',
    label: '直连',
    desc: 'AOI 的推理请求直接发往「负载策略」分配给它的推理机，不经过主服务转发。',
    detail: '',
  },
]

function fmtTime(iso: string | null | undefined): string {
  if (!iso) return '-'
  return iso.replace('T', ' ')
}

export default function Settings() {
  const theme = useTheme()
  const [snap, setSnap] = useState<SystemConfigSnapshot | null>(null)
  const [runMode, setRunMode] = useState('dynamic_load')
  const [loadPolicy, setLoadPolicy] = useState('1:4')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [savedAt, setSavedAt] = useState('')
  const [copied, setCopied] = useState(false)

  const load = useCallback(async () => {
    try {
      const res = await api.systemConfig()
      const data = res.data
      if (data) {
        setSnap(data)
        setRunMode(data.config.system.run_mode)
        setLoadPolicy(data.config.system.load_policy)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : '读取系统配置失败')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const modes = snap?.modes?.length ? snap.modes : FALLBACK_MODES
  const policies =
    snap?.policies?.length
      ? snap.policies
      : Array.from({ length: 10 }, (_, i) => ({
          value: `1:${i + 1}`,
          label: `1拖${i + 1}`,
          desc: `1 台推理机服务 ${i + 1} 台 AOI 设备`,
        }))

  const savedMode = snap?.config.system.run_mode ?? 'dynamic_load'
  const savedPolicy = snap?.config.system.load_policy ?? '1:4'
  const dirty = runMode !== savedMode || loadPolicy !== savedPolicy
  const currentModeLabel = modes.find((m) => m.value === savedMode)?.label ?? savedMode
  const currentPolicyLabel = policies.find((p) => p.value === savedPolicy)?.label ?? savedPolicy

  const save = async () => {
    setSaving(true)
    setError('')
    try {
      const res = await api.updateSystemConfig({ run_mode: runMode, load_policy: loadPolicy })
      if (res.data) {
        setSnap(res.data)
        setRunMode(res.data.config.system.run_mode)
        setLoadPolicy(res.data.config.system.load_policy)
      }
      setSavedAt(new Date().toLocaleTimeString('zh-CN', { hour12: false }))
    } catch (err) {
      setError(err instanceof Error ? err.message : '保存失败')
    } finally {
      setSaving(false)
    }
  }

  const reset = () => {
    setRunMode(savedMode)
    setLoadPolicy(savedPolicy)
    setError('')
  }

  const copyPath = async () => {
    if (!snap?.path) return
    try {
      await navigator.clipboard.writeText(snap.path)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      /* 剪贴板不可用时静默失败 */
    }
  }

  return (
    <div className="page">
      <div className="page__head">
        <div>
          <h1 className="page__title">系统设置</h1>
          <p className="page__desc">
            系统参数以 JSON 文件持久化保存，修改后立即生效；运行中的推理端与 AOI 客户端无需重启。
          </p>
        </div>
        <span className="tag neutral">
          当前生效：{currentModeLabel} · {currentPolicyLabel}
        </span>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            外观
          </h3>
          <span className="muted" style={{ fontSize: 12 }}>
            主题与主题色
          </span>
        </div>

        <div className="settings-field">
          <div className="settings-field__label">
            主题模式
            <span className="muted">切换后立即生效，偏好保存在本机</span>
          </div>
          <div className="mode-grid mode-grid--3" role="radiogroup" aria-label="主题模式">
            {THEME_MODES.map((m) => {
              const active = theme.mode === m.value
              return (
                <button
                  type="button"
                  key={m.value}
                  role="radio"
                  aria-checked={active}
                  className={active ? 'mode-card active' : 'mode-card'}
                  onClick={() => setThemeMode(m.value)}
                >
                  <div className="mode-card__head">
                    <span className="mode-card__icon">
                      <Icon name={THEME_ICON[m.value] ?? 'auto'} size={16} />
                    </span>
                    {m.label}
                    {active && (
                      <span className="mode-card__check">
                        <Icon name="check" size={14} />
                      </span>
                    )}
                  </div>
                  <div className="mode-card__desc">{m.desc}</div>
                </button>
              )
            })}
          </div>
        </div>

        <div className="settings-field settings-field--mt">
          <div className="settings-field__label">
            主题色
            <span className="muted">按钮、选中态与图表使用的强调色</span>
          </div>
          <div className="accent-grid" role="radiogroup" aria-label="主题色">
            {ACCENTS.map((a) => {
              const active = theme.accent === a.id
              const tone = theme.resolved === 'dark' ? a.dark : a.light
              return (
                <button
                  type="button"
                  key={a.id}
                  role="radio"
                  aria-checked={active}
                  className={active ? 'accent-card active' : 'accent-card'}
                  onClick={() => setAccent(a.id)}
                  title={`主题色：${a.label}`}
                >
                  <span className="accent-card__dot" style={{ background: tone.base }} />
                  {a.label}
                  {active && (
                    <span className="accent-card__check">
                      <Icon name="check" size={14} />
                    </span>
                  )}
                </button>
              )
            })}
          </div>
          <div className="appearance-note">
            主题与主题色只保存在本机浏览器，不写入后端配置文件，也不影响其他用户。
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            系统参数
          </h3>
          <span className="muted" style={{ fontSize: 12 }}>
            调度策略与资源配置
          </span>
        </div>

        <div className="settings-field">
          <div className="settings-field__label">
            运行模式
            <span className="muted">AOI 推理请求的发起路径</span>
          </div>

          <div className="mode-grid" role="radiogroup" aria-label="运行模式">
            {modes.map((m) => {
              const active = runMode === m.value
              return (
                <button
                  type="button"
                  key={m.value}
                  role="radio"
                  aria-checked={active}
                  className={active ? 'mode-card active' : 'mode-card'}
                  onClick={() => setRunMode(m.value)}
                >
                  <div className="mode-card__head">
                    <span className="mode-card__icon">
                      <Icon name={MODE_ICON[m.value] ?? 'inference'} size={16} />
                    </span>
                    {m.label}
                    {active && (
                      <span className="mode-card__check">
                        <Icon name="check" size={14} />
                      </span>
                    )}
                  </div>
                  <div className="mode-card__desc">{m.desc}</div>
                  {m.detail && <div className="mode-card__detail">{m.detail}</div>}
                </button>
              )
            })}
          </div>
        </div>

        <div className="settings-field settings-field--mt">
          <div className="settings-field__label">
            负载策略
            <span className="muted">1 台推理机服务 N 台 AOI 设备，决定设备管理页的分配结果</span>
          </div>
          <div className="policy-row">
            <Picker
              value={loadPolicy}
              onChange={setLoadPolicy}
              ariaLabel="负载策略"
              options={policies.map((p) => ({
                value: p.value,
                label: p.label,
                hint: p.desc,
              }))}
            />
            <span className="muted policy-row__hint">
              {runMode === 'direct'
                ? '直连模式下，AOI 直接请求该推理机地址'
                : '动态负载模式下，主服务按此分配转发推理请求'}
            </span>
          </div>
        </div>

        <div className="settings-actions">
          <button className="btn btn--primary" onClick={save} disabled={saving || !dirty}>
            {saving ? '保存中…' : '保存'}
          </button>
          <button className="btn" onClick={reset} disabled={!dirty || saving}>
            重置
          </button>
          <span className={dirty ? 'save-hint dirty' : 'save-hint'}>
            {dirty ? '有未保存的修改' : savedAt ? `已保存 ${savedAt}` : '与配置文件一致'}
          </span>
        </div>
        {error && (
          <div className="form-error">
            <Icon name="settings" size={13} />
            {error}
          </div>
        )}
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            配置文件
          </h3>
          <button className="btn btn--sm btn--ghost" onClick={copyPath} title="复制配置文件路径">
            <Icon name="data" size={13} />
            <span style={{ marginLeft: 4 }}>{copied ? '已复制' : '复制路径'}</span>
          </button>
        </div>

        <div className="config-meta">
          <span className="config-meta__key">文件路径</span>
          <span className="config-meta__val config-path">{snap?.path ?? '-'}</span>
          <span className="config-meta__key">文件状态</span>
          <span className="config-meta__val">
            {snap?.exists ? '已写入磁盘' : '尚未生成（保存后创建）'}
          </span>
          <span className="config-meta__key">最后更新</span>
          <span className="config-meta__val">{fmtTime(snap?.updated_at)}</span>
        </div>

        <pre className="config-json">{JSON.stringify(snap?.config ?? {}, null, 2)}</pre>
      </div>
    </div>
  )
}
