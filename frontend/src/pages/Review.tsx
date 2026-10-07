import { useCallback, useEffect, useState } from 'react'
import {
  api,
  scenarioLabel,
  type ReviewRecord,
  type RoiItem,
  type DefectType,
} from '../api/client'

interface Detail {
  record: ReviewRecord
  rois: RoiItem[]
}

export default function Review() {
  const [queue, setQueue] = useState<ReviewRecord[]>([])
  const [total, setTotal] = useState(0)
  const [scenario, setScenario] = useState('')
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [detail, setDetail] = useState<Detail | null>(null)
  const [defects, setDefects] = useState<DefectType[]>([])
  const [corrected, setCorrected] = useState('')
  const [correcting, setCorrecting] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  const loadQueue = useCallback(() => {
    api.reviewQueue(scenario || undefined).then((r) => {
      const items = r.data?.items ?? []
      setQueue(items)
      setTotal(r.data?.total ?? 0)
      if (items.length && selectedId === null) {
        setSelectedId(items[0].id)
      }
    })
  }, [scenario, selectedId])

  useEffect(() => {
    loadQueue()
  }, [loadQueue])

  useEffect(() => {
    api.recordsMeta().then((r) => {
      const scenarios = r.data?.scenarios ?? {}
      const all = Object.values(scenarios).flatMap((s) => s.defects ?? [])
      setDefects(all)
    })
  }, [])

  useEffect(() => {
    if (selectedId === null) {
      setDetail(null)
      return
    }
    api.reviewDetail(selectedId).then((r) => {
      setDetail(r.data ?? null)
      setCorrected('')
      setCorrecting(false)
    })
  }, [selectedId])

  const submit = useCallback(
    async (label: string, category = '') => {
      if (selectedId === null) return
      setSubmitting(true)
      try {
        await api.submitLabel(selectedId, label, category)
        const next = queue.find((q) => q.id !== selectedId)
        setSelectedId(next ? next.id : null)
        setSubmitting(false)
        loadQueue()
      } catch {
        setSubmitting(false)
      }
    },
    [selectedId, queue, loadQueue],
  )

  const record = detail?.record
  const scenarioDefects = record
    ? defects.filter((d) => {
        const s = record.scenario
        return s === 'pre_reflow'
          ? ['missing_component', 'offset', 'wrong_component', 'reversed_polarity', 'tombstone', 'paste_bridge', 'insufficient_paste'].includes(d.code)
          : ['bridge', 'insufficient_solder', 'cold_joint', 'solder_ball', 'lifted_lead', 'cold_solder', 'void'].includes(d.code)
      })
    : defects

  return (
    <div className="page page--review">
      <div className="page__head">
        <div>
          <h1 className="page__title">智能复判</h1>
          <p className="page__desc">低置信度结果人工最终判定</p>
        </div>
        <select
          className="select"
          value={scenario}
          onChange={(e) => {
            setScenario(e.target.value)
            setSelectedId(null)
          }}
        >
          <option value="">全部场景</option>
          <option value="pre_reflow">炉前</option>
          <option value="post_reflow">炉后</option>
        </select>
      </div>

      <div className="review-layout">
        <div className="review-queue panel">
          <div className="review-queue__head">
            <span className="panel__title" style={{ margin: 0 }}>
              待复判队列
            </span>
            <span className="muted">共 {total} 条</span>
          </div>
          <div className="review-queue__list">
            {queue.map((item) => (
              <div
                key={item.id}
                className={`review-queue-item ${item.id === selectedId ? 'active' : ''}`}
                onClick={() => setSelectedId(item.id)}
              >
                <div className="review-queue-item__top">
                  <span className={`tag ${item.scenario}`}>{scenarioLabel(item.scenario)}</span>
                  <span className="review-queue-item__defect">{item.defect_name}</span>
                </div>
                <div className="review-queue-item__meta mono">
                  {item.board_serial} · {item.part_ref} · 置信度{' '}
                  {(item.ai_confidence * 100).toFixed(1)}%
                </div>
              </div>
            ))}
            {!queue.length && (
              <div className="table-empty">暂无待复判记录</div>
            )}
          </div>
        </div>

        <div className="review-detail panel">
          {!record && <div className="table-empty">选择左侧记录查看详情</div>}

          {record && (
            <>
              <div className="review-detail__head">
                <div>
                  <div className="review-detail__title">
                    #{record.id} · {record.defect_name}
                  </div>
                  <div className="muted mono">
                    {record.board_serial} · {record.part_ref} · {record.line}
                  </div>
                </div>
                <span className={`tag ${record.scenario}`}>{scenarioLabel(record.scenario)}</span>
              </div>

              <div className="review-detail__body">
                {detail?.rois.map((roi) => (
                  <div key={roi.id} className="review-roi">
                    <img
                      className="review-roi__img"
                      src={`/api/v1/records/${record.id}/rois/${roi.id}/image`}
                      alt={`ROI ${roi.id}`}
                    />
                    <div className="review-roi__meta mono">
                      ({roi.x},{roi.y}) {roi.w}×{roi.h}
                    </div>
                  </div>
                ))}

                <div className="review-ai">
                  <div className="review-ai__label">AI 复判结果</div>
                  <div className="review-ai__row">
                    <span className={`tag ${record.ai_is_defect ? 'defect' : 'overkill'}`}>
                      {record.ai_is_defect ? '疑似缺陷' : '疑似过杀'}
                    </span>
                    <span className="mono">置信度 {(record.ai_confidence * 100).toFixed(1)}%</span>
                  </div>
                  <div className="confidence-track">
                    <div
                      className="confidence-bar"
                      style={{ width: `${(record.ai_confidence * 100).toFixed(0)}%` }}
                    />
                  </div>
                  <div className="muted" style={{ marginTop: 6 }}>
                    低置信度，需人工最终判定
                  </div>
                </div>
              </div>

              <div className="review-detail__actions">
                {correcting ? (
                  <div className="infer-control" style={{ marginBottom: 0 }}>
                    <select
                      className="select"
                      value={corrected}
                      onChange={(e) => setCorrected(e.target.value)}
                    >
                      <option value="">选择缺陷类型</option>
                      {scenarioDefects.map((d) => (
                        <option key={d.code} value={d.code}>
                          {d.name}
                        </option>
                      ))}
                    </select>
                    <button
                      className="btn btn--primary"
                      disabled={!corrected || submitting}
                      onClick={() => submit('corrected', corrected)}
                    >
                      确认改类
                    </button>
                    <button
                      className="btn btn--ghost"
                      onClick={() => setCorrecting(false)}
                    >
                      取消
                    </button>
                  </div>
                ) : (
                  <>
                    <button
                      className="btn btn--primary"
                      disabled={submitting}
                      onClick={() => submit('confirmed')}
                    >
                      确认缺陷
                    </button>
                    <button
                      className="btn"
                      disabled={submitting}
                      onClick={() => submit('overkill')}
                    >
                      误报
                    </button>
                    <button
                      className="btn"
                      disabled={submitting}
                      onClick={() => setCorrecting(true)}
                    >
                      改类
                    </button>
                  </>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}
