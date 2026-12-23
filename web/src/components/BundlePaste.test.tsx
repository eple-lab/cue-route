// 담은 대본을 붙여넣으면 네 칸이 채워진다. 근거: docs/13-transcript-extractor.md 2절
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { StartForm } from './StartForm'

afterEach(cleanup)

const bundle = JSON.stringify({
  cue_route: 1, source: 'youtube', video_url: 'https://youtu.be/abcdefghijk', title: '담은 강의', uploaded_on: null,
  cues: [[6, '첫 줄'], [17, '둘째']],
})
const field = (name: RegExp) => screen.getByLabelText(name) as HTMLInputElement
const values = () => [field(/유튜브 주소/), field(/강의 제목/), field(/올린 날/), field(/^대본/)].map((f) => f.value)
const paste = (text: string) => fireEvent.paste(field(/^대본/), { clipboardData: { getData: () => text } })
const filled = ['https://youtu.be/abcdefghijk', '담은 강의', '', '0:06\n첫 줄\n0:17\n둘째']

describe('담은 대본 붙여넣기', () => {
  it('네 칸을 새 강의 것으로 바꾸고 알린다', () => {
    render(<StartForm onStarted={() => {}} />)
    fireEvent.change(field(/올린 날/), { target: { value: '2026-01-01' } })
    fireEvent.change(field(/강의 제목/), { target: { value: '예전 강의' } })
    expect(paste(bundle)).toBe(false)
    expect(values()).toEqual(filled)
    expect(screen.getByRole('status').textContent).toBe('대본 2줄을 담아 왔어요')
    expect(screen.getByText('확장 프로그램으로 담은 대본도 여기에 붙여넣으면 돼요.', { exact: false })).toBeTruthy()
  })

  it('잘못된 것은 넣지 않고 오류를 보인다', () => {
    render(<StartForm onStarted={() => {}} />)
    expect(paste('{"cue_route":1,')).toBe(false)
    expect(values()).toEqual(['', '', '', ''])
    expect(screen.getByRole('status').textContent).toMatch(/중간에 잘린/)
    expect(screen.getByRole('status').className).toBe('err')
  })

  it('보통 대본은 평소대로 붙여넣는다', () => {
    render(<StartForm onStarted={() => {}} />)
    expect(paste('0:03\n가')).toBe(true)
  })

  it('직접 넣은 JSON도 같게 처리한다', () => {
    render(<StartForm onStarted={() => {}} />)
    fireEvent.change(field(/^대본/), { target: { value: bundle } })
    expect(values()).toEqual(filled)
    fireEvent.change(field(/^대본/), { target: { value: bundle.replace('"youtube"', '"vimeo"') } })
    expect(screen.getByRole('status').textContent).toMatch(/유튜브 대본만/)
  })
})
