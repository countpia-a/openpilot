from openpilot.selfdrive.ui import noo_badge


def observe(now, state):
  return noo_badge.poll(now, reader=lambda _now: state)


def test_flicker_does_not_change_display_or_restart_banner():
  noo_badge.reset()
  assert observe(1., 'active') == 'active'
  banner = noo_badge._banner
  assert banner[0] == 'NOO 시작'
  assert observe(2., 'partial') == 'active'
  assert observe(3., 'active') == 'active'
  assert observe(4., 'standby') == 'active'
  assert observe(5.75, 'standby') == 'active'
  assert observe(6., 'standby') == 'standby'
  assert noo_badge._banner == banner  # no stop banner


def test_candidate_change_restarts_hold_even_for_missing_status():
  noo_badge.reset()
  assert observe(1., 'partial') is None
  assert observe(3., 'partial') == 'partial'
  assert observe(4., 'active') == 'active'
  assert observe(5., 'standby') == 'active'
  assert observe(6., None) == 'active'
  assert observe(7.75, None) == 'active'
  assert observe(8., None) is None


def test_start_banner_cooldown_survives_offroad_and_allows_exact_boundary():
  noo_badge.reset()
  assert observe(1., 'active') == 'active'
  noo_badge.draw(None, onroad=False)
  assert observe(60.75, 'active') == 'active'
  assert noo_badge._banner is None
  noo_badge.draw(None, onroad=False)
  assert observe(61., 'active') == 'active'
  assert noo_badge._banner[2] == 61.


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
  assert noo_badge._state is None and noo_badge._banner is None
