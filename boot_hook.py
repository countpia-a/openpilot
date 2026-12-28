"""Protected images forget /etc at every boot: put the HUD drop-in back before the HUD starts. Never stops a boot."""
from pathlib import Path
import subprocess

DROPIN = Path('/run/systemd/system/carrot-jetlink-hud.service.d/my-hud.conf')
TEXT = """[Service]
ExecStart=
ExecStart=/opt/carrot-jetlink/venv/bin/python /opt/carrot-jetlink/my-hud/launch.py
"""

if Path('/opt/carrot-jetlink/my-hud/launch.py').is_file():
  DROPIN.parent.mkdir(parents=True, exist_ok=True)
  DROPIN.write_text(TEXT)
  subprocess.run(['systemctl', 'daemon-reload'], check=True, timeout=10)
