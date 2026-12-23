/**
 * 왼쪽 칸: 영상과 대본, 그 사이의 가로 손잡이.
 *
 * 하는 일
 * 1. 넓은 화면에서는 영상 칸과 대본의 높이를 나눈다.
 * 2. 위아래로 쌓이는 좁은 화면에서는 대본 높이를 조절한다. 손잡이는 대본 아래에 둔다.
 *
 * 근거: docs/mockups/README.md
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { useRef, useSyncExternalStore, type CSSProperties, type ReactNode } from 'react'
import { HEIGHT, SCRIPT, useSplit } from '../state/useSplit'
import { Splitter, type Measure } from './Splitter'

const NARROW = '(max-width: 980px)'
const GRIP = 14
const MIN_VIDEO = 160
const MIN_SCRIPT = 120

const watchNarrow = (change: () => void) => {
  const query = window.matchMedia?.(NARROW)
  query?.addEventListener('change', change)
  return () => query?.removeEventListener('change', change)
}
const isNarrow = () => !!window.matchMedia?.(NARROW).matches

export function LeftPane({ video, script }: { video: ReactNode; script: ReactNode }) {
  const narrow = useSyncExternalStore(watchNarrow, isNarrow)
  const stack = useRef<HTMLDivElement>(null)
  const [top, setTop] = useSplit(HEIGHT)
  const [tall, setTall] = useSplit(SCRIPT)
  const height = (selector: string) => stack.current?.querySelector<HTMLElement>(selector)?.offsetHeight ?? 0

  const measureVideo = (): Measure => {
    const total = (stack.current?.offsetHeight ?? 0) - GRIP
    const size = height('.watch')
    // 영상 칸의 최소는 영상 160px에 색 띠와 범례를 더한 것
    return { total, size, min: MIN_VIDEO + Math.max(0, size - height('.player')), max: total - MIN_SCRIPT }
  }
  const measureScript = (): Measure => {
    const total = window.innerHeight
    return { total, size: height('.script'), min: MIN_SCRIPT, max: (total * SCRIPT.max) / 100 }
  }
  // 좁은 화면의 아래 한계는 120px
  const scriptRange = { ...SCRIPT, min: Math.max(SCRIPT.min, 15) }

  const sized = narrow ? tall !== null : top !== null
  const style = (narrow
    ? tall !== null ? { '--h': `${Number(tall.toFixed(1))}vh` } : {}
    : top !== null ? { '--v': `${Number(top.toFixed(1))}fr`, '--rest': `${Number((100 - top).toFixed(1))}fr` } : {}) as CSSProperties

  return (
    <section className="left" aria-label="영상과 대본">
      <div className={['stack', narrow && 'stacked', sized && 'sized'].filter(Boolean).join(' ')} ref={stack} style={style}>
        <div className="watch">{video}</div>
        {narrow
          ? <Splitter key="script" axis="y" label="대본 높이" range={scriptRange} value={tall} onChange={setTall} measure={measureScript} />
          : <Splitter key="video" axis="y" label="영상 높이" range={HEIGHT} value={top} onChange={setTop} measure={measureVideo} />}
        {script}
      </div>
    </section>
  )
}
