/*
 * 무엇: 작은 창의 동작.
 * 하는 일: 열자마자 보고 있는 탭의 대본을 읽어 클립보드에 담고 결과를 알린다.
 * 근거: docs/13-transcript-extractor.md, D-0021
 * 이력: 2026-12-23  eple-lab (Claude)  처음 작성
 */
const CUE_ROUTE = "http://127.0.0.1:8000/";

const $ = (id) => document.getElementById(id);

// 글은 textContent로만 넣는다. 페이지에서 온 값이 코드로 실행되지 않게.
function show(id, text) {
  $(id).textContent = text;
  $(id).hidden = false;
}

function showSteps(steps) {
  for (const step of steps) {
    const item = document.createElement("li");
    item.textContent = step;
    $("steps").append(item);
  }
  $("steps").hidden = false;
}

function explain(reason) {
  if (reason === "not_video") {
    show("head", "유튜브 영상 페이지에서 눌러 주세요");
  } else if (reason === "no_panel") {
    show("head", "대본 창을 먼저 열어 주세요");
    showSteps(["영상 설명의 \"더보기\"를 누르세요", "\"스크립트 표시\"를 누르세요", "대본이 나오면 이 단추를 다시 누르세요"]);
  } else if (reason === "no_lines") {
    show("head", "대본 창에서 줄을 찾지 못했어요");
    show("name", "대본이 다 나온 뒤 다시 눌러 주세요. 그래도 안 되면 복사해서 붙여넣어 주세요.");
  } else if (reason === "backwards") {
    show("head", "대본의 시각 순서가 맞지 않아요");
    show("name", "페이지를 새로고침하고 대본 창을 다시 연 뒤 눌러 주세요.");
  } else {
    show("head", "이 페이지는 읽지 못했어요");
    show("name", "페이지를 새로고침한 뒤 다시 눌러 주세요.");
  }
}

async function copy(bundle) {
  const count = bundle.cues.length.toLocaleString("ko-KR");
  try {
    await navigator.clipboard.writeText(JSON.stringify(bundle));
    show("head", `대본 ${count}줄을 담았어요`);
    $("copy").hidden = true;
    $("open").hidden = false;
  } catch {
    show("head", `대본 ${count}줄을 읽었어요. 아래 단추로 복사해 주세요`);
    $("copy").hidden = false;
  }
}

async function main() {
  $("open").addEventListener("click", () => chrome.tabs.create({ url: CUE_ROUTE }));
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!videoIdFromUrl(tab?.url)) return explain("not_video");
    const [injected] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      world: "MAIN",
      func: readYouTube,
    });
    if (!injected?.result) return explain("unreadable");
    const made = makeBundle(injected.result, tab.url);
    if (!made.ok) return explain(made.reason);
    const { bundle } = made;
    show("name", bundle.title || "(제목 없음)");
    show("date", bundle.uploaded_on ? `올린 날 ${bundle.uploaded_on}` : "올린 날은 찾지 못했어요. 붙여넣은 뒤 직접 적어 주세요");
    $("copy").addEventListener("click", () => copy(bundle));
    await copy(bundle);
  } catch {
    explain("unreadable");
  }
}

main();
