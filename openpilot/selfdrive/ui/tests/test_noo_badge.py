from openpilot.selfdrive.ui import noo_badge


def run(states):
  noo_badge.reset()
  seq = iter(states)
  banners = []
  for i in range(len(states)):
    noo_badge.poll(i * 1., reader=lambda _now: next(seq))
    banners.append(noo_badge._banner[0] if noo_badge._banner else None)
  return banners


def test_banner_on_start_and_stop():
  banners = run(['standby', 'active', 'active', 'partial'])
  assert banners[0] is None
  assert banners[1] == 'NOO 시작'
  assert banners[3] == 'NOO 해제'


def test_no_banner_without_activation():
  assert run(['standby', 'partial', None, 'standby']) == [None] * 4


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
