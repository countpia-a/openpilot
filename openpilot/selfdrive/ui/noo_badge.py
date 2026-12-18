"""NOO indicator for the C3 and C4 driving screens.

The state comes from what modeld actually fed the model (noo_status). Colours
follow the Carrot Vision web badge so a glance tells the story:
- active : green fill        "NOO 작동중"   route map reaches the model
- standby: white text        "NOO 대기"     model ready, no destination
- partial: orange text       "NOO 안내만"   turn command without the route map
- no_map : orange text       "NOO 지도없음" navigation is guiding but no map reaches the model
No banner and no pulse while driving. A change away from the shown state must
hold for STATE_HOLD seconds, so short dropouts do not blink the badge.
"""
import time

from openpilot.selfdrive.navigation.noo_status import display_state, read_status
from openpilot.selfdrive.ui.b1_badge import badge_size

LABELS = {
  'active': 'NOO 작동중',
  'standby': 'NOO 대기',
  'partial': 'NOO 안내만',
  'no_map': 'NOO 지도없음',
}
GREEN_RGB = (0, 200, 70)
WHITE_RGB = (235, 235, 235)
ORANGE_RGB = (255, 165, 0)
STATE_HOLD = 2.
POLL_INTERVAL = .25
_next = 0.
_state = None
_pending = None  # (new state, first observed time)


def guided_now() -> bool:
  """True while the navigation app is guiding to a destination."""
  try:
    from openpilot.selfdrive.ui.ui_state import ui_state
    return int(ui_state.sm['carrotMan'].nGoPosDist) > 0
  except Exception:
    return False


def observe(now: float) -> str | None:
  return display_state(read_status(now), guided_now())


def poll(now: float, reader=observe):
  """Refresh the displayed state. Turning green is immediate; any other change must hold."""
  global _next, _state, _pending
  if now < _next:
    return _state
  _next = now + POLL_INTERVAL
  observed = reader(now)
  if observed == _state:
    _pending = None
  elif observed == 'active':
    _state = observed
    _pending = None
  elif _pending is None or observed != _pending[0]:
    _pending = (observed, now)
  elif now - _pending[1] >= STATE_HOLD:
    _state = observed
    _pending = None
  return _state


def reset():
  global _next, _state, _pending
  _next, _state, _pending = 0., None, None


def draw(rect, *, onroad: bool, top: float | None = None, right_margin: float | None = None):
  if not onroad:
    reset()
    return
  state = poll(time.monotonic())
  if state is None:
    return

  import pyray as rl
  from openpilot.system.ui.lib.application import FontWeight, gui_app
  from openpilot.system.ui.lib.text_measure import measure_text_cached
  font = gui_app.font(FontWeight.DISPLAY)

  size, h = badge_size(rect)
  text = LABELS[state]
  text_w = measure_text_cached(font, text, size).x
  pad_x, pad_y = size * .6, size * .24
  w = text_w + pad_x * 2
  x = rect.x + rect.width - (24 if right_margin is None else right_margin) - w
  y = rect.y + (92 if top is None else top)
  box = rl.Rectangle(x, y, w, h)
  if state == 'active':
    rl.draw_rectangle_rounded(box, .7, 8, rl.Color(*GREEN_RGB, 240))
    rl.draw_text_ex(font, text, rl.Vector2(x + pad_x, y + pad_y), size, 0, rl.Color(0, 0, 0, 255))
  else:
    rgb = WHITE_RGB if state == 'standby' else ORANGE_RGB
    rl.draw_rectangle_rounded(box, .7, 8, rl.Color(0, 0, 0, 170))
    rl.draw_rectangle_rounded_lines_ex(box, .7, 8, 2, rl.Color(*rgb, 230))
    rl.draw_text_ex(font, text, rl.Vector2(x + pad_x, y + pad_y), size, 0, rl.Color(*rgb, 255))
