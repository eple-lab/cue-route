/**
 * 공개 데모의 소개 칸. 첫 화면에서 등록 폼 자리에 놓인다.
 *
 * 하는 일: 무엇인지, 무엇을 해 볼 수 있는지, 코드와 보고서 링크를 보인다.
 * 근거: D-0014
 * 이력
 * 2026-12-24  eple-lab (Claude)  처음 작성
 */
const REPO = 'https://github.com/eple-lab/cue-route'

export function DemoIntro() {
  return (
    <section className="register intro" aria-labelledby="intro-title">
      <h2 id="intro-title">cue-route</h2>
      <p>영상 강의 대본을 성격별로 나눠 다르게 정리하는 라우팅 에이전트예요</p>
      <ol>
        <li>정리한 강의를 열고 대본이나 색 띠를 눌러 보세요</li>
        <li>검토 대기에서 범주를 골라 보세요</li>
        <li>라우팅만 확인에서 확신도 기준을 움직여 보세요</li>
      </ol>
      <p className="hint">미리 정리해 둔 결과라 AI를 부르지 않아요. 대본은 이 프로젝트를 위해 직접 쓴 글이에요.</p>
      <div className="foot">
        <a className="btn main" href="#/lectures/demo">정리한 강의 열기</a>
        <a className="btn" href="#/lectures/demo-routes">라우팅만 확인 열기</a>
      </div>
      <div className="foot">
        <a href={REPO} target="_blank" rel="noopener noreferrer">코드</a>
        <a href={`${REPO}/blob/main/REPORT.md`} target="_blank" rel="noopener noreferrer">보고서</a>
      </div>
    </section>
  )
}
