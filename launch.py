"""Starts the owner's HUD in place of the official one, only in carrot-jetlink-hud.

The official release is never changed. A version of the owner's screen names the official files it was made from;
when the release has other ones, or the screen keeps stopping, the official HUD starts as before.
New versions come from the owner's GitHub, signed with the owner's key, and are used from the next boot.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request

HOME = Path(__file__).resolve().parent
RUNTIME = HOME.parent
URL = 'https://raw.githubusercontent.com/countpia-a/openpilot/my-hud/version.json'
STARTS = Path('/dev/shm/my-hud-starts.json')
HUD = 'tools/jetlink/hud.py'
MAX_SIZE = 4 << 20


def digest(path):
  return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def verified(raw):
  """The version's content, or an exception: signed by the owner, plain relative paths, whole files."""
  from Crypto.PublicKey import ECC
  from Crypto.Signature import eddsa
  box = json.loads(raw)
  payload = box['payload'].encode()
  key = ECC.import_key((HOME / 'owner-public.pem').read_text())
  eddsa.new(key, 'rfc8032').verify(payload, base64.b64decode(box['signature'], validate=True))
  version = json.loads(payload)
  for name in version['files']:
    if Path(name).is_absolute() or '..' in Path(name).parts:
      raise ValueError('Unsafe path')
  return version


def fits(version, release):
  return all(digest(release / name) == sha for name, sha in version['base'].items())


def tree(version, release):
  """The official release with the owner's files in it, made once per release and version."""
  commit = (release / 'SOURCE_COMMIT').read_text().strip()
  target = HOME / 'trees' / f"{commit[:12]}-{version['number']}"
  if target.is_dir():
    return target
  target.parent.mkdir(exist_ok=True)
  for old in target.parent.iterdir():
    shutil.rmtree(old)
  temporary = target.with_name('new')
  shutil.copytree(release, temporary, symlinks=True)
  for name, content in version['files'].items():
    path = temporary / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
  os.sync()
  os.rename(temporary, target)
  return target


def stopping():
  """Six starts within a minute: the screen does not hold, so this boot keeps the official one."""
  try:
    starts = json.loads(STARTS.read_text())
  except (OSError, ValueError):
    starts = []
  if starts == 'official':
    return True
  starts = [t for t in starts if time.monotonic() - t < 60] + [time.monotonic()]
  STARTS.write_text(json.dumps('official' if len(starts) > 5 else starts))
  return len(starts) > 5


def choose():
  release = (RUNTIME / 'current').resolve()
  if stopping():
    return release, 'keeps stopping'
  reason = 'no version'
  for name in ('version.json', 'version-before.json'):
    try:
      version = verified((HOME / name).read_bytes())
      if fits(version, release):
        return tree(version, release), f"version {version['number']}"
      reason = 'made for another release'
    except FileNotFoundError:
      continue
    except Exception as error:
      reason = f'{type(error).__name__}: {error}'
  return release, reason


def update():
  """Fetch a newer version; a screen that is running is left alone."""
  for _ in range(20):
    try:
      with urllib.request.urlopen(URL, timeout=20) as response:
        raw = response.read(MAX_SIZE + 1)
      break
    except OSError:
      time.sleep(30)
  else:
    return
  if len(raw) > MAX_SIZE:
    return
  new, path = verified(raw), HOME / 'version.json'
  if path.exists():
    if new['number'] <= verified(path.read_bytes())['number']:
      return
    shutil.copyfile(path, HOME / 'version-before.json')
  temporary = path.with_suffix('.new')
  temporary.write_bytes(raw)
  os.sync()
  os.replace(temporary, path)


if __name__ == '__main__':
  if sys.argv[1:] == ['--update']:
    update()
  else:
    root, why = (RUNTIME / 'current').resolve(), 'launcher error'
    try:
      root, why = choose()
      subprocess.Popen([sys.executable, __file__, '--update'], stdin=subprocess.DEVNULL)
    except Exception as error:
      print('My HUD:', type(error).__name__, error, flush=True)
    print('My HUD:', why, '->', root, flush=True)
    os.execv(sys.executable, [sys.executable, str(root / HUD), *sys.argv[1:]])
