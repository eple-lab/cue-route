/**
 * 영상과 정리 사이의 폭 조절 손잡이.
 *
 * 하는 일: 끌기, 두 번 누르면 처음 폭, ←/→는 2씩. 폭을 기억한다.
 * 근거: docs/mockups/README.md
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useEffect, useRef, type KeyboardEvent, type PointerEvent, type RefObject } from 'react'
import { WIDTH } from '../state/useSplit'

const GRIP = 14

interface Props { left: number; setLeft: (v: number) => void; area: RefObject<HTMLElement | null> }

export function Splitter({ left, setLeft, area }: Props) {
  const drag = useRef<number | null>(null)
  const stop = () => {
    drag.current = null
    document.body.classList.remove('resizing')
  }
  useEffect(() => () => document.body.classList.remove('resizing'), [])

  const down = (e: PointerEvent<HTMLDivElement>) => {
    if (e.button) return
    e.preventDefault()
    e.currentTarget.focus()
    e.currentTarget.setPointerCapture?.(e.pointerId)
    drag.current = e.clientX - (e.currentTarget.getBoundingClientRect().left + GRIP / 2)
    document.body.classList.add('resizing')
  }
  const move = (e: PointerEvent) => {
    const box = area.current?.getBoundingClientRect()
    if (drag.current === null || !box || box.width <= GRIP) return
    setLeft(((e.clientX - drag.current - box.left - GRIP / 2) / (box.width - GRIP)) * 100)
  }
  const key = (e: KeyboardEvent) => {
    const to = e.key === 'ArrowLeft' ? left - 2 : e.key === 'ArrowRight' ? left + 2 : e.key === 'Home' ? WIDTH.first : null
    if (to === null) return
    e.preventDefault()
    setLeft(to)
  }

  return (
    <div className="grip" role="separator" tabIndex={0} aria-orientation="vertical" aria-label="영상과 정리의 폭"
      aria-valuemin={WIDTH.min} aria-valuemax={WIDTH.max} aria-valuenow={Math.round(left)}
      title="끌어서 폭 조절 · 두 번 누르면 처음 폭"
      onPointerDown={down} onPointerMove={move} onPointerUp={stop} onPointerCancel={stop}
      onDoubleClick={() => setLeft(WIDTH.first)} onKeyDown={key} />
  )
}
