#!/usr/bin/env bash
# Runs on the comma: takes the owner's HUD files to the Jetson in the same car.
#   bash go.sh look      only look, change nothing
#   bash go.sh in        put the HUD in
#   bash go.sh out       take it out, everything as before
# The key is typed in by the owner, stays in memory only and is removed after in/out or a reboot.
set -u
done_text="출발하면(P·R 이 아닐 때) 새 화면이 나옵니다. 콤마 설정은 바꿀 것이 없습니다."
what=${1:-in}
case $what in look) args=--look; done_text="보기만 했습니다. 바뀐 것은 없습니다." ;; in) args= ;; out) args=--remove; done_text="원래 화면으로 돌렸습니다." ;; *) echo "look / in / out"; exit 1 ;; esac
key=/dev/shm/my-hud-key
work=$(mktemp -d /dev/shm/my-hud.XXXXXX) || exit 1
trap 'rm -rf "$work"' EXIT
stop() { echo; echo "멈춤: $1"; echo "바뀐 것은 없습니다. 안 되면 이 화면을 찍어 알려 주세요."; exit 1; }

[ "$(cat /data/params/d/IsOnroad 2>/dev/null)" != 1 ] || stop "주행 중입니다. 차를 세우고 콤마가 대기 화면일 때 하세요."
command -v ssh >/dev/null || stop "콤마에 ssh 가 없습니다."

if ! ssh-keygen -y -P '' -f "$key" >/dev/null 2>&1; then
  echo "열쇠 파일 내용을 통째로 붙여넣고 엔터를 누르세요. (글자는 화면에 안 보입니다)"
  stty -echo 2>/dev/null
  text=
  while IFS= read -r line; do
    line=${line//$'\r'/}
    text+="$line"$'\n'
    case $line in *"-----END"*) break ;; esac
  done </dev/tty
  stty echo 2>/dev/null
  (umask 077; printf '%s' "$text" >"$key")
  ssh-keygen -y -P '' -f "$key" >/dev/null 2>&1 || { rm -f "$key"; stop "열쇠가 아니거나, 덜 붙었거나, 암호가 걸린 열쇠입니다. (암호를 걸었으면 윈도우로 설치해 주세요)"; }
fi

opts=(-i "$key" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=6 -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/dev/shm/my-hud-hosts)
echo "젯슨을 찾는 중... (1분쯤)"
open() { timeout 2 bash -c "exec 3<>/dev/tcp/$1/22" 2>/dev/null && echo "$1" >>"$work/open"; }
touch "$work/open"
for net in $(ip -4 -o addr show scope global | awk '{print $4}' | cut -d/ -f1 | sed 's/\.[0-9]*$//' | sort -u); do
  for n in $(seq 1 254); do open "$net.$n" & [ $((n % 64)) = 0 ] && wait; done
  wait
done
jetson=
for ip in $(sort -u "$work/open"); do
  if ssh "${opts[@]}" "jetlink@$ip" 'test -d /opt/carrot-jetlink' </dev/null 2>/dev/null; then jetson=$ip; break; fi
done
[ -n "$jetson" ] || stop "젯슨에 못 들어갔습니다. (문이 열린 기기 $(sort -u "$work/open" | wc -l)대)"
echo "찾았습니다."

from=https://raw.githubusercontent.com/countpia-a/openpilot/my-hud
while read -r sha name; do
  curl -fsSL --max-time 60 -o "$work/$name" "$from/$name" || stop "파일을 못 받았습니다: $name"
  echo "$sha  $work/$name" | sha256sum -c --quiet >/dev/null 2>&1 || stop "받은 파일이 다릅니다: $name"
done <<'FILES'
32c19227fb8371ef5b23a471c21fb4fd49852fe359270894ebf6e1e4d9ceec1e boot_hook.py
83bdbc0ddf1ed8f228ef58db7e501af65b3abd95ea501f8b16050b2a7b8553c0 install.py
44f674f35b56bd5dfff4b78ce522499589a07fc62c4d7b6276441db02b22b71a launch.py
3cfacf54cc73c2b3d6d6e1fcd63b6438474cda541ca896a22f9ab96f80ee08cd owner-public.pem
0f47ddc43df5d979da20c6bd2d999808708e9be71d0e1ef8eaed96e003257257 version.json
FILES

rm -f "$work/open"
ssh "${opts[@]}" "jetlink@$jetson" 'rm -rf /tmp/my-hud-files && mkdir -m 700 /tmp/my-hud-files' </dev/null || stop "젯슨에 자리를 못 만들었습니다."
scp -q "${opts[@]}" "$work"/* "jetlink@$jetson:/tmp/my-hud-files/" || stop "젯슨으로 못 보냈습니다."
ssh "${opts[@]}" "jetlink@$jetson" "sudo -n python3 -X utf8 /tmp/my-hud-files/install.py $args; r=\$?; rm -rf /tmp/my-hud-files; exit \$r" </dev/null
result=$?
[ "$what" = look ] || [ $result != 0 ] || rm -f "$key"
echo
[ $result = 0 ] && echo "끝났습니다. $done_text" || echo "끝까지 못 했습니다. 위 글을 찍어 알려 주세요."
exit $result
