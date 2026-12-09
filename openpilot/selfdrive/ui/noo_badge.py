"""High-visibility NOO indicator for the C3 and C4 driving screens.

- active : solid cyan pill "NOO 작동중" with a pulsing outline
- partial: amber outline "NOO 안내만" (guidance without the route map)
- standby: dim outline "NOO 대기" (N16 loaded, no valid route)
A centred banner flashes for a few seconds when NOO starts, so the
change is noticed without looking for the badge.
"""
import math
import time

from openpilot.selfdrive.navigation.noo_status import read_status
from openpilot.selfdrive.ui.b1_badge import badge_size

LABELS = {
  'active': 'NOO 작동중',
  'partial': 'NOO 안내만',
  'standby': 'NOO 대기',
}
ACTIVE_RGB = (0, 214, 255)
PARTIAL_RGB = (255, 184, 48)
STANDBY_RGB = (150, 158, 168)
BANNER_SECONDS = 3.
BANNER_COOLDOWN = 60.
STATE_HOLD = 2.
POLL_INTERVAL = .25
_next = 0.
_state = None
_pending = None  # (new state, first observed time)
_banner = None
_last_banner_at = -math.inf


def poll(now: float, reader=read_status):
  """Refresh the displayed state and queue a banner on activation."""
  global _next, _state, _pending, _banner, _last_banner_at
  if now < _next:
    return _state
  _next = now + POLL_INTERVAL
  observed = reader(now)
  if observed == _state:
    _pending = None
  elif observed == 'active':
    _state = observed
    _pending = None
    if now - _last_banner_at >= BANNER_COOLDOWN:
      _banner = ('NOO ??', ACTIVE_RGB, now)
      _last_banner_at = now
  elif _pending is None or observed != _pending[0]:
    _pending = (observed, now)
  elif now - _pending[1] >= STATE_HOLD:
    _state = observed
    _pending = None
  return _state


def reset(*, preserve_cooldown=False):
  global _next, _state, _pending, _banner, _last_banner_at
  _next, _state, _pending, _banner = 0., None, None, None
  if not preserve_cooldown:
    _last_banner_at = -math.inf


def draw(rect, *, onroad: bool, top: float | None = None, right_margin: float | None = None):
  now = time.monotonic()
  if not onroad:
    reset(preserve_cooldown=True)
    return
  state = poll(now)
  if state is None and _banner is None:
    return

  import pyray as rl
  from openpilot.system.ui.lib.application import FontWeight, gui_app
  from openpilot.system.ui.lib.text_measure import measure_text_cached
  font = gui_app.font(FontWeight.DISPLAY)
  big = rect.width >= 1200

  if state is not None:
    size, h = badge_size(rect)
    text = LABELS[state]
    text_w = measure_text_cached(font, text, size).x
    pad_x, pad_y = size * .6, size * .24
    w = text_w + pad_x * 2
    x = rect.x + rect.width - (24 if right_margin is None else right_margin) - w
    y = rect.y + (92 if top is None else top)
    box = rl.Rectangle(x, y, w, h)
    if state == 'active':
      pulse = .5 + .5 * math.sin(now * 2 * math.pi)  # 1 Hz
      rl.draw_rectangle_rounded(box, .7, 8, rl.Color(*ACTIVE_RGB, 240))
      rl.draw_rectangle_rounded_lines_ex(box, .7, 8, 2, rl.Color(255, 255, 255, int(90 + 140 * pulse)))
      rl.draw_text_ex(font, text, rl.Vector2(x + pad_x, y + pad_y), size, 0, rl.Color(0, 0, 0, 255))
    else:
      rgb = PARTIAL_RGB if state == 'partial' else STANDBY_RGB
      rl.draw_rectangle_rounded(box, .7, 8, rl.Color(0, 0, 0, 160))
      rl.draw_rectangle_rounded_lines_ex(box, .7, 8, 2, rl.Color(*rgb, 230))
      rl.draw_text_ex(font, text, rl.Vector2(x + pad_x, y + pad_y), size, 0, rl.Color(*rgb, 255))

  _draw_banner(rl, font, rect, now, big, measure_text_cached)


def _draw_banner(rl, font, rect, now, big, measure):
  global _banner
  if _banner is None:
    return
  text, rgb, started = _banner
  age = now - started
  if age >= BANNER_SECONDS:
    _banner = None
    return
  alpha = 1. if age < BANNER_SECONDS - .6 else (BANNER_SECONDS - age) / .6
  size = 64 if big else 48
  text_w = measure(font, text, size).x
  w, h = text_w + size * 1.4, size * 1.6
  x = rect.x + (rect.width - w) / 2
  y = rect.y + rect.height * .30
  rl.draw_rectangle_rounded(rl.Rectangle(x, y, w, h), .5, 12, rl.Color(0, 0, 0, int(190 * alpha)))
  rl.draw_rectangle_rounded_lines_ex(rl.Rectangle(x, y, w, h), .5, 12, 5, rl.Color(*rgb, int(255 * alpha)))
  rl.draw_text_ex(font, text, rl.Vector2(x + size * .7, y + size * .3), size, 0, rl.Color(*rgb, int(255 * alpha)))
