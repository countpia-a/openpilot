"""sudo python3 install.py            put the owner's HUD in
sudo python3 install.py --look      only look, change nothing
sudo python3 install.py --remove    take it out again, everything as before

Only the HUD service is redirected. The official release, the driving model and the updater's key stay as they are.
"""
from pathlib import Path
import os
import pwd
import shutil
import subprocess
import sys

SOURCE = Path(__file__).resolve().parent
ROOT = Path('/opt/carrot-jetlink')
LINE = "  import subprocess as _s; _s.run(['/usr/bin/python3', '/opt/carrot-jetlink/updater/my_hud_hook.py'], timeout=30)  # my-hud\n"
MAIN = "if __name__ == '__main__':\n"


def hook(updater, add):
  """One marked line in front of the updater's main(); its original is kept next to it."""
  text = updater.read_text()
  clean = ''.join(l for l in text.splitlines(True) if not l.endswith('# my-hud\n'))
  if add:
    if clean.count(MAIN) != 1:
      raise SystemExit('The updater looks different; nothing was changed.')
    clean = clean.replace(MAIN, MAIN + LINE)
  if clean != text:
    temporary = updater.with_suffix('.my-hud')
    temporary.write_text(clean)
    temporary.chmod(0o644)
    os.sync()
    os.replace(temporary, updater)


def systemctl(*args):
  subprocess.run(['systemctl', *args], check=True, timeout=45)


def look(root=ROOT):
  """Read only: is this the Jetson the screen was made for? Prints what it finds; returns the HUD service's user."""
  import json
  show = lambda key: subprocess.run(['systemctl', 'show', '-p', key, '--value', 'carrot-jetlink-hud'], capture_output=True, text=True).stdout.strip()
  start, user = show('ExecStart'), show('User')
  commit = (root / 'current/SOURCE_COMMIT').read_text().strip() if (root / 'current/SOURCE_COMMIT').is_file() else 'none'
  free = shutil.disk_usage(root).free >> 20 if root.is_dir() else 0
  base = json.loads(json.loads((SOURCE / 'version.json').read_text())['payload'])['base']
  import hashlib
  other = [n for n, sha in base.items() if not (root / 'current' / n).is_file() or hashlib.sha256((root / 'current' / n).read_bytes()).hexdigest() != sha]
  print('release  ', commit, '\nprotected', Path('/etc/carrot-jetlink-protected.json').exists(), '\nfree MB  ', free,
        '\nHUD user ', user, '\nHUD start', start, '\nfiles that differ', other or 'none')
  for bad, why in ((not user, 'no HUD service'), ('/opt/carrot-jetlink/' not in start or ('hud.py' not in start and 'my-hud' not in start), 'the HUD service starts something else'),
                   (free < 500, 'too little space'), (other, 'made for another release')):
    if bad:
      raise SystemExit('STOP: ' + why + '. Nothing was changed.')
  return user


def install(root=ROOT, run=systemctl, owner='jetlink'):
  updater = root / 'updater'
  if not (root / 'current/tools/jetlink/hud.py').is_file() or not (updater / 'update_host.py').is_file():
    raise SystemExit('This is not the expected Jetson; nothing was changed.')
  home = root / 'my-hud'
  home.mkdir(exist_ok=True)
  for name in ('launch.py', 'owner-public.pem', 'version.json'):
    shutil.copyfile(SOURCE / name, home / name)
  if owner:
    user = pwd.getpwnam(owner)
    for path in (home, *home.rglob('*')):
      os.chown(path, user.pw_uid, user.pw_gid, follow_symlinks=False)
  shutil.copyfile(SOURCE / 'boot_hook.py', updater / 'my_hud_hook.py')
  hook(updater / 'update_host.py', True)
  os.sync()
  if run:
    subprocess.run(['/usr/bin/python3', str(updater / 'my_hud_hook.py')], check=True, timeout=30)
    run('restart', 'carrot-jetlink-hud')
  print('IN: the HUD now starts through my-hud.')


def remove(root=ROOT, run=systemctl):
  hook(root / 'updater/update_host.py', False)
  (root / 'updater/my_hud_hook.py').unlink(missing_ok=True)
  shutil.rmtree(root / 'my-hud', ignore_errors=True)
  if run:
    Path('/run/systemd/system/carrot-jetlink-hud.service.d/my-hud.conf').unlink(missing_ok=True)
    run('daemon-reload')
    run('restart', 'carrot-jetlink-hud')
  print('OUT: everything as before.')


if __name__ == '__main__':
  if os.geteuid() != 0:
    raise SystemExit('Run it with sudo.')
  if '--remove' in sys.argv:
    remove()
  else:
    user = look()
    if '--look' not in sys.argv:
      install(owner=user)
