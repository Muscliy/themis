import { Fragment, useCallback, useEffect, useMemo, useState } from 'react'
import {
  api,
  scenarioLabel,
  type RecordItem,
  type RecordList,
  type ScenarioMeta,
  type DefectType,
  type RoiItem,
  type InferenceResultItem,
} from '../api/client'

const fmtNum = (v?: number, digits = 2): string =>
  v === undefined || v === null || Number.isNaN(v) ? '-' : v.toFixed(digits)

const EXTRA_LABELS: Record<string, string> = {
  machine: '设备机型',
  operator: '操作员',
  recipe: '检测程式',
  light: '光源模式',
}

interface Filters {
  scenario: string
  defect_type: string
  line: string
  part_ref: string
  page: number
}

interface Detail {
  record: RecordItem
  rois: RoiItem[]
  results: InferenceResultItem[]
}

const PAGE_SIZE = 10

export default function DataManagement() {
  const [meta, setMeta] = useState<Record<string, ScenarioMeta> | null>(null)
  const [list, setList] = useState<RecordList | null>(null)
  const [detail, setDetail] = useState<Detail | null>(null)
  const [filters, setFilters] = useState<Filters>({
    scenario: '',
    defect_type: '',
    line: '',
    part_ref: '',
    page: 1,
  })

  useEffect(() => {
    api.recordsMeta().then((r) => setMeta(r.data?.scenarios ?? null))
  }, [])

  useEffect(() => {
    api
      .listRecords({ ...filters, page_size: PAGE_SIZE })
      .then((r) => setList(r.data))
  }, [filters])

  const openDetail = useCallback((id: number) => {
    api.getRecord(id).then((r) => setDetail(r.data))
  }, [])

  // 支持通过 ?detail=<id> 直接打开详情（便于分享/深链）
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get('detail')
    if (id) openDetail(Number(id))
  }, [openDetail])

  const defectOptions: DefectType[] = useMemo(() => {
    if (!meta) return []
    const scenarios = filters.scenario ? [filters.scenario] : Object.keys(meta)
    // 两个场景共用同一套缺陷字典，按 code 去重
    const seen = new Map<string, DefectType>()
    for (const s of scenarios) {
      for (const d of meta[s]?.defects ?? []) seen.set(d.code, d)
    }
    return [...seen.values()]
  }, [meta, filters.scenario])

  const totalPages = list ? Math.ceil(list.total / PAGE_SIZE) : 1

  const set = (k: keyof Filters, v: string | number) =>
    setFilters((prev) => ({ ...prev, [k]: v, page: k === 'page' ? (v as number) : 1 }))

  return (
    <div className="page">
      <h1 className="page__title">数据管理</h1>
      <p className="page__desc">AOI检测记录，与ROI数据</p>

      <div className="filter-bar">
        <select
          className="select"
          value={filters.scenario}
          onChange={(e) => set('scenario', e.target.value)}
        >
          <option value="">全部场景</option>
          {meta &&
            Object.entries(meta).map(([code, s]) => (
              <option key={code} value={code}>
                {s.name}
              </option>
            ))}
        </select>

        <select
          className="select"
          value={filters.defect_type}
          onChange={(e) => set('defect_type', e.target.value)}
        >
          <option value="">全部缺陷类型</option>
          {defectOptions.map((d) => (
            <option key={d.code} value={d.code}>
              {d.name}
            </option>
          ))}
        </select>

        <select
          className="select"
          value={filters.line}
          onChange={(e) => set('line', e.target.value)}
        >
          <option value="">全部线体</option>
          {['L1', 'L2', 'L3'].map((l) => (
            <option key={l} value={l}>
              {l}
            </option>
          ))}
        </select>

        <input
          className="input"
          placeholder="搜索位号 / 料号"
          value={filters.part_ref}
          onChange={(e) => set('part_ref', e.target.value)}
        />

        <span className="filter-bar__total">共 {list?.total ?? 0} 条</span>
      </div>

      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>ID</th>
              <th>板卡序列号</th>
              <th>场景</th>
              <th>缺陷类型</th>
              <th>位号</th>
              <th>料号</th>
              <th>线体</th>
              <th>检测时间</th>
              <th>状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {(list?.items ?? []).map((r) => (
              <tr key={r.id} onClick={() => openDetail(r.id)}>
                <td>{r.id}</td>
                <td className="mono">{r.board_serial}</td>
                <td>
                  <span className={`tag ${r.scenario}`}>{scenarioLabel(r.scenario)}</span>
                </td>
                <td>{r.defect_name}</td>
                <td>{r.part_ref}</td>
                <td className="mono">{r.part_no || '-'}</td>
                <td>{r.line}</td>
                <td className="mono">{r.detected_at?.replace('T', ' ')}</td>
                <td>{r.status === 'inferred' ? '已推理' : '待处理'}</td>
                <td>
                  <button
                    className="btn btn--ghost"
                    onClick={(e) => {
                      e.stopPropagation()
                      openDetail(r.id)
                    }}
                  >
                    详情
                  </button>
                </td>
              </tr>
            ))}
            {!list?.items.length && (
              <tr>
                <td colSpan={10} className="table-empty">
                  暂无数据
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="pagination">
        <button
          className="btn btn--ghost"
          disabled={filters.page <= 1}
          onClick={() => set('page', filters.page - 1)}
        >
          上一页
        </button>
        <span className="pagination__info">
          {filters.page} / {totalPages}
        </span>
        <button
          className="btn btn--ghost"
          disabled={filters.page >= totalPages}
          onClick={() => set('page', filters.page + 1)}
        >
          下一页
        </button>
      </div>

      {detail && <DetailModal detail={detail} onClose={() => setDetail(null)} />}
    </div>
  )
}

function DetailModal({ detail, onClose }: { detail: Detail; onClose: () => void }) {
  const { record, rois, results } = detail
  return (
    <div className="modal-mask" onClick={onClose}>
      <div className="modal modal--lg" onClick={(e) => e.stopPropagation()}>
        <div className="modal__head">
          <h3 className="modal__title" style={{ margin: 0 }}>
            记录详情 #{record.id}
          </h3>
          <button className="btn btn--ghost" onClick={onClose}>
            关闭
          </button>
        </div>

        <div className="modal__body">
        <div className="drawer__section">
          <h4 className="drawer__subtitle">元数据</h4>
          <dl className="kv">
            <dt>PCB 编号</dt>
            <dd className="mono">{record.board_serial || '-'}</dd>
            <dt>拼板编号</dt>
            <dd className="mono">{record.panel_id || '-'}</dd>
            <dt>料号</dt>
            <dd className="mono">{record.part_no || '-'}</dd>
            <dt>条形码</dt>
            <dd className="mono">{record.barcode || '-'}</dd>
            <dt>场景</dt>
            <dd>{scenarioLabel(record.scenario)}</dd>
            <dt>缺陷类型</dt>
            <dd>{record.defect_name}</dd>
            <dt>NG 名称</dt>
            <dd>{record.ng_name || record.defect_name || '-'}</dd>
            <dt>位号</dt>
            <dd>{record.part_ref || '-'}</dd>
            <dt>X 偏移</dt>
            <dd className="mono">{fmtNum(record.offset_x)} mm</dd>
            <dt>Y 偏移</dt>
            <dd className="mono">{fmtNum(record.offset_y)} mm</dd>
            <dt>距离</dt>
            <dd className="mono">{fmtNum(record.distance)} mm</dd>
            <dt>角度</dt>
            <dd className="mono">{fmtNum(record.angle, 1)}°</dd>
            <dt>线体 / 设备</dt>
            <dd>
              {record.line} / {record.station_id}
            </dd>
            <dt>检测时间</dt>
            <dd className="mono">{record.detected_at?.replace('T', ' ')}</dd>
          </dl>
          {record.extra && Object.keys(record.extra).length > 0 && (
            <>
              <h4 className="drawer__subtitle" style={{ marginTop: 16 }}>
                其他信息
              </h4>
              <dl className="kv">
                {Object.entries(record.extra).map(([k, v]) => (
                  <Fragment key={k}>
                    <dt>{EXTRA_LABELS[k] ?? k}</dt>
                    <dd className="mono">{String(v ?? '-')}</dd>
                  </Fragment>
                ))}
              </dl>
            </>
          )}
        </div>

        <div className="drawer__section">
          <h4 className="drawer__subtitle">ROI 图像</h4>
          <div className="roi-grid">
            {rois.map((roi) => (
              <div key={roi.id} className="roi-item">
                <img
                  className="roi-item__img"
                  src={`/api/v1/records/${record.id}/rois/${roi.id}/image`}
                  alt={`ROI ${roi.id}`}
                />
                <div className="roi-item__meta">
                  ({roi.x},{roi.y}) {roi.w}×{roi.h}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="drawer__section">
          <h4 className="drawer__subtitle">AI 推理结果</h4>
          {results.length === 0 && <p className="muted">尚未推理</p>}
          {results.map((r) => (
            <div key={r.id} className="result-row">
              <span className={`tag ${r.is_defect ? 'defect' : 'overkill'}`}>
                {r.category_name}
              </span>
              <span className="mono">置信度 {(r.confidence * 100).toFixed(1)}%</span>
              <span className="muted">{r.model_version}</span>
            </div>
          ))}
        </div>
        </div>
      </div>
    </div>
  )
}
