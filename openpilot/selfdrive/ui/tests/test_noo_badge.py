from openpilot.selfdrive.navigation.noo_status import display_state
from openpilot.selfdrive.ui import noo_badge


def observe(now, state):
  return noo_badge.poll(now, reader=lambda _now: state)


def test_display_state_marks_guidance_without_map():
  assert display_state('active', True) == 'active'
  assert display_state('standby', False) == 'standby'
  assert display_state('standby', True) == 'no_map'
  assert display_state('partial', False) == 'partial'
  assert display_state(None, True) is None
  assert display_state('bogus', False) is None


def test_short_dropout_does_not_blink():
  noo_badge.reset()
  assert observe(1., 'active') == 'active'
  assert observe(2., 'no_map') == 'active'
  assert observe(3., 'active') == 'active'
  assert observe(4., 'standby') == 'active'
  assert observe(5.75, 'standby') == 'active'
  assert observe(6., 'standby') == 'standby'


def test_candidate_change_restarts_hold_even_for_missing_status():
  noo_badge.reset()
  assert observe(1., 'partial') is None
  assert observe(3., 'partial') == 'partial'
  assert observe(4., 'active') == 'active'
  assert observe(5., 'no_map') == 'active'
  assert observe(6., None) == 'active'
  assert observe(7.75, None) == 'active'
  assert observe(8., None) is None


def test_no_banner_state():
  assert not hasattr(noo_badge, '_banner')


def test_poll_is_throttled():
  noo_badge.reset()
  calls = []

  def reader(now):
    calls.append(now)
    return 'active'

  noo_badge.poll(1., reader=reader)
  noo_badge.poll(1.1, reader=reader)
  noo_badge.poll(1.3, reader=reader)
  assert calls == [1., 1.3]


def test_offroad_draw_resets_state():
  noo_badge.reset()
  noo_badge.poll(1., reader=lambda _now: 'active')
  noo_badge.draw(None, onroad=False)
  assert noo_badge._state is None
