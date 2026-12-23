/**
 * 크기 조절 손잡이. 가로(x)와 세로(y) 방향에 같이 쓴다.
 *
 * 하는 일: 끌기, 두 번 누르면 처음 크기, 화살표 키는 2씩.
 * 근거: docs/mockups/README.md
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useEffect, useRef, type KeyboardEvent, type PointerEvent } from 'react'
import { clamp, type SplitRange } from '../state/useSplit'

/** 지금 화면에서 잰 값(px). total은 비율의 기준, size는 조절하는 칸, min·max는 그 칸의 한계 */
export interface Measure { total: number; size: number; min: number; max: number }

interface Props {
  axis: 'x' | 'y'
  label: string
  range: SplitRange
  value: number | null
  onChange: (v: number | null) => void
  measure: () => Measure
}

export function Splitter({ axis, label, range, value, onChange, measure }: Props) {
  const drag = useRef<{ from: number; size: number } | null>(null)
  const stop = () => {
    drag.current = null
    document.body.classList.remove('resizing', 'rows')
  }
  useEffect(() => () => document.body.classList.remove('resizing', 'rows'), [])

  const point = (e: PointerEvent) => (axis === 'x' ? e.clientX : e.clientY)

  // 화면에서 잴 수 있으면 칸의 한계(px)까지 지킨다
  const move = (to: number, m: Measure) => {
    if (m.total > 0) to = clamp(to, (m.min / m.total) * 100, (m.max / m.total) * 100)
    onChange(clamp(to, range.min, range.max))
  }

  const down = (e: PointerEvent<HTMLDivElement>) => {
    if (e.button) return
    e.preventDefault()
    e.currentTarget.focus()
    e.currentTarget.setPointerCapture?.(e.pointerId)
    const m = measure()
    drag.current = { from: point(e), size: value === null ? m.size : (value / 100) * m.total }
    document.body.classList.add('resizing')
    if (axis === 'y') document.body.classList.add('rows')
  }
  const drift = (e: PointerEvent) => {
    const start = drag.current
    if (!start) return
    const m = measure()
    if (m.total > 0) move(((start.size + point(e) - start.from) / m.total) * 100, m)
  }
  const key = (e: KeyboardEvent) => {
    const step = e.key === (axis === 'x' ? 'ArrowLeft' : 'ArrowUp') ? -2 : e.key === (axis === 'x' ? 'ArrowRight' : 'ArrowDown') ? 2 : null
    if (step === null && e.key !== 'Home') return
    e.preventDefault()
    if (step === null) return onChange(range.first)
    const m = measure()
    const from = value ?? (m.total > 0 ? (m.size / m.total) * 100 : range.fallback)
    move(from + step, m)
  }

  return (
    <div className={`grip ${axis}`} role="separator" tabIndex={0} aria-label={label}
      aria-orientation={axis === 'x' ? 'vertical' : 'horizontal'}
      aria-valuemin={range.min} aria-valuemax={range.max} aria-valuenow={Math.round(value ?? range.fallback)}
      title={`끌어서 ${axis === 'x' ? '폭' : '높이'} 조절 · 두 번 누르면 처음 크기`}
      onPointerDown={down} onPointerMove={drift} onPointerUp={stop} onPointerCancel={stop} onLostPointerCapture={stop}
      onDoubleClick={() => onChange(range.first)} onKeyDown={key} />
  )
}
