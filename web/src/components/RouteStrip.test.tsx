import { fireEvent, render, screen } from '@testing-library/react'
import { expect, it, vi } from 'vitest'
import type { Segment } from '../api/types'
import type { Tab } from '../state/view'
import { toRuns } from '../state/runs'
import { RouteStrip } from './RouteStrip'

const make = (n: number): Segment[] => Array.from({ length: n }, (_, i) => ({
  id: `s${i}`, start: i * 10, end: i + 1 < n ? (i + 1) * 10 : null, text: '글', lines: 1,
}))
const tabs = [{ key: 'A', label: '가', color: '--task' }, { key: 'B', label: '나', color: '--qna' }] as unknown as Tab[]

it('이웃한 같은 범주를 한 칸으로 잇고 시간을 잃지 않는다', () => {
  const runs = toRuns(make(5), { s0: 'A', s1: 'A', s2: 'B', s3: null, s4: null }, 60)
  expect(runs.map((r) => [r.place, r.start, r.end])).toEqual([['A', 0, 20], ['B', 20, 30], [null, 30, 60]])
  expect(toRuns([], {}, 60)).toEqual([])
})

it('조각이 수백 개로 번갈아 나와도 칸의 합이 100%를 넘지 않는다', () => {
  const segments = make(412)
  const places = Object.fromEntries(segments.map((s, i) => [s.id, i % 2 ? 'A' : 'B']))
  render(<RouteStrip segments={segments} places={places} tabs={tabs} length={4120} t={0} seek={() => {}} />)
  const widths = screen.getAllByRole('button').map((b) => parseFloat(b.style.width))
  expect(widths).toHaveLength(412)
  expect(widths.reduce((a, b) => a + b, 0)).toBeCloseTo(100, 1)
})

it('긴 칸의 가운데를 누르면 그 자리의 조각으로, 키보드로 누르면 처음으로 간다', () => {
  const seek = vi.fn()
  const places = Object.fromEntries(make(10).map((s) => [s.id, 'A']))
  render(<RouteStrip segments={make(10)} places={places} tabs={tabs} length={100} t={0} current="s3" seek={seek} />)
  const run = screen.getByRole('button')
  expect(run.getAttribute('aria-current')).toBe('true')
  run.getBoundingClientRect = () => ({ left: 100, width: 200 }) as DOMRect
  fireEvent.click(run, { clientX: 210, detail: 1 })
  fireEvent.click(run, { clientX: 0, detail: 0 })
  expect(seek.mock.calls).toEqual([[50], [0]])
})
