/**
 * 영상이 없는 강의의 가짜 시계. useYouTube처럼 시각을 알리고 누른 자리로 간다.
 *
 * 하는 일
 * 1. 재생하면 0.25초마다 0.25초씩 간다. 끝에서 멈춘다.
 * 2. 탭이 숨어 있는 동안은 가지 않는다.
 *
 * 근거: D-0014
 *
 * 이력
 * 2026-12-24  eple-lab (Claude)  처음 작성
 */
import { useCallback, useEffect, useRef, useState } from 'react'

const STEP = 0.25

export function useClock(length: number, onTime: (seconds: number, jumped: boolean) => void) {
  const [time, setTime] = useState(0)
  const [playing, setPlaying] = useState(false)
  const at = useRef(0)

  const seek = useCallback((seconds: number) => {
    at.current = Math.max(0, Math.min(length, seconds))
    setTime(at.current)
  }, [length])

  useEffect(() => {
    if (!playing) return
    const timer = window.setInterval(() => {
      if (document.hidden) return
      at.current = Math.min(length, at.current + STEP)
      setTime(at.current)
      onTime(at.current, false)
      if (at.current >= length) setPlaying(false)
    }, STEP * 1000)
    return () => window.clearInterval(timer)
  }, [playing, length, onTime])

  const toggle = () => {
    // 끝에서 다시 누르면 처음부터
    if (!playing && at.current >= length) {
      seek(0)
      onTime(0, false)
    }
    setPlaying(!playing)
  }

  return { time, playing, toggle, seek }
}
