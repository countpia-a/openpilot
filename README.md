# my-hud

carrotpilot Jetson HUD(9.2인치)용 개인 화면입니다. 젯슨의 화면 서비스만 바꾸고, 주행 모델과 콤마는 건드리지 않습니다. 개인 차량에 맞춘 것이라 다른 차에서는 확인하지 않았습니다.

- 켜기: 외부 HUD 화면 모드 0 + 카메라 뷰 모드 2
- `install.py --look` 보기만 / `install.py` 넣기 / `install.py --remove` 빼기 (젯슨에서 sudo)
- 젯슨 프로그램이 다른 판이면 원래 화면이 나옵니다.

`version.json`의 화면 코드는 ajouatom/openpilot(0cb67d46)을 고친 것이고, 차선 그리기는 leehyuk1108/carrotpilot(WIP-FR)에서 가져왔습니다. 모두 MIT 라이선스입니다.
