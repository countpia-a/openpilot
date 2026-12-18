"use strict";

/* 기기 화면의 NOO 배지와 같은 상태를 서버(/api/navigation/noo)에서 받아온다.
 * 판정은 modeld 가 실제로 모델에 넣은 입력(navigation/noo_status.py) 기준이고,
 * 여기서는 내비 안내 중인지(guided)만 함께 보낸다. HUD가 보이는 동안만 1초마다
 * 묻고, 리플레이 중에는 숨긴다(녹화 당시가 아니라 지금 기기의 상태이므로). */
const PERIOD_MS = 1000;
// Wi-Fi 가 한두 번 놓친 응답으로 배지가 깜박이지 않게 한다.
const STALE_MS = 3500;

export const NOO_STATES = Object.freeze(["active", "standby", "partial", "no_map"]);

export function createNooStatus(target, { guided = () => false, onChange = () => {} } = {}) {
  let running = false;
  let timer = 0;
  let generation = 0;
  let current = null;
  let receivedAt = 0;

  function publish(next) {
    const state = NOO_STATES.includes(next) ? next : null;
    if (state === current) return;
    current = state;
    onChange(state);
  }

  async function poll(id) {
    if (target.CarrotVisionReplay?.isActive?.()) {
      publish(null);
    } else if (!target.document?.hidden) {
      try {
        const response = await target.fetch(`/api/navigation/noo?guided=${guided() ? 1 : 0}`, {
          cache: "no-store",
          signal: target.AbortSignal?.timeout?.(STALE_MS),
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const payload = await response.json();
        if (id !== generation) return;
        receivedAt = Date.now();
        publish(target.CarrotVisionReplay?.isActive?.() ? null : payload?.state);
      } catch {
        if (id !== generation) return;
        if (Date.now() - receivedAt > STALE_MS) publish(null);
      }
    }
    if (id === generation) timer = target.setTimeout(() => poll(id), PERIOD_MS);
  }

  function start() {
    if (running || typeof target.fetch !== "function") return;
    running = true;
    generation += 1;
    void poll(generation);
  }

  function stop() {
    if (!running) return;
    running = false;
    generation += 1;
    target.clearTimeout(timer);
    publish(null);
  }

  return Object.freeze({ start, stop, state: () => current });
}
