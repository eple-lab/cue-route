/**
 * 범주의 이름, 색, 화면에 쓰는 글.
 *
 * 하는 일
 * 1. 설정된 범주로 탭 목록을 만든다. 범주가 늘어도 코드를 고치지 않는다.
 * 2. 시각, 날짜, 넘긴 이유를 쉬운 말로 바꾼다.
 *
 * 근거: docs/mockups/lecture-v1.html · docs/03-routing.md 1절
 *
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import type { CSSProperties } from 'react'
import type { Cue, HandoffReason, Result, RouteConfig } from '../api/types'
import { OUT, REVIEW } from './run'

export interface Tab { key: string; name: string; label: string; color: string; empty: string }

const KNOWN: Record<string, { order: number; name: string; color: string; empty: string }> = {
  CONCEPT: { order: 0, name: '개념 노트', color: '--concept', empty: '개념 설명이 나오면 여기에 노트로 정리돼요' },
  QNA: { order: 1, name: '질문과 답', color: '--qna', empty: '질문과 답이 나오면 여기에 짝지어 정리돼요' },
  TASK: { order: 2, name: '할 일', color: '--task', empty: '할 일이나 날짜가 나오면 여기에 모여요' },
}
const EXTRA_COLORS = ['--extra1', '--extra2', '--extra3', '--extra4']

export function makeTabs(routes: RouteConfig[]): Tab[] {
  let extra = 0
  const configured = routes.map((r) => {
    const known = KNOWN[r.name]
    return {
      order: known?.order ?? 10,
      tab: {
        key: r.name,
        name: known?.name ?? r.label,
        label: r.label,
        color: known?.color ?? EXTRA_COLORS[extra++ % EXTRA_COLORS.length],
        empty: known?.empty ?? `${r.label}에 해당하는 말이 나오면 여기에 정리돼요`,
      },
    }
  })
  return [
    ...configured.sort((a, b) => a.order - b.order).map((c) => c.tab),
    { key: REVIEW, name: '검토 대기', label: '검토 대기', color: '--review', empty: '검토할 조각이 없어요. 정리한 내용을 보시면 돼요' },
    { key: OUT, name: '범위 밖', label: '범위 밖', color: '--out', empty: '수업과 무관한 말은 정리하지 않고 여기에 기록만 해요' },
  ]
}

export const findTab = (tabs: Tab[], key: string | null | undefined): Tab =>
  tabs.find((t) => t.key === key) ?? { key: key ?? '', name: key ?? '아직 모름', label: key ?? '아직 모름', color: '--out', empty: '' }

export const HANDOFF_TEXT: Record<HandoffReason, string> = {
  low_confidence: '어느 쪽인지 확실하지 않아요',
  unclear: '말이 끊겨서 무슨 뜻인지 알 수 없어요',
  refused: 'AI가 판단을 거절했어요',
  joke_task: '농담 말투에 할 일이 섞여 있어요',
  router_error: '분류하다가 문제가 생겼어요',
  unknown_route: '설정에 없는 범주예요',
}

export const FLAG_TEXT = 'AI에게 시키는 말이 들어 있어요. 따르지 않았어요'

const TOOL_TEXT: Record<string, string> = {
  resolve_date: '날짜 계산', get_context: '앞뒤 대본 읽기', search_transcript: '대본에서 찾기',
}
export const toolText = (name: string) => TOOL_TEXT[name] ?? name

export const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`

/** "2026-12-18" → "2026년 12월 18일 금요일". 모양이 다르면 그대로 */
export function koreanDate(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso)
  if (!m) return iso
  const [y, mo, d] = [Number(m[1]), Number(m[2]), Number(m[3])]
  const day = '일월화수목금토'[new Date(Date.UTC(y, mo - 1, d)).getUTCDay()]
  return day ? `${y}년 ${mo}월 ${d}일 ${day}요일` : iso
}

export const tint = (color: string, more?: CSSProperties) => ({ '--c': `var(${color})`, ...more }) as CSSProperties

export const originalText = (result: Result, cues: Record<string, Cue[]>) =>
  result.segment_ids.flatMap((id) => cues[id] ?? []).map((c) => c.text).join(' ')
