/**
 * 영상이 없을 때의 영상 자리.
 *
 * 하는 일: 안내와 재생/멈춤 단추, 현재 시각과 길이를 보인다. 밖의 주소를 부르지 않는다.
 * 근거: D-0014
 * 이력
 * 2026-12-24  eple-lab (Claude)  처음 작성
 */
import { clock } from '../state/view'

interface Props { time: number; length: number; playing: boolean; toggle: () => void }

export function ClockPlayer({ time, length, playing, toggle }: Props) {
  return (
    <div className="player">
      <div className="slide">
        <b>공개 데모에는 영상을 넣지 않았어요</b>
        <div>재생을 누르면 시계가 움직이고 대본이 따라와요</div>
        <p>
          <button type="button" className="btn" onClick={toggle}>{playing ? '멈춤' : '재생'}</button>{' '}
          <span className="num">{clock(time)} / {clock(length)}</span>
        </p>
      </div>
    </div>
  )
}
