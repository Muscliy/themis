import { useCallback, useEffect, useMemo, useState } from 'react'
import Icon, { type IconName } from '../components/Icon'
import { api, type DeviceItem, type SystemConfigSnapshot } from '../api/client'

/** 运行模式 → 图标 */
const MODE_ICON: Record<string, IconName> = {
  dynamic_load: 'balance',
  direct: 'direct',
}

/** 兜底模式定义（接口未返回时使用） */
const FALLBACK_MODES = [
  {
    value: 'dynamic_load',
    label: '动态负载',
    desc: '按推理机实时负载分配任务，支持多机横向扩展与故障避让。',
    detail: '',
  },
  {
    value: 'direct',
    label: '直连',
    desc: '任务直接下发到指定推理端，不做负载均衡与排队。',
    detail: '',
  },
]

function fmtTime(iso: string | null | undefined): string {
  if (!iso) return '-'
  return iso.replace('T', ' ')
}

export default function Settings() {
  const [snap, setSnap] = useState<SystemConfigSnapshot | null>(null)
  const [nodes, setNodes] = useState<DeviceItem[]>([])
  const [runMode, setRunMode] = useState('dynamic_load')
  const [directNode, setDirectNode] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [savedAt, setSavedAt] = useState('')
  const [copied, setCopied] = useState(false)

  const load = useCallback(async () => {
    try {
      const [cfgRes, devRes] = await Promise.all([api.systemConfig(), api.devices('infer')])
      const data = cfgRes.data
      if (data) {
        setSnap(data)
        setRunMode(data.config.system.run_mode)
        setDirectNode(data.config.system.direct_node)
      }
      setNodes(devRes.data?.items ?? [])
    } catch (err) {
      setError(err instanceof Error ? err.message : '读取系统配置失败')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const modes = snap?.modes?.length ? snap.modes : FALLBACK_MODES
  const savedMode = snap?.config.system.run_mode ?? 'dynamic_load'
  const savedNode = snap?.config.system.direct_node ?? ''
  const dirty = runMode !== savedMode || directNode !== savedNode
  const currentModeLabel = modes.find((m) => m.value === savedMode)?.label ?? savedMode

  const onlineNodes = useMemo(() => nodes.filter((n) => n.online), [nodes])

  const save = async () => {
    setSaving(true)
    setError('')
    try {
      const res = await api.updateSystemConfig({ run_mode: runMode, direct_node: directNode })
      if (res.data) {
        setSnap(res.data)
        setRunMode(res.data.config.system.run_mode)
        setDirectNode(res.data.config.system.direct_node)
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
    setDirectNode(savedNode)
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
        <span className="tag neutral">当前生效：{currentModeLabel}</span>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            系统参数
          </h3>
          <span className="muted" style={{ fontSize: 12 }}>
            推理任务调度策略
          </span>
        </div>

        <div className="settings-field">
          <div className="settings-field__label">
            运行模式
            <span className="muted">决定 NG ROI 送检任务如何选择推理端</span>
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

          {runMode === 'direct' && (
            <div className="form-row">
              <span className="form-row__label">直连推理端</span>
              <select
                value={directNode}
                onChange={(e) => setDirectNode(e.target.value)}
                aria-label="直连推理端"
              >
                <option value="">自动（首个在线推理端）</option>
                {nodes.map((n) => (
                  <option key={n.device_id} value={n.device_id}>
                    {n.device_id}（{n.online ? '在线' : '离线'}）
                    {n.host ? ` · ${n.host}:${n.port}` : ''}
                  </option>
                ))}
              </select>
              <span className="muted" style={{ fontSize: 12 }}>
                {onlineNodes.length
                  ? `${onlineNodes.length} 台推理端在线`
                  : '暂无在线推理端，任务将退回本机引擎'}
              </span>
            </div>
          )}

          <div className="settings-actions">
            <button className="btn btn--primary" onClick={save} disabled={saving || !dirty}>
              {saving ? '保存中…' : '保存'}
            </button>
            <button className="btn" onClick={reset} disabled={!dirty || saving}>
              重置
            </button>
            <span className={dirty ? 'save-hint dirty' : 'save-hint'}>
              {dirty
                ? '有未保存的修改'
                : savedAt
                  ? `已保存 ${savedAt}`
                  : '与配置文件一致'}
            </span>
          </div>
          {error && (
            <div className="form-error">
              <Icon name="settings" size={13} />
              {error}
            </div>
          )}
        </div>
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
