"""Share whether the running driving model is actually receiving NOO inputs.

modeld writes a tiny JSON record to /dev/shm; the UI reads it to draw a
high-visibility badge. The record only reflects inputs fed to the model this
frame. It says nothing about driving quality.

States
  active   a drawn (non-black) route map is fed to the model
  partial  a turn command is fed, but there is no route map
  standby  the model accepts NOO inputs, but no valid route is present
  (absent) the model has no nav inputs, so the UI shows nothing

display_state() adds the navigation app's guidance flag so a route that never
reaches the model stands out (no_map). The C3/C4 badge and the Carrot Vision
web badge share it.
"""
import json
import os
import time

import numpy as np

STATUS_PATH = '/dev/shm/carrot-noo.json'
STALE_SECONDS = 1.5
WRITE_INTERVAL = .25
STATES = ('active', 'partial', 'standby')


def classify(model, nav_inputs) -> str | None:
  views = getattr(model, 'views', None) or {}
  if 'nav_map' not in views:
    return None
  # mapsd sends a black image and the tracker an all-zero command when there is no route.
  if np.any(nav_inputs.get('nav_map', 0)):
    return 'active'
  if np.any(nav_inputs.get('navigation', 0)):
    return 'partial'
  return 'standby'


class NooStatusWriter:
  def __init__(self, path: str = STATUS_PATH, clock=time.monotonic):
    self.path = path
    self.clock = clock
    self._next = 0.
    self._last = object()

  def update(self, model, nav_inputs) -> str | None:
    state = classify(model, nav_inputs)
    now = self.clock()
    if state == self._last and now < self._next:
      return state
    self._last, self._next = state, now + WRITE_INTERVAL
    try:
      if state is None:
        if os.path.exists(self.path):
          os.unlink(self.path)
        return state
      tmp = f'{self.path}.tmp'
      with open(tmp, 'w') as stream:
        json.dump({'state': state, 'time': now}, stream)
      os.replace(tmp, self.path)
    except OSError:
      # Display only: never let the badge affect model execution.
      pass
    return state


DISPLAY_STATES = ('active', 'partial', 'no_map', 'standby')


def display_state(state: str | None, guided: bool) -> str | None:
  """active=green, standby=white, partial/no_map=orange (guidance without the map)."""
  if state == 'standby' and guided:
    return 'no_map'
  return state if state in STATES else None


def read_status(now: float | None = None, path: str = STATUS_PATH) -> str | None:
  now = time.monotonic() if now is None else now
  try:
    with open(path, 'rb') as stream:
      record = json.loads(stream.read(256))
    if record['state'] in STATES and 0 <= now - float(record['time']) < STALE_SECONDS:
      return record['state']
  except (OSError, KeyError, ValueError, TypeError):
    pass
  return None
