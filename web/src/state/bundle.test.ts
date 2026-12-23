// 확장 프로그램이 담은 JSON 읽기. 근거: docs/13-transcript-extractor.md 2~4절
import { describe, expect, it } from 'vitest'
import { parseBundle } from './bundle'

const base = {
  cue_route: 1, source: 'youtube', video_url: 'https://www.youtube.com/watch?v=abcdefghijk',
  title: '시험 강의', uploaded_on: '2026-12-16', cues: [[6, '첫 줄'], [17, '둘째']] as unknown,
}
const read = (over: object = {}) => parseBundle(JSON.stringify({ ...base, ...over }))

describe('parseBundle', () => {
  it('보통 대본과 다른 JSON은 손대지 않는다', () => {
    for (const text of ['', '0:03\n{가}', '{"a":1}', 'cue_route'])
      expect(parseBundle(text)).toBeNull()
  })

  it('두 줄 모양의 대본으로 만든다. 한 시간이 넘으면 시:분:초', () => {
    expect(read({ cues: [[0, '10:30 까지'], [65, '줄\n바꿈\u2028<b>&'], [3725, '끝']] })).toEqual({
      ok: true, video_url: base.video_url, title: '시험 강의', uploaded_on: '2026-12-16',
      transcript: '0:00\n10:30 까지\n1:05\n줄 바꿈 <b>&\n1:02:05\n끝',
      lines: 3,
    })
    expect(parseBundle(`\ufeff  ${JSON.stringify(base)}\n`)).toMatchObject({ ok: true })
  })

  it('제목은 200자로 자르고 줄바꿈은 빈칸으로', () => {
    expect(read({ title: `가\r\n나${'다'.repeat(500)}` })).toMatchObject({ title: `가 나${'다'.repeat(197)}` })
  })

  it.each([null, '2026-02-30', '어제', '2999-01-01', 20261216, undefined])('올린 날 %s 은 비운다', (uploaded_on) => {
    expect(read({ uploaded_on })).toMatchObject({ ok: true, uploaded_on: null })
  })

  it.each([
    [{ cue_route: 2 }, /새 모양의 대본/],
    [{ cue_route: '1' }, /모양이 맞지 않아요/],
    [{ source: 'vimeo' }, /아직 유튜브 대본만/],
    [{ video_url: 'https://evil.test/watch?v=abcdefghijk' }, /주소를 확인/],
    [{ video_url: 5 }, /주소를 확인/],
    [{ title: null }, /모양이 맞지 않아요/],
    [{ cues: [] }, /모양이 맞지 않아요/],
    [{ cues: 'x' }, /모양이 맞지 않아요/],
    [{ cues: [[1.5, '가']] }, /모양이 맞지 않아요/],
    [{ cues: [[-1, '가']] }, /모양이 맞지 않아요/],
    [{ cues: [['1', '가']] }, /모양이 맞지 않아요/],
    [{ cues: [[1, '  \n ']] }, /모양이 맞지 않아요/],
    [{ cues: [null] }, /모양이 맞지 않아요/],
    [{ cues: [[360000, '가']] }, /모양이 맞지 않아요/],
    [{ cues: [[5, '가'], [4, '나']] }, /시간 순서/],
    [{ cues: Array.from({ length: 20001 }, () => [1, '가']) }, /너무 길어요/],
    [{ title: '가'.repeat(2_000_000) }, /너무 길어요/],
  ])('거절한다 %#', (over, message) => {
    expect(read(over)).toEqual({ ok: false, message: expect.stringMatching(message) })
  })

  it('중간에 잘린 글', () => {
    expect(parseBundle(JSON.stringify(base).slice(0, -5))).toEqual({ ok: false, message: '담은 대본이 중간에 잘린 것 같아요. 다시 담아 주세요' })
  })
})
