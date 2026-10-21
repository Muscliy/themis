import { useCallback, useEffect, useState } from 'react'
import { api, type DeviceItem, type DeviceList } from '../api/client'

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

export default function Devices() {
  const [aoi, setAoi] = useState<DeviceList | null>(null)
  const [infer, setInfer] = useState<DeviceList | null>(null)

  const load = useCallback(() => {
    api.devices('aoi').then((r) => setAoi(r.data ?? null))
    api.devices('infer').then((r) => setInfer(r.data ?? null))
  }, [])

  useEffect(() => {
    load()
    const timer = window.setInterval(load, REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [load])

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
