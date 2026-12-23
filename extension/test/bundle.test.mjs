// 묶음 만들기와 설치 파일 테스트.
// 이력: 2026-12-23  eple-lab (Claude)  처음 작성
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";

const file = (name) => new URL(`../${name}`, import.meta.url);
const source = readFileSync(file("bundle.js"), "utf8");
const makeBundle = new Function(`${source}\nreturn makeBundle;`)();

const ID = "abcDEF12_-x";
const URL_ = `https://www.youtube.com/watch?v=${ID}`;
const raw = (extra) => ({ video_id: ID, title: "강의", uploaded_on: "2026-12-16", lines: [[6, "안녕하세요"]], panel: true, ...extra });
const reason = (value, url = URL_) => makeBundle(value, url).reason;

test("문서의 모양대로 만든다", () => {
  assert.deepEqual(makeBundle(raw(), `${URL_}&list=abc&t=9s`), {
    ok: true,
    bundle: { cue_route: 1, source: "youtube", video_url: URL_, title: "강의", uploaded_on: "2026-12-16", cues: [[6, "안녕하세요"]] },
  });
  assert.equal(makeBundle(raw(), `https://www.youtube.com/live/${ID}`).bundle.video_url, URL_);
});

test("실패 종류", () => {
  for (const url of [null, "", "chrome://extensions", "https://www.youtube.com/", `https://evil.example/watch?v=${ID}`]) {
    assert.equal(reason(raw(), url), "not_video");
  }
  assert.equal(reason(raw({ video_id: "zzzzzzzzzzz" })), "not_video");
  assert.equal(reason(null), "no_panel");
  assert.equal(reason(raw({ panel: false, lines: [] })), "no_panel");
  assert.equal(reason(raw({ lines: [] })), "no_lines");
  assert.equal(reason(raw({ lines: "글" })), "no_lines");
  assert.equal(reason(raw({ lines: [[9, "뒤"], [3, "앞"]] })), "backwards");
});

test("이상한 줄은 버리고 겹친 줄은 하나로", () => {
  const lines = [null, "x", [1], [-1, "a"], [1.5, "a"], ["2", "a"], [NaN, "a"], [2, 3], [2, "  "],
    [3, "가"], [3, "나"], [4, "다"], [3, "가"], [3, "나"], [4, "다"]];
  assert.deepEqual(makeBundle(raw({ lines }), URL_).bundle.cues, [[3, "가"], [3, "나"], [4, "다"]]);
});

test("길이 제한", () => {
  const lines = Array.from({ length: 20005 }, (_, i) => [i, "줄"]);
  assert.equal(makeBundle(raw({ lines }), URL_).bundle.cues.length, 20000);
  const long = makeBundle(raw({ title: "🎬".repeat(300), lines: [[1, "🎬".repeat(3000)]] }), URL_).bundle;
  assert.equal(long.title, "🎬".repeat(200));
  assert.equal(long.cues[0][1], "🎬".repeat(2000));
});

test("믿을 수 없는 제목과 날짜", () => {
  for (const uploaded_on of [null, 5, "", "어제", "2026-02-30", "2026-13-01", "2026-12-16T00:00"]) {
    assert.equal(makeBundle(raw({ uploaded_on }), URL_).bundle.uploaded_on, null);
  }
  assert.equal(makeBundle(raw({ title: { a: 1 } }), URL_).bundle.title, "");
});

test("권한은 셋뿐이고 파일이 모두 있다", () => {
  const manifest = JSON.parse(readFileSync(file("manifest.json"), "utf8"));
  assert.deepEqual([...manifest.permissions].sort(), ["activeTab", "clipboardWrite", "scripting"]);
  for (const key of ["host_permissions", "optional_permissions", "optional_host_permissions", "content_scripts", "background"]) {
    assert.equal(manifest[key], undefined, key);
  }
  const html = readFileSync(file(manifest.action.default_popup), "utf8");
  const linked = [...html.matchAll(/(?:src|href)="([^"]+)"/g)].map((m) => m[1]);
  const icons = [...Object.values(manifest.icons), ...Object.values(manifest.action.default_icon)];
  for (const name of [manifest.action.default_popup, ...linked, ...icons]) assert.ok(existsSync(file(name)), name);
  for (const size of [16, 48, 128]) {
    const png = readFileSync(file(manifest.icons[size]));
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [size, size]);
  }
});
