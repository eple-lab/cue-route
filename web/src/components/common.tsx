/**
 * 여러 부품이 같이 쓰는 작은 것.
 *
 * 하는 일: 시각 단추, 꼬리표.
 * 근거: docs/mockups/lecture-v1.html
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import { clock, tint } from '../state/view'

export function TimeChip({ t, seek }: { t: number; seek: (t: number) => void }) {
  return <button type="button" className="time num" onClick={() => seek(t)} aria-label={`${clock(t)}부터 보기`}>▶ {clock(t)}</button>
}

export function Tag({ color, children }: { color: string; children: string }) {
  return <span className="tag" style={tint(color)}>{children}</span>
}
