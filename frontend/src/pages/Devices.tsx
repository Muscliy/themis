import { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../components/Icon'
import {
  api,
  type BindingItem,
  type DeviceItem,
  type DeviceKind,
  type DeviceList,
  type LoadBalanceState,
  type LoadAoiItem,
} from '../api/client'

const REFRESH_MS = 10_000

const KIND_LABEL: Record<DeviceKind, string> = { aoi: 'AOI 客户端', infer: 'Infer 推理端' }

/** 相对时间（秒 / 分钟 / 小时前） */
function ago(iso: string): string {
  const t = new Date(iso).getTime()
  if (!t || Number.isNaN(t)) return '-'
  const s = Math.max(0, Math.floor((Date.now() - t) / 1000))
  if (s < 60) return `${s} 秒前`
  const m = Math.floor(s / 60)
  if (m < 60) return `${m} 分钟前`
  const h = Math.floor(m / 60)
  if (h < 24) return `${h} 小时前`
  return `${Math.floor(h / 24)} 天前`
}

export interface PickerOption {
  value: string
  label: string
  hint?: string
}

/**
 * 自绘下拉选择器。
 *
 * 不用原生 <select>：macOS 上它的下拉是独立的系统弹层，选完后可能短暂残留并吃掉点击，
 * 表现为「选完列表项后按钮点不动、像被冻结」。自绘列表在页面内渲染，纯本地交互，
 * 不依赖系统弹层；列表向下展开（不绝对定位），也避免被弹窗的滚动区域裁掉。
 */
function Picker({
  value,
  options,
  placeholder,
  onChange,
  up = false,
}: {
  value: string
  options: PickerOption[]
  placeholder: string
  onChange: (v: string) => void
  /** 列表向上展开（靠底部的字段用，避免盖住弹窗底部按钮） */
  up?: boolean
}) {
  const [open, setOpen] = useState(false)
  const boxRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    if (!open) return
    const onDocDown = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onDocDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDocDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  const selected = options.find((o) => o.value === value)

  return (
    <div
      className={`picker${open ? ' picker--open' : ''}${up ? ' picker--up' : ''}`}
      ref={boxRef}
    >
      <button
        type="button"
        className="picker__control"
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="listbox"
        aria-expanded={open}
      >
        <span className={`picker__value mono${selected ? '' : ' picker__value--empty'}`}>
          {selected ? selected.label : placeholder}
        </span>
        <span className={`picker__caret${open ? ' picker__caret--up' : ''}`}>
          <Icon name="chevron" size={14} />
        </span>
      </button>

      {open && (
        <div className="picker__list" role="listbox">
          {options.length === 0 && <div className="picker__empty">暂无可选设备</div>}
          {options.map((o) => {
            const active = o.value === value
            return (
              <button
                type="button"
                key={o.value}
                role="option"
                aria-selected={active}
                className={`picker__option${active ? ' picker__option--active' : ''}`}
                onClick={() => {
                  onChange(o.value)
                  setOpen(false)
                }}
              >
                <span className="picker__option-label mono">{o.label}</span>
                {o.hint && <span className="picker__option-hint">{o.hint}</span>}
                {active && <Icon name="check" size={13} />}
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}

function statusText(d: DeviceItem): string {
  if (d.online) return '在线'
  if (d.offline_forced) return '已离线（人工）'
  return '离线'
}

/** 一列设备的表格；点行打开详情 */
function DeviceTable({
  list,
  empty,
  onSelect,
}: {
  list: DeviceList | null
  empty: string
  onSelect: (d: DeviceItem) => void
}) {
  const items: DeviceItem[] = list?.items ?? []
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>状态</th>
            <th>设备 ID</th>
            <th>名称</th>
            <th>地址</th>
            <th>版本</th>
            <th>最后心跳</th>
            <th>注册时间</th>
          </tr>
        </thead>
        <tbody>
          {items.map((d) => (
            <tr
              key={d.device_id}
              className="device-row"
              onClick={() => onSelect(d)}
              title="查看设备详情"
            >
              <td>
                <span className={`status-dot ${d.online ? 'online' : 'offline'}`} />
                <span className={d.online ? 'status-text online' : 'status-text'}>
                  {statusText(d)}
                </span>
                {d.manual && <span className="tag tag--manual">手动注册</span>}
              </td>
              <td className="mono">{d.device_id}</td>
              <td>{d.name || '-'}</td>
              <td className="mono">
                {d.host ? `${d.host}${d.port ? `:${d.port}` : ''}` : '-'}
              </td>
              <td className="mono">{d.version || '-'}</td>
              <td className="mono">{d.manual ? '-' : ago(d.last_heartbeat_at)}</td>
              <td className="mono">{d.registered_at?.replace('T', ' ')}</td>
            </tr>
          ))}
          {!items.length && (
            <tr>
              <td colSpan={7} className="table-empty">
                {empty}
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  )
}

/** 单台 AOI 的分配来源标签 */
function AoiChip({ aoi }: { aoi: LoadAoiItem }) {
  const manual = aoi.source === 'manual'
  const cls = ['load-slot', manual ? 'manual' : '', aoi.degraded ? 'degraded' : '']
    .filter(Boolean)
    .join(' ')

  let tip = aoi.device_id
  if (manual) {
    tip = aoi.degraded
      ? `手动指定 ${aoi.binding}（离线，暂由 ${aoi.infer_device_id || '本机'} 承接）`
      : `手动指定 ${aoi.binding}`
  }

  return (
    <span className={cls} title={tip}>
      {manual && <Icon name="pin" size={11} />}
      {aoi.device_id}
    </span>
  )
}

/** 负载管理：每台在线推理机 → 分到它名下的在线 AOI 设备 */
function LoadPanel({
  state,
  error,
  onRetry,
}: {
  state: LoadBalanceState | null
  error: string
  onRetry: () => void
}) {
  const errorBar = error && (
    <div className="load-error">
      <Icon name="devices" size={14} />
      <span>
        负载分配加载失败：{error}
        {state ? '（当前显示最近一次结果）' : ''}
      </span>
      <button className="btn btn--sm" onClick={onRetry}>
        重试
      </button>
    </div>
  )

  if (!state) {
    return errorBar || <div className="empty-hint">加载中…</div>
  }

  const manualTotal = state.nodes.reduce((s, n) => s + n.manual_count, 0)

  return (
    <>
      {errorBar}
      <div className="load-summary">
        <span className="tag">{state.policy_label} 策略</span>
        <span className="muted">
          在线 AOI {state.aoi_online} 台 · 在线推理机 {state.infer_online} / 共{' '}
          {state.infer_total} 台 · 单机容量 {state.capacity} 台
        </span>
        {manualTotal > 0 && <span className="tag active-tag">手动 {manualTotal} 台</span>}
        <span className="muted load-summary__right">
          分配版本 v{state.revision}
          {state.updated_at ? ` · ${state.updated_at.replace('T', ' ')}` : ''}
        </span>
      </div>

      <div className="load-legend">
        <span>
          <Icon name="pin" size={12} /> 手动指定
        </span>
        <span>
          <span className="legend-dot" /> 动态分配
        </span>
      </div>

      {state.nodes.length ? (
        <div className="load-grid">
          {state.nodes.map((node) => (
            <div className={node.online ? 'load-node' : 'load-node offline'} key={node.device_id}>
              <div className="load-node__head">
                <span className={`status-dot ${node.online ? 'online' : 'offline'}`} />
                <span className={`mono load-node__name${node.online ? '' : ' offline'}`}>
                  {node.device_id}
                </span>
                {node.online && node.manual_count > 0 && (
                  <span className="load-manual" title="手动指定数量">
                    <Icon name="pin" size={11} />
                    {node.manual_count}
                  </span>
                )}
                {node.online ? (
                  <span className={node.load >= node.capacity ? 'load-count full' : 'load-count'}>
                    {node.load}/{node.capacity}
                  </span>
                ) : (
                  <span className="load-offline-tag">离线</span>
                )}
              </div>
              <div className="mono load-node__endpoint">{node.endpoint || '-'}</div>
              {node.online ? (
                <>
                  <div className="load-bar">
                    <span
                      className="load-bar__fill"
                      style={{ width: `${Math.min(100, (node.load / node.capacity) * 100)}%` }}
                    />
                  </div>
                  <div className="load-slots">
                    {node.assigned.map((a) => (
                      <AoiChip key={a.device_id} aoi={a} />
                    ))}
                    {Array.from({ length: Math.max(0, node.capacity - node.load) }).map(
                      (_, i) => (
                        <span className="load-slot empty" key={`free-${i}`}>
                          空闲
                        </span>
                      ),
                    )}
                  </div>
                </>
              ) : (
                <>
                  {node.assigned.length > 0 && (
                    <div className="load-slots">
                      {node.assigned.map((a) => (
                        <AoiChip key={a.device_id} aoi={a} />
                      ))}
                    </div>
                  )}
                  <div className="load-node__note">
                    {node.assigned.length > 0
                      ? '直连模式：不迁移，等待该推理机恢复'
                      : `最后心跳 ${ago(node.last_heartbeat_at)} · ${
                          state.run_mode === 'direct'
                            ? '直连模式不迁移，当前无归属 AOI'
                            : '原有 AOI 已动态迁移到其他推理机'
                        }`}
                  </div>
                </>
              )}
            </div>
          ))}
        </div>
      ) : (
        <div className="empty-hint">暂无在线推理机，AOI 无法分配</div>
      )}

      {state.unassigned.length > 0 && (
        <div className="load-warn">
          <Icon name="devices" size={14} />
          <span>
            有 {state.unassigned.length} 台 AOI 未分配（推理机容量不足）：
            {state.unassigned.map((u) => u.device_id).join('、')}。可在右上角手动指定。
          </span>
        </div>
      )}
    </>
  )
}

/** 手动指定弹窗 */
function BindModal({
  open,
  aoi,
  infer,
  onClose,
  onChanged,
}: {
  open: boolean
  aoi: DeviceItem[]
  infer: DeviceItem[]
  onClose: () => void
  onChanged: () => void
}) {
  const [bindings, setBindings] = useState<BindingItem[]>([])
  const [aoiId, setAoiId] = useState('')
  const [inferId, setInferId] = useState('')
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [done, setDone] = useState('')

  useEffect(() => {
    if (!open) return
    setError('')
    setDone('')
    setConfirming(false)
    api.bindings().then((r) => setBindings(r.data ?? []))
  }, [open])

  const current = bindings.find((b) => b.aoi_device_id === aoiId)

  const pickAoi = (id: string) => {
    setAoiId(id)
    setError('')
    setDone('')
    setConfirming(false)
    const b = bindings.find((x) => x.aoi_device_id === id)
    setInferId(b?.infer_device_id ?? '')
    setNote(b?.note ?? '')
  }

  const save = async () => {
    if (!aoiId || !inferId) {
      setError('请选择 AOI 与目标推理机')
      return
    }
    setSaving(true)
    setError('')
    try {
      await api.setBinding(aoiId, inferId, note)
      setDone('已保存，分配立即生效')
      const r = await api.bindings()
      setBindings(r.data ?? [])
      onChanged()
    } catch (e) {
      setError(e instanceof Error ? e.message : '保存失败')
    } finally {
      setSaving(false)
    }
  }

  const remove = async () => {
    setSaving(true)
    setError('')
    try {
      await api.removeBinding(aoiId)
      setDone('已解除，恢复动态分配')
      setConfirming(false)
      const r = await api.bindings()
      setBindings(r.data ?? [])
      setInferId('')
      setNote('')
      onChanged()
    } catch (e) {
      setError(e instanceof Error ? e.message : '解除失败')
    } finally {
      setSaving(false)
    }
  }

  if (!open) return null

  return (
    <div className="modal-mask" onClick={onClose}>
      <div className="modal modal--form" onClick={(e) => e.stopPropagation()}>
        <div className="modal__head">
          <h3 className="modal__title" style={{ margin: 0 }}>
            手动指定负载
          </h3>
          <button className="icon-btn" onClick={onClose} title="关闭">
            <Icon name="close" size={16} />
          </button>
        </div>

        <div className="modal__body">
          <p className="muted modal__hint">
            手动建立 AOI → 推理机的固定映射，优先级最高，均衡器不会改动它。
          </p>

          <div className="bind-form">
            <div className="bind-field">
              <span className="bind-field__label">AOI 设备</span>
              <Picker
                value={aoiId}
                placeholder="选择 AOI…"
                options={aoi.map((d) => ({
                  value: d.device_id,
                  label: d.device_id,
                  hint: d.online ? '' : '离线',
                }))}
                onChange={pickAoi}
              />
            </div>

            <div className="bind-field">
              <span className="bind-field__label">目标推理机</span>
              <Picker
                up
                value={inferId}
                placeholder="选择推理机…"
                options={infer.map((d) => ({
                  value: d.device_id,
                  label: d.device_id,
                  hint: [d.online ? '' : '离线', d.host ? `${d.host}:${d.port}` : '']
                    .filter(Boolean)
                    .join(' · '),
                }))}
                onChange={setInferId}
              />
            </div>

            <label className="bind-field">
              <span className="bind-field__label">备注（可选）</span>
              <input
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="如：产线 A 固定、炉前专用"
                maxLength={256}
              />
            </label>
          </div>

          {/* 固定占位：选中 AOI 前后高度一致，底部按钮不会跳动 */}
          <div className={current ? 'bind-current' : 'bind-current bind-current--empty'}>
            {current ? (
              <>
                当前已手动指定：{current.aoi_device_id} → {current.infer_device_id}
                {current.note ? `（${current.note}）` : ''}
              </>
            ) : (
              '当前未手动指定，保存后由负载策略动态分配'
            )}
          </div>

          <div className="modal__msg">
            {done && <span className="bind-done">{done}</span>}
            {error && <span className="form-error">{error}</span>}
          </div>

          {confirming && (
            <div className="confirm-box">
              <span>确定解除 {aoiId} 的手动指定？解除后由负载策略动态分配。</span>
              <div className="confirm-box__actions">
                <button className="btn btn--sm" onClick={() => setConfirming(false)}>
                  取消
                </button>
                <button className="btn btn--sm btn--danger" onClick={remove} disabled={saving}>
                  解除
                </button>
              </div>
            </div>
          )}
        </div>

        <div className="modal__foot">
          <button
            className="btn btn--sm btn--danger-ghost"
            onClick={() => setConfirming(true)}
            // 始终占位，仅在没有绑定时隐藏，避免底部按钮左右跳动
            style={{ visibility: current ? 'visible' : 'hidden' }}
            disabled={!current}
          >
            解除指定
          </button>
          <span style={{ flex: 1 }} />
          <button className="btn btn--sm" onClick={onClose}>
            关闭
          </button>
          <button className="btn btn--sm btn--primary" onClick={save} disabled={saving}>
            {saving ? '保存中…' : '保存'}
          </button>
        </div>
      </div>
    </div>
  )
}

/** 手动注册设备弹窗 */
function ManualRegisterModal({
  kind,
  open,
  existing,
  onClose,
  onSaved,
}: {
  kind: DeviceKind
  open: boolean
  existing: DeviceItem[]
  onClose: () => void
  onSaved: () => void
}) {
  const [deviceId, setDeviceId] = useState('')
  const [name, setName] = useState('')
  const [host, setHost] = useState('')
  const [port, setPort] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!open) return
    setDeviceId('')
    setName('')
    setHost('')
    setPort('')
    setError('')
    setSaving(false)
  }, [open])

  if (!open) return null

  const submit = async () => {
    const id = deviceId.trim()
    if (!id) {
      setError('设备 ID 必填')
      return
    }
    if (existing.some((d) => d.device_id === id)) {
      setError(`设备 ID 已存在：${id}（请先删除原记录，或换一个 ID）`)
      return
    }
    const portNum = port.trim() ? Number(port.trim()) : 0
    if (port.trim() && (!Number.isInteger(portNum) || portNum < 0 || portNum > 65535)) {
      setError('端口必须是 0-65535 的整数')
      return
    }
    setSaving(true)
    setError('')
    try {
      await api.manualRegister(kind, {
        device_id: id,
        name: name.trim(),
        host: host.trim(),
        port: portNum,
      })
      onSaved()
      onClose()
    } catch (e) {
      setError(e instanceof Error ? e.message : '注册失败')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="modal-mask" onClick={onClose}>
      <div className="modal modal--form" onClick={(e) => e.stopPropagation()}>
        <div className="modal__head">
          <h3 className="modal__title" style={{ margin: 0 }}>
            手动注册 {KIND_LABEL[kind]}
          </h3>
          <button className="icon-btn" onClick={onClose} title="关闭">
            <Icon name="close" size={16} />
          </button>
        </div>

        <div className="modal__body">
          <p className="muted modal__hint">
            用于登记现场还没部署客户端的设备。
            <strong style={{ color: 'var(--text)' }}>手动注册的设备不依赖心跳，默认一直在线</strong>
            ，需要离线时在「设备详情」里切换。
          </p>

          <div className="bind-form">
            <label className="bind-field">
              <span className="bind-field__label">
                设备 ID <span className="required">*</span>
              </span>
              <input
                value={deviceId}
                onChange={(e) => setDeviceId(e.target.value)}
                placeholder={kind === 'aoi' ? '如 mis-aoi-07' : '如 mis-infer-08'}
                maxLength={64}
                autoFocus
              />
            </label>

            <label className="bind-field">
              <span className="bind-field__label">名称</span>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="如 产线A-贴片机"
                maxLength={128}
              />
            </label>

            <div className="bind-row">
              <label className="bind-field">
                <span className="bind-field__label">地址</span>
                <input
                  value={host}
                  onChange={(e) => setHost(e.target.value)}
                  placeholder="如 192.168.1.20"
                  maxLength={128}
                  className="mono"
                />
              </label>
              <label className="bind-field bind-field--port">
                <span className="bind-field__label">端口</span>
                <input
                  value={port}
                  onChange={(e) => setPort(e.target.value)}
                  placeholder={kind === 'aoi' ? '9007' : '9108'}
                  inputMode="numeric"
                  className="mono"
                />
              </label>
            </div>
          </div>

          <div className="modal__msg">
            {error && <span className="form-error">{error}</span>}
          </div>
        </div>

        <div className="modal__foot">
          <span style={{ flex: 1 }} />
          <button className="btn btn--sm" onClick={onClose}>
            取消
          </button>
          <button className="btn btn--sm btn--primary" onClick={submit} disabled={saving}>
            {saving ? '注册中…' : '注册'}
          </button>
        </div>
      </div>
    </div>
  )
}

/** 设备详情弹窗：在线切换 + 手动注册设备可删除 */
function DeviceDetailModal({
  device,
  open,
  onClose,
  onChanged,
  onDeleted,
}: {
  device: DeviceItem | null
  open: boolean
  onClose: () => void
  onChanged: () => void
  onDeleted: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [confirming, setConfirming] = useState(false)

  useEffect(() => {
    if (!open) return
    setBusy(false)
    setError('')
    setConfirming(false)
  }, [open, device?.device_id])

  if (!open || !device) return null

  const d = device
  const toggle = async () => {
    setBusy(true)
    setError('')
    try {
      await api.setDevicePresence(d.kind as DeviceKind, d.device_id, !d.online)
      onChanged()
    } catch (e) {
      setError(e instanceof Error ? e.message : '切换失败')
    } finally {
      setBusy(false)
    }
  }

  const remove = async () => {
    setBusy(true)
    setError('')
    try {
      await api.unregisterDevice(d.kind as DeviceKind, d.device_id)
      setConfirming(false)
      onDeleted()
      onClose()
    } catch (e) {
      setError(e instanceof Error ? e.message : '删除失败')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="modal-mask" onClick={onClose}>
      <div className="modal modal--detail" onClick={(e) => e.stopPropagation()}>
        <div className="modal__head">
          <h3 className="modal__title" style={{ margin: 0 }}>
            设备详情
          </h3>
          <button className="icon-btn" onClick={onClose} title="关闭">
            <Icon name="close" size={16} />
          </button>
        </div>

        <div className="modal__body">
          <div className="device-detail">
            <div className="device-detail__row">
              <span className="device-detail__label">设备 ID</span>
              <span className="device-detail__value mono">{d.device_id}</span>
            </div>
            <div className="device-detail__row">
              <span className="device-detail__label">类型</span>
              <span className="device-detail__value">{d.kind_label}</span>
            </div>
            <div className="device-detail__row">
              <span className="device-detail__label">名称</span>
              <span className="device-detail__value">{d.name || '-'}</span>
            </div>
            <div className="device-detail__row">
              <span className="device-detail__label">地址</span>
              <span className="device-detail__value mono">
                {d.host ? `${d.host}${d.port ? `:${d.port}` : ''}` : '-'}
              </span>
            </div>
            <div className="device-detail__row">
              <span className="device-detail__label">来源</span>
              <span className="device-detail__value">
                {d.manual ? <span className="tag tag--manual">手动注册</span> : '客户端自动注册'}
              </span>
            </div>
            <div className="device-detail__row">
              <span className="device-detail__label">版本</span>
              <span className="device-detail__value mono">{d.version || '-'}</span>
            </div>
            <div className="device-detail__row">
              <span className="device-detail__label">最后心跳</span>
              <span className="device-detail__value">
                {d.manual ? '-' : ago(d.last_heartbeat_at)}
                {!d.manual && (
                  <span className="muted mono" style={{ marginLeft: 8, fontSize: 12 }}>
                    {d.last_heartbeat_at?.replace('T', ' ')}
                  </span>
                )}
              </span>
            </div>
            <div className="device-detail__row">
              <span className="device-detail__label">注册时间</span>
              <span className="device-detail__value mono">
                {d.registered_at?.replace('T', ' ')}
              </span>
            </div>
          </div>

          <div className="switch-row">
            <div className="switch-row__text">
              <div className="switch-row__title">
                <span className={`status-dot ${d.online ? 'online' : 'offline'}`} />
                {statusText(d)}
                <span className="muted" style={{ marginLeft: 8, fontSize: 12 }}>
                  {d.online ? '参与负载分配' : '不参与负载分配'}
                </span>
              </div>
              <div className="switch-row__hint">
                {d.manual
                  ? '手动注册的设备不依赖心跳，默认在线；关闭开关即置为离线。'
                  : '关闭开关会强制该设备离线（忽略心跳），用于维护期间暂停接入。'}
              </div>
            </div>
            <div
              className={`switch ${d.online ? 'on' : ''} ${busy ? 'switch--busy' : ''}`}
              role="switch"
              aria-checked={d.online}
              title={d.online ? '切换为离线' : '切换为在线'}
              onClick={busy ? undefined : toggle}
            />
          </div>

          {error && <div className="form-error">{error}</div>}

          {confirming && (
            <div className="confirm-box">
              <span>
                确定删除 {d.device_id}？将同时清理它的负载分配记录，且无法恢复；需要时请重新手动注册。
              </span>
              <div className="confirm-box__actions">
                <button className="btn btn--sm" onClick={() => setConfirming(false)}>
                  取消
                </button>
                <button className="btn btn--sm btn--danger" onClick={remove} disabled={busy}>
                  删除
                </button>
              </div>
            </div>
          )}
        </div>

        <div className="modal__foot">
          {d.manual ? (
            <button
              className="btn btn--sm btn--danger-ghost"
              onClick={() => setConfirming(true)}
              disabled={busy}
            >
              <Icon name="trash" size={13} />
              <span style={{ marginLeft: 4 }}>删除设备</span>
            </button>
          ) : (
            <span className="muted" style={{ fontSize: 12 }}>
              自动注册的设备由客户端管理，如需移除请用 aoi rm / infer rm
            </span>
          )}
          <span style={{ flex: 1 }} />
          <button className="btn btn--sm" onClick={onClose}>
            关闭
          </button>
        </div>
      </div>
    </div>
  )
}

export default function Devices() {
  const [aoi, setAoi] = useState<DeviceList | null>(null)
  const [infer, setInfer] = useState<DeviceList | null>(null)
  const [load, setLoad] = useState<LoadBalanceState | null>(null)
  const [loadError, setLoadError] = useState('')
  const [bindOpen, setBindOpen] = useState(false)
  const [manualKind, setManualKind] = useState<DeviceKind | null>(null)
  const [detail, setDetail] = useState<DeviceItem | null>(null)

  const refresh = useCallback(() => {
    api.devices('aoi').then((r) => setAoi(r.data ?? null)).catch(() => {})
    api.devices('infer').then((r) => setInfer(r.data ?? null)).catch(() => {})
    api
      .loadBalance()
      .then((r) => {
        setLoad(r.data ?? null)
        setLoadError('')
      })
      .catch((e) => setLoadError(e instanceof Error ? e.message : '加载失败'))
  }, [])

  // 弹窗打开时暂停后台轮询：数据一刷新就会重渲染，
  // 原生 select 的下拉会被打断，按钮位置也可能在按下与抬起之间变化（表现为点不动/卡顿）
  const modalOpen = bindOpen || manualKind !== null || detail !== null

  useEffect(() => {
    refresh()
    if (modalOpen) return
    const timer = window.setInterval(refresh, REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [refresh, modalOpen])

  const offlineAfter = aoi?.offline_after ?? infer?.offline_after ?? 90

  /** 刷新后同步详情弹窗里的设备（避免显示旧状态） */
  useEffect(() => {
    if (!detail) return
    const pool = [...(aoi?.items ?? []), ...(infer?.items ?? [])]
    const fresh = pool.find((d) => d.device_id === detail.device_id)
    if (fresh && fresh !== detail) setDetail(fresh)
    if (!fresh) setDetail(null)
  }, [aoi, infer, detail])

  return (
    <div className="page">
      <div className="page__head">
        <h1 className="page__title">设备管理</h1>
        <p className="page__desc">
          已接入的 AOI 客户端与 Infer 推理端；连续 {offlineAfter} 秒无心跳判定为离线。
          手动注册的设备不依赖心跳、默认在线，点击任意一行查看详情。
        </p>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            负载管理
          </h3>
          <div className="panel-head__actions">
            <span className="muted" style={{ fontSize: 12, marginRight: 10 }}>
              按「系统设置 · 负载策略」动态分配，每 10 秒刷新
            </span>
            <button className="btn btn--sm" onClick={() => setBindOpen(true)} title="手动指定负载">
              <Icon name="pin" size={13} />
              <span style={{ marginLeft: 4 }}>手动指定</span>
            </button>
          </div>
        </div>
        <LoadPanel state={load} error={loadError} onRetry={refresh} />
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            AOI 客户端
          </h3>
          <div className="panel-head__actions">
            <span className="muted" style={{ marginRight: 10 }}>
              在线 {aoi?.online ?? 0} / 共 {aoi?.total ?? 0}
            </span>
            <button
              className="btn btn--sm"
              onClick={() => setManualKind('aoi')}
              title="手动注册 AOI 设备"
            >
              <Icon name="plus" size={13} />
              <span style={{ marginLeft: 4 }}>手动注册</span>
            </button>
          </div>
        </div>
        <DeviceTable
          list={aoi}
          empty="暂无 AOI 设备注册"
          onSelect={(d) => setDetail(d)}
        />
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            Infer 推理端
          </h3>
          <div className="panel-head__actions">
            <span className="muted" style={{ marginRight: 10 }}>
              在线 {infer?.online ?? 0} / 共 {infer?.total ?? 0}
            </span>
            <button
              className="btn btn--sm"
              onClick={() => setManualKind('infer')}
              title="手动注册推理端"
            >
              <Icon name="plus" size={13} />
              <span style={{ marginLeft: 4 }}>手动注册</span>
            </button>
          </div>
        </div>
        <DeviceTable
          list={infer}
          empty="暂无 Infer 端注册"
          onSelect={(d) => setDetail(d)}
        />
      </div>

      <BindModal
        open={bindOpen}
        aoi={aoi?.items ?? []}
        infer={infer?.items ?? []}
        onClose={() => setBindOpen(false)}
        onChanged={refresh}
      />

      <ManualRegisterModal
        kind={manualKind ?? 'aoi'}
        open={manualKind !== null}
        existing={manualKind === 'infer' ? infer?.items ?? [] : aoi?.items ?? []}
        onClose={() => setManualKind(null)}
        onSaved={refresh}
      />

      <DeviceDetailModal
        device={detail}
        open={detail !== null}
        onClose={() => setDetail(null)}
        onChanged={refresh}
        onDeleted={refresh}
      />
    </div>
  )
}
