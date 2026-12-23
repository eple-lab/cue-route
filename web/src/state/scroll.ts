/**
 * 어느 카드로 갈지, 시각이 뛰었는지.
 *
 * 하는 일
 * 1. 그 시각을 담은 카드, 없으면 가장 가까운 카드를 고른다. 같으면 앞의 것.
 * 2. 재생 속도(최대 2배)로 설명되지 않게 뛴 시각을 알아낸다.
 *
 * 근거: docs/mockups/README.md
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
export interface Span { start: number; end: number }

export function nearestCard(cards: Span[], t: number): number {
  const inside = cards.findIndex((c) => c.start <= t && t < c.end)
  if (inside >= 0) return inside
  const far = (c: Span) => (t < c.start ? c.start - t : t - c.end)
  return cards.reduce((best, c, i) => (far(c) < far(cards[best]) ? i : best), cards.length ? 0 : -1)
}

const SLACK = 3

export const isJump = (from: number, to: number, elapsed: number) => to - from > SLACK + 2 * elapsed || from - to > SLACK
