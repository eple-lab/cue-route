/**
 * 폭 조절 값.
 *
 * 하는 일: 영상 쪽 비율을 28~68로 지키고 기억한다.
 * 근거: docs/mockups/README.md
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useCallback, useEffect, useState } from 'react'
import { load, save } from './storage'

export const WIDTH = { min: 28, max: 68, first: 45 }
const KEY = 'cue-route-left'

const clamp = (v: number) => Math.min(WIDTH.max, Math.max(WIDTH.min, Number.isFinite(v) ? v : WIDTH.first))

export function useSplit() {
  const [left, setLeft] = useState(() => clamp(parseFloat(load(KEY) ?? '')))
  const set = useCallback((v: number) => setLeft(clamp(v)), [])
  useEffect(() => { save(KEY, left.toFixed(1)) }, [left])
  return [left, set] as const
}
