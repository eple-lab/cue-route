/*
 * 무엇: 페이지에서 읽은 값을 cue-route에 넘길 모양으로 정리.
 * 하는 일: 값을 검사하고 자른 뒤 JSON 묶음을 만들거나, 실패한 이유를 돌려준다.
 * 근거: docs/13-transcript-extractor.md 2절, 4절
 * 이력: 2026-12-23  eple-lab (Claude)  처음 작성
 */

// 주소가 유튜브 영상 페이지면 11자 영상 번호, 아니면 null.
function videoIdFromUrl(tabUrl) {
  let url;
  try {
    url = new URL(tabUrl);
  } catch {
    return null;
  }
  if (url.protocol !== "https:" || !/^(www\.|m\.)?youtube\.com$/.test(url.hostname)) return null;
  const path = url.pathname.match(/^\/(?:live|shorts)\/([\w-]{11})\/?$/);
  const found = path ? path[1] : url.pathname === "/watch" ? url.searchParams.get("v") : null;
  return /^[\w-]{11}$/.test(found || "") ? found : null;
}

// 이유: not_video(영상 페이지 아님), no_panel(대본 창 닫힘), no_lines(줄 없음), backwards(시각이 거꾸로)
function makeBundle(raw, tabUrl) {
  const fail = (reason) => ({ ok: false, reason });
  // 이모지가 반으로 잘리지 않게 글자 단위로 자른다.
  const cut = (text, max) => (text.length > max ? Array.from(text).slice(0, max).join("") : text);

  const id = videoIdFromUrl(tabUrl);
  // 번호가 다르면 읽는 사이에 다른 영상으로 넘어간 것이다.
  if (!id || (raw?.video_id && raw.video_id !== id)) return fail("not_video");
  if (raw?.panel !== true) return fail("no_panel");

  const cues = [];
  const seen = new Set();
  let last = 0;
  for (const line of Array.isArray(raw.lines) ? raw.lines : []) {
    if (cues.length >= 20000) break;
    if (!Array.isArray(line)) continue;
    const [seconds, value] = line;
    if (!Number.isInteger(seconds) || seconds < 0 || typeof value !== "string") continue;
    const text = cut(value.trim(), 2000);
    const key = `${seconds} ${text}`;
    if (!text || seen.has(key)) continue;
    if (seconds < last) return fail("backwards");
    last = seconds;
    seen.add(key);
    cues.push([seconds, text]);
  }
  if (!cues.length) return fail("no_lines");

  const date = typeof raw.uploaded_on === "string" ? raw.uploaded_on : "";
  const time = /^\d{4}-\d{2}-\d{2}$/.test(date) ? Date.parse(date) : NaN;
  // 2월 30일처럼 없는 날짜는 다시 글로 바꿨을 때 달라진다.
  const real = !Number.isNaN(time) && new Date(time).toISOString().startsWith(date);

  return {
    ok: true,
    bundle: {
      cue_route: 1,
      source: "youtube",
      video_url: `https://www.youtube.com/watch?v=${id}`,
      title: cut(typeof raw.title === "string" ? raw.title.trim() : "", 200),
      uploaded_on: real ? date : null,
      cues,
    },
  };
}
