import { useCallback, useEffect, useState } from 'react'
import Icon from '../components/Icon'
import { api, type DeviceItem, type DeviceList, type LoadBalanceState } from '../api/client'

const REFRESH_MS = 10_000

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

function DeviceTable({ list, empty }: { list: DeviceList | null; empty: string }) {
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
            <tr key={d.device_id} style={{ cursor: 'default' }}>
              <td>
                <span className={`status-dot ${d.online ? 'online' : 'offline'}`} />
                <span className={d.online ? 'status-text online' : 'status-text'}>
                  {d.online ? '在线' : '离线'}
                </span>
              </td>
              <td className="mono">{d.device_id}</td>
              <td>{d.name || '-'}</td>
              <td className="mono">
                {d.host ? `${d.host}${d.port ? `:${d.port}` : ''}` : '-'}
              </td>
              <td className="mono">{d.version || '-'}</td>
              <td className="mono">{ago(d.last_heartbeat_at)}</td>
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

/** 负载管理：每台在线推理机 → 分到它名下的在线 AOI 设备 */
function LoadPanel({ state }: { state: LoadBalanceState | null }) {
  if (!state) return <div className="empty-hint">加载中…</div>

  return (
    <>
      <div className="load-summary">
        <span className="tag">{state.policy_label} 策略</span>
        <span className="muted">
          在线 AOI {state.aoi_online} 台 · 在线推理机 {state.infer_online} 台 · 单机容量{' '}
          {state.capacity} 台
        </span>
        <span className="muted load-summary__right">
          分配版本 v{state.revision}
          {state.updated_at ? ` · ${state.updated_at.replace('T', ' ')}` : ''}
        </span>
      </div>

      {state.nodes.length ? (
        <div className="load-grid">
          {state.nodes.map((node) => (
            <div className="load-node" key={node.device_id}>
              <div className="load-node__head">
                <span className="status-dot online" />
                <span className="mono load-node__name">{node.device_id}</span>
                <span className={node.load >= node.capacity ? 'load-count full' : 'load-count'}>
                  {node.load}/{node.capacity}
                </span>
              </div>
              <div className="mono load-node__endpoint">{node.endpoint || '-'}</div>
              <div className="load-bar">
                <span
                  className="load-bar__fill"
                  style={{ width: `${Math.min(100, (node.load / node.capacity) * 100)}%` }}
                />
              </div>
              <div className="load-slots">
                {node.assigned.map((a) => (
                  <span className="load-slot" key={a.device_id} title={`${a.device_id} · ${a.endpoint}`}>
                    {a.device_id}
                  </span>
                ))}
                {Array.from({ length: Math.max(0, node.capacity - node.load) }).map((_, i) => (
                  <span className="load-slot empty" key={`free-${i}`}>
                    空闲
                  </span>
                ))}
              </div>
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
            {state.unassigned.map((u) => u.device_id).join('、')}
          </span>
        </div>
      )}
    </>
  )
}

export default function Devices() {
  const [aoi, setAoi] = useState<DeviceList | null>(null)
  const [infer, setInfer] = useState<DeviceList | null>(null)
  const [load, setLoad] = useState<LoadBalanceState | null>(null)

  const refresh = useCallback(() => {
    api.devices('aoi').then((r) => setAoi(r.data ?? null))
    api.devices('infer').then((r) => setInfer(r.data ?? null))
    api.loadBalance().then((r) => setLoad(r.data ?? null))
  }, [])

  useEffect(() => {
    refresh()
    const timer = window.setInterval(refresh, REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [refresh])

  const offlineAfter = aoi?.offline_after ?? infer?.offline_after ?? 90

  return (
    <div className="page">
      <div className="page__head">
        <h1 className="page__title">设备管理</h1>
        <p className="page__desc">
          已接入的 AOI 客户端与 Infer 推理端；连续 {offlineAfter} 秒无心跳判定为离线，收到心跳或重新注册即恢复在线。
        </p>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            负载管理
          </h3>
          <span className="muted" style={{ fontSize: 12 }}>
            按「系统设置 · 负载策略」动态分配，每 10 秒刷新
          </span>
        </div>
        <LoadPanel state={load} />
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            AOI 客户端
          </h3>
          <span className="muted">
            在线 {aoi?.online ?? 0} / 共 {aoi?.total ?? 0}
          </span>
        </div>
        <DeviceTable list={aoi} empty="暂无 AOI 设备注册" />
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="panel__title" style={{ margin: 0 }}>
            Infer 推理端
          </h3>
          <span className="muted">
            在线 {infer?.online ?? 0} / 共 {infer?.total ?? 0}
          </span>
        </div>
        <DeviceTable list={infer} empty="暂无 Infer 端注册" />
      </div>
    </div>
  )
}
