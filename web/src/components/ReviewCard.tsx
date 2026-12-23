/**
 * 검토 대기 카드.
 *
 * 하는 일: 넘긴 이유와 원문을 보이고, 사람이 범주를 고르게 한다.
 * 근거: docs/03-routing.md 3절 · D-0003
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import type { HandoffReason, Result } from '../api/types'
import { OUT, REVIEW } from '../state/run'
import { findTab, HANDOFF_TEXT, originalText, tint } from '../state/view'
import { FlagNotice, Why, type CardContext } from './Cards'
import { TimeChip } from './common'

interface Props {
  result: Result
  reason: HandoffReason | null | undefined
  now: boolean
  frozen: boolean
  ctx: CardContext
  pick: (route: string) => void
}

export function ReviewCard({ result, reason, now, frozen, ctx, pick }: Props) {
  const choices = ctx.tabs.filter((t) => t.key !== REVIEW)
  return (
    <article className={now ? 'card now' : 'card'} style={tint(findTab(ctx.tabs, REVIEW).color)}>
      <div className="row">
        <h3>{(reason && HANDOFF_TEXT[reason]) ?? '사람이 확인해 주세요'}</h3>
        <TimeChip t={result.start} seek={ctx.seek} />
      </div>
      <p className="quote">{originalText(result, ctx.cues)}</p>
      <FlagNotice result={result} ctx={ctx} />
      <div className="pick" role="group" aria-label="보낼 곳 고르기">
        {choices.map((t) => (
          <button key={t.key} type="button" className="btn" style={tint(t.color)} disabled={frozen} onClick={() => pick(t.key)}>
            {t.key === OUT ? '범위 밖' : t.label}
          </button>
        ))}
      </div>
      {frozen && <p className="hint">미리 만들어 둔 결과예요</p>}
      <Why result={result} ctx={ctx} />
    </article>
  )
}
