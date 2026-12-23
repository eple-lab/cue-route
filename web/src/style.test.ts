// 모양 파일에서 지켜야 하는 것. 근거: docs/mockups/README.md
import { describe, expect, it } from 'vitest'
// @ts-expect-error 화면 tsconfig에는 node 타입이 없다. vitest는 css를 비워 읽어서 파일로 읽는다
import { readFileSync } from 'node:fs'

const css: string = readFileSync('src/index.css', 'utf8')

describe('index.css', () => {
  it('공식은 고정폭 글꼴 뒤에 본문 글꼴을 둔다(한글이 깨지지 않게)', () => {
    expect(css).toContain('.card p.formula{font-family:ui-monospace,Consolas,var(--font),monospace;')
    expect(css).toContain('--font:Pretendard,"Noto Sans KR",system-ui,"Malgun Gothic",sans-serif;')
  })

  it('목록의 숨김 글자가 페이지를 늘리지 않게 스크롤 칸이 기준이 된다', () => {
    expect(css).toContain('.past ul{position:relative;')
  })
})
