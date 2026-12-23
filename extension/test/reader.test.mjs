// 대본 창 읽기 테스트. 문장은 직접 지었고, 화면 구조는 흉내다.
// 이력: 2026-12-23  eple-lab (Claude)  처음 작성
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { test } from "node:test";

const { JSDOM } = createRequire(import.meta.url)("../../web/node_modules/jsdom");
const source = readFileSync(new URL("../reader.js", import.meta.url), "utf8");
const readYouTube = new Function(`${source}\nreturn readYouTube;`)();

const ID = "abcDEF12_-x";
const WATCH = `https://www.youtube.com/watch?v=${ID}`;
const OLD = "ytd-transcript-segment-renderer";
const NEW = "transcript-segment-view-model";
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const row = (tag, ...texts) => `<${tag}>\n  ${texts.map((t) => `<div><span>${esc(t)}</span></div>`).join("\n  ")}\n</${tag}>`;

// 함수의 글만 페이지에 넣어 실행한다. 바깥 변수를 쓰면 여기서 실패한다.
function read(body, { url = WATCH, title = "강의 - YouTube", response } = {}) {
  const { window } = new JSDOM(`<title>${title}</title><body>${body}</body>`, { url, runScripts: "outside-only" });
  // jsdom에는 배치가 없어 hidden 속성으로 흉내 낸다.
  window.Element.prototype.getClientRects = function () {
    return this.closest("[hidden]") ? [] : [{}];
  };
  if (response !== undefined) {
    window.document.body.insertAdjacentHTML("beforeend", '<div id="movie_player"></div>');
    window.document.getElementById("movie_player").getPlayerResponse = () => response;
  }
  const before = window.document.body.innerHTML;
  const result = window.eval(`(${readYouTube.toString()})()`);
  assert.equal(window.document.body.innerHTML, before, "페이지를 바꾸지 않는다");
  return JSON.parse(JSON.stringify(result));
}

test("두 요소 이름과 영어·한국어 읽기용 글", () => {
  const got = read(
    row(OLD, "1:04", "1 minute, 4 seconds", "오늘은 표를 만듭니다") +
      row(NEW, "1:05", "1분 5초", "다음 칸으로 갑니다") +
      row(NEW, "1:06", "읽기용 글 없는 줄") +
      row(OLD, "0:00", "0 seconds", "시작"),
  );
  assert.deepEqual(got.lines, [[64, "오늘은 표를 만듭니다"], [65, "다음 칸으로 갑니다"], [66, "읽기용 글 없는 줄"], [0, "시작"]]);
  assert.equal(got.panel, true);
});

test("본문의 숫자와 비슷한 글은 지킨다", () => {
  const got = read(
    row(OLD, "0:04", "4 seconds", "3단원을 펴 주세요") +
      row(OLD, "0:05", "4 seconds", "만 기다려요") +
      row(OLD, "0:06", "6 seconds 동안 봅니다"),
  );
  assert.deepEqual(got.lines, [[4, "3단원을 펴 주세요"], [5, "4 seconds 만 기다려요"], [6, "6 seconds 동안 봅니다"]]);
});

test("한 시간 넘는 시각, 챕터 제목, 여러 글 노드", () => {
  const got = read(
    row(OLD, "2장 정리") +
      row(OLD, "1:02:03", "1 hour, 2 minutes, 3 seconds", "첫 토막", "둘째 토막") +
      row(NEW, "1:19:00", "1시간 19분", "끝"),
  );
  assert.deepEqual(got.lines, [[3723, "첫 토막 둘째 토막"], [4740, "끝"]]);
});

test("숨은 옛 대본은 뺀다", () => {
  const old = `<div hidden>${row(OLD, "0:01", "옛 영상 줄")}</div>`;
  assert.deepEqual(read(old + row(NEW, "0:02", "새 영상 줄")).lines, [[2, "새 영상 줄"]]);
  const closed = read(old);
  assert.deepEqual([closed.panel, closed.lines], [false, []]);
});

test("빈 창과 줄 없는 창", () => {
  assert.equal(read("").panel, false);
  const empty = read(row(OLD, "장 제목") + row(OLD, "0:03") + row(OLD, "0:04", "4초"));
  assert.deepEqual([empty.panel, empty.lines], [true, []]);
});

test("특수문자는 글 그대로", () => {
  const text = `<script>alert("x")</script> '따옴표' 🎬 &amp;`;
  assert.deepEqual(read(row(OLD, "0:07", text)).lines, [[7, text]]);
});

test("영상 번호", () => {
  for (const url of [`${WATCH}&t=3s`, `https://www.youtube.com/live/${ID}?si=1`, `https://www.youtube.com/shorts/${ID}`]) {
    assert.equal(read("", { url }).video_id, ID);
  }
  for (const url of ["https://www.youtube.com/", "https://www.youtube.com/watch?v=short", `https://example.com/watch?v=${ID}`]) {
    assert.equal(read("", { url }).video_id, null);
  }
});

const playerResponse = (videoId) => ({
  videoDetails: { videoId, title: "플레이어 제목" },
  microformat: { playerMicroformatRenderer: { publishDate: "2026-12-16T01:00:00-08:00" } },
});

test("번호가 맞는 playerResponse만 쓴다", () => {
  const same = read("", { response: playerResponse(ID) });
  assert.deepEqual([same.title, same.uploaded_on], ["플레이어 제목", "2026-12-16"]);
  for (const response of [playerResponse("zzzzzzzzzzz"), null, {}]) {
    const got = read("", { response, title: "(12) 문서 제목 - YouTube" });
    assert.deepEqual([got.title, got.uploaded_on], ["문서 제목", null]);
  }
});
