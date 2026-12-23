/**
 * 손잡이로 정하는 크기 값.
 *
 * 하는 일: 비율(%)을 범위 안으로 지키고 기억한다. 처음 값이 null이면 손대기 전의 모양을 쓴다.
 * 근거: docs/mockups/README.md
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useCallback, useEffect, useState } from 'react'
import { load, save } from './storage'

export interface SplitRange { key: string; first: number | null; fallback: number; min: number; max: number }

/** 영상 쪽 폭 */
export const WIDTH: SplitRange = { key: 'cue-route-left', first: 45, fallback: 45, min: 28, max: 68 }
/** 영상 칸의 높이 */
export const HEIGHT: SplitRange = { key: 'cue-route-top', first: null, fallback: 55, min: 10, max: 90 }
/** 위아래로 쌓일 때의 대본 높이(화면 높이의 비율) */
export const SCRIPT: SplitRange = { key: 'cue-route-script', first: null, fallback: 35, min: 10, max: 80 }

export const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v))

export function useSplit({ key, first, min, max }: SplitRange) {
  const fit = useCallback((v: number | null) => (v === null || !Number.isFinite(v) ? first : clamp(v, min, max)), [first, min, max])
  const [value, setValue] = useState(() => fit(parseFloat(load(key) ?? '')))
  const set = useCallback((v: number | null) => setValue(fit(v)), [fit])
  useEffect(() => { save(key, value === null ? '' : value.toFixed(1)) }, [key, value])
  return [value, set] as const
}
