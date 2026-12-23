// 그 시각의 카드 고르기와 재생 막대로 옮긴 것 알아내기. 근거: docs/mockups/README.md
import { describe, expect, it } from 'vitest'
import { isJump, nearestCard } from './scroll'

const cards = [{ start: 10, end: 20 }, { start: 20, end: 30 }, { start: 50, end: 60 }, { start: 90, end: Infinity }]

describe('nearestCard', () => {
  it.each([
    [0, 0], [10, 0], [19.9, 0], [20, 1], [34, 1], [40, 1], [41, 2], [55, 2], [75, 2], [76, 3], [99999, 3], [NaN, 0],
  ])('%s초 → %s번', (t, i) => expect(nearestCard(cards, t)).toBe(i))
  it('카드가 없으면 -1', () => expect(nearestCard([], 5)).toBe(-1))
})

describe('isJump', () => {
  it.each([
    [10, 10.25, 0.25, false], [10, 10.5, 0.25, false], [10, 13, 0.25, false], [10, 14, 0.25, true],
    [100, 96, 0.25, true], [100, 98, 0.25, false], [10, 70, 30, false], [10, 600, 30, true],
  ])('%s → %s (%s초 지남): %s', (from, to, elapsed, jumped) => expect(isJump(from, to, elapsed)).toBe(jumped))
})
