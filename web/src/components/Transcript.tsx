/**
 * 영상을 따라가는 대본.
 *
 * 하는 일: 지금 줄을 강조하고 그 줄이 보이게 올린다. 줄을 누르면 그 시각으로 간다.
 * 근거: docs/mockups/lecture-v1.html · D-0007
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useEffect, useRef } from 'react'
import type { Cue, Segment } from '../api/types'
import { clock, findTab, tint, type Tab } from '../state/view'

interface Props {
  segments: Segment[]
  cues: Record<string, Cue[]>
  places: Record<string, string | null>
  tabs: Tab[]
  t: number
  seek: (t: number) => void
}

export function Transcript({ segments, cues, places, tabs, t, seek }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const moved = useRef(false)
  const current = segments.flatMap((s) => cues[s.id] ?? []).findLast((c) => c.t <= t)?.t

  useEffect(() => {
    const list = box.current
    const line = list?.querySelector<HTMLElement>('[aria-current="true"]')
    if (!list || !line) return
    const calm = !moved.current || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    moved.current = true
    list.scrollTo?.({ top: line.offsetTop - list.clientHeight / 3, behavior: calm ? 'instant' : 'smooth' })
  }, [current])

  return (
    <div className="script" ref={box} role="group" aria-label="대본">
      {segments.map((s) => (
        <div key={s.id} className="chunk" style={tint(places[s.id] ? findTab(tabs, places[s.id]).color : '--line')}>
          {(cues[s.id] ?? []).map((c, i) => (
            <button key={i} type="button" className="cue" aria-current={c.t === current} onClick={() => seek(c.t)}>
              <span className="num">{clock(c.t)}</span>
              <span>{c.text}</span>
            </button>
          ))}
        </div>
      ))}
    </div>
  )
}
