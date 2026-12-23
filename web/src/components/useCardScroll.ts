/**
 * 오른쪽 목록을 누른 시각의 카드로 옮기는 훅.
 *
 * 하는 일
 * 1. 사용자가 시각이나 탭을 바꾼 때만 목록 칸 안에서 옮기고 1.5초 표시한다.
 * 2. 위아래로 쌓이는 좁은 화면에서는 탭을 바꿨을 때만 옮긴다.
 *
 * 근거: docs/mockups/README.md
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useEffect, useRef, useState } from 'react'
import { nearestCard, type Span } from '../state/scroll'

/** t가 null이면 맨 위 */
export interface ScrollRequest { t: number | null; tab: boolean }

const matches = (query: string) => !!window.matchMedia?.(query).matches

export function useCardScroll(spans: Span[]) {
  const list = useRef<HTMLDivElement>(null)
  const [request, setRequest] = useState<ScrollRequest | null>(null)
  const latest = useRef(spans)
  useEffect(() => { latest.current = spans })

  useEffect(() => {
    const box = list.current
    const narrow = matches('(max-width: 980px)')
    if (!request || !box || (narrow && !request.tab)) return
    if (request.t === null) {
      if (!narrow) box.scrollTo?.({ top: 0 })
      return
    }
    const card = box.querySelectorAll<HTMLElement>(':scope > article')[nearestCard(latest.current, request.t)]
    if (!card) return
    const behavior = matches('(prefers-reduced-motion: reduce)') ? 'instant' : 'smooth'
    if (narrow) card.scrollIntoView?.({ behavior, block: 'nearest' })
    else box.scrollTo?.({ top: card.offsetTop, behavior })
    card.dataset.flash = ''
    const timer = window.setTimeout(() => delete card.dataset.flash, 1500)
    return () => {
      window.clearTimeout(timer)
      delete card.dataset.flash
    }
  }, [request])

  return { list, scrollCards: setRequest }
}
