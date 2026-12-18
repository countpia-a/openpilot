"use strict";

import { el, setText, setHidden } from "../dom.js";

/* NOO 배지 — 기기 화면(C3·C4)과 같은 색·같은 한글.
 * active=초록 바탕 "NOO 작동중" / standby=흰 글자 "NOO 대기" /
 * partial=주황 "NOO 안내만" / no_map=주황 "NOO 지도없음". null이면 숨긴다. */
export const NOO_LABELS = Object.freeze({
  active: "NOO 작동중",
  standby: "NOO 대기",
  partial: "NOO 안내만",
  no_map: "NOO 지도없음",
});

export function createNooBadge(doc) {
  const root = el(doc, "div", { class: "chud-noo", text: "", attrs: { role: "status" } });

  function set(state) {
    const label = NOO_LABELS[state];
    root.dataset.state = label ? state : "";
    setText(root, label || "");
    root.setAttribute("aria-label", label || "");
    setHidden(root, !label);
  }

  set(null);
  return { el: root, set };
}
