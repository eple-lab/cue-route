/**
 * 화면 위쪽 줄.
 *
 * 하는 일: 이름, 강의 제목, 상태, 단추를 보여 준다.
 * 근거: docs/mockups/lecture-v1.html
 * 이력
 * 2026-12-23  eple-lab (Claude)  처음 작성
 */
import type { ReactNode } from 'react'

export interface Theme { theme: 'dark' | 'light'; toggle: () => void }

interface Props { title: string; note?: string; state?: ReactNode; children?: ReactNode; theme: Theme }

export function Header({ title, note, state, children, theme }: Props) {
  return (
    <header>
      <div className="logo">cue<i>-route</i></div>
      <div className="title">{title}{note && <small>{note}</small>}</div>
      <div className="state" role="status">{state}</div>
      {children}
      <button type="button" className="btn" onClick={theme.toggle}>{theme.theme === 'dark' ? '밝게' : '어둡게'}</button>
    </header>
  )
}
