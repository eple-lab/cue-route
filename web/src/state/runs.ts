/**
 * 색 띠의 칸 만들기.
 *
 * 하는 일
 * 1. 이웃한 같은 범주의 조각을 한 칸으로 잇는다.
 *
 * 근거: docs/mockups/README.md
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성 — 긴 강의에서 칸이 넘쳐 손잡이가 안 움직이던 문제
 */
import type { Segment } from '../api/types'

export interface Run { place: string | null; ids: string[]; start: number; end: number }

/** 이웃한 같은 범주를 한 칸으로 잇는다. 긴 강의는 조각이 수백 개라 하나씩 그리면 칸을 넘친다. */
export function toRuns(segments: Segment[], places: Record<string, string | null>, length: number): Run[] {
  const runs: Run[] = []
  for (const s of segments) {
    const place = places[s.id] ?? null
    const end = Math.max(s.end ?? length, s.start)
    const last = runs.at(-1)
    if (last && last.place === place) {
      last.ids.push(s.id)
      last.end = end
    } else runs.push({ place, ids: [s.id], start: s.start, end })
  }
  return runs
}
