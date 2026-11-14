import { useEffect, useRef, useState, type CSSProperties } from 'react'
import Icon from './Icon'

export interface PickerOption {
  value: string
  label: string
  /** 右侧次要信息，如「离线」「192.168.1.20:9101」 */
  hint?: string
}

/**
 * 自绘下拉选择器（全站统一，不要再用原生 <select>）。
 *
 * 为什么不用原生 `<select>`：macOS 上它的下拉列表是独立系统弹层，
 * 选完后可能短暂残留并吃掉点击，表现为「选完一项后按钮点不动、像被冻结几秒」。
 * 这里完全在页面内渲染，选中就是一次 setState，纯本地交互。
 *
 * 其他细节：
 * - 列表绝对定位展开，不改变容器高度（避免顶动下方按钮）；
 * - 用「最宽的选项」占位测量宽度，切换选项时控件宽度不会跳动；
 * - 点击外部 / Esc 关闭。
 */
export default function Picker({
  value,
  options,
  onChange,
  placeholder = '请选择',
  up = false,
  size = 'md',
  disabled = false,
  ariaLabel,
  className = '',
  style,
}: {
  value: string
  options: PickerOption[]
  onChange: (value: string) => void
  placeholder?: string
  /** 列表向上展开（靠近底部的字段用） */
  up?: boolean
  /** md：36px 高（同 .input）；sm：34px（弹窗表单内） */
  size?: 'md' | 'sm'
  disabled?: boolean
  ariaLabel?: string
  className?: string
  style?: CSSProperties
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

  useEffect(() => {
    if (disabled) setOpen(false)
  }, [disabled])

  const selected = options.find((o) => o.value === value)
  // 用最宽的选项撑住控件宽度，切换选项时不抖动
  const widest = options.reduce(
    (acc, o) => (o.label.length > acc.length ? o.label : acc),
    placeholder,
  )

  const cls = [
    'picker',
    size === 'sm' ? 'picker--sm' : '',
    open ? 'picker--open' : '',
    up ? 'picker--up' : '',
    disabled ? 'picker--disabled' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <div className={cls} ref={boxRef} style={style}>
      <button
        type="button"
        className="picker__control"
        onClick={() => !disabled && setOpen((v) => !v)}
        onKeyDown={(e) => {
          // 键盘可达性：方向键打开列表，之后 Tab / Enter 在选项间操作
          if (disabled) return
          if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault()
            setOpen(true)
          }
        }}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={ariaLabel}
        disabled={disabled}
      >
        <span className="picker__value">
          <span className="picker__measure" aria-hidden="true">
            {widest}
          </span>
          <span className={`picker__current${selected ? '' : ' picker__current--empty'}`}>
            {selected ? selected.label : placeholder}
          </span>
        </span>
        <span className={`picker__caret${open ? ' picker__caret--up' : ''}`}>
          <Icon name="chevron" size={14} />
        </span>
      </button>

      {open && (
        <div className="picker__list" role="listbox">
          {options.length === 0 && <div className="picker__empty">暂无可选项</div>}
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
                <span className="picker__option-label">{o.label}</span>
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
