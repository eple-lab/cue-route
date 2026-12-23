// 예시를 넣은 뒤 바꾸면 예시의 제목과 올린 날은 비운다. 근거: D-0006
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { StartForm } from './StartForm'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

const demo = { video_url: 'https://www.youtube.com/watch?v=abcdefghijk', title: '예시 제목', uploaded_on: '2026-12-16', transcript: '0:03\n가' }
const title = () => screen.getByLabelText(/강의 제목/) as HTMLInputElement
const date = () => screen.getByLabelText(/올린 날/) as HTMLInputElement
const text = () => screen.getByLabelText(/^대본/) as HTMLTextAreaElement
const url = () => screen.getByLabelText('유튜브 주소') as HTMLInputElement
const type = (el: HTMLElement, value: string) => fireEvent.change(el, { target: { value } })

async function fill() {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(demo))))
  render(<StartForm onStarted={() => {}} />)
  fireEvent.click(screen.getByRole('button', { name: '예시 대본 넣기' }))
  await screen.findByDisplayValue('예시 제목')
}

describe('예시 값 비우기', () => {
  it.each([['대본', text, '0:05\n다른 강의'], ['주소', url, 'https://youtu.be/zzzzzzzzzzz']])('%s을 바꾸면 비운다', async (_n, field, value) => {
    await fill()
    type(field(), value)
    expect([title().value, date().value]).toEqual(['', ''])
  })

  it('직접 고친 제목과 날짜는 남긴다', async () => {
    await fill()
    type(title(), '내 강의')
    type(text(), '0:05\n다른 강의')
    expect([title().value, date().value]).toEqual(['내 강의', ''])
    type(date(), '2026-01-02')
    type(text(), '0:06\n또')
    expect([title().value, date().value]).toEqual(['내 강의', '2026-01-02'])
  })
})
