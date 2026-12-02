# 만리장성 만들기 (Great Wall Builder) — Roblox

피라미드 건설 게임의 메커닉(벽돌을 모아서 쌓고, 쌓은 양만큼 구조물이 자라는 것)을
거의 그대로 가져와 "만리장성 쌓기"로 바꾼 버전이다. `AGENTS.md`(YouTube 파트)와
별개로, 팀 과제 "게임" 결과물을 위한 독립 Roblox 프로젝트다.

## 메커닉

1. 맵 한쪽에 **벽돌 생성기(BrickSpawner)**가 있고, 플레이어가 그 위를 지나가면
   손에 벽돌 하나가 들린다 (피라미드 게임의 "블록 줍기"와 동일한 구조).
2. 플레이어가 **성벽 끝(WallEnd)**까지 벽돌을 날라 놓으면, 성벽이 한 칸 길어진다.
3. 성벽 길이가 늘어날 때마다 `Leaderstats`에 플레이어별 기여도(놓은 벽돌 수)가
   쌓이고, 전체 성벽 길이가 `WallProgressGui`에 실시간으로 표시된다.
4. 일정 길이(`WALL_GOAL_STUDS`)에 도달하면 라운드가 끝나고, 기여도 상위
   플레이어에게 보상(코인)을 지급한 뒤 성벽을 초기화하고 새 라운드를 시작한다.

피라미드 게임과 다른 점은 "쌓아 올리는 것"이 아니라 "옆으로 길게 잇는 것"뿐이고,
나머지 보상·라운드·리더보드 구조는 동일하게 가져왔다.

## 파일 구조

```
src/
  ServerScriptService/
    GreatWallServer.server.lua   라운드 진행, 벽돌 지급, 성벽 연장, 보상 지급, 리더보드
  ReplicatedStorage/
    WallConfig.lua               숫자 설정(코드가 가진 값 — 설계 문서에 흩어지지 않게 한 곳에 모음)
    RemoteEvents.lua             클라이언트 ↔ 서버 통신용 RemoteEvent 정의
  StarterGui/
    WallProgressGui.client.lua   성벽 진행도·리더보드 UI 갱신
```

## Roblox Studio에 가져오기

이 저장소에는 `.rbxl` 프로젝트 파일이 없다(바이너리라 git으로 관리하기 어려움).
대신 Rojo로 동기화하도록 만들었다.

1. Roblox Studio에 [Rojo](https://rojo.space/) 플러그인 설치
2. 빈 Baseplate를 새로 만들고 `rojo serve` 실행 후 플러그인에서 연결
3. `ServerScriptService`, `ReplicatedStorage`, `StarterGui` 아래에 위 스크립트들이
   그대로 들어간다
4. `WallEnd` 파트와 `BrickSpawner` 파트, `Leaderstats` 폴더는 Studio에서 직접
   배치해야 한다 (좌표는 맵마다 다르므로 스크립트로 강제하지 않음) — 각 스크립트
   상단 주석에 어떤 이름의 파트/폴더가 필요한지 적어 뒀다

## 아직 안 된 것

- 실제 맵(지형·성벽 모델링)은 없다. 이 스크립트는 메커닉(로직)만 구현했다
- `.rbxl`/`.rbxlx`로 내보낸 실제 Studio 파일은 없다 — Rojo로 직접 조립해야 한다
- 인트로 영상(`docs/promo/intro_video.mp4`)은 이 게임의 실제 플레이 영상이 아니라 텍스트
  모션 그래픽이다 — 실제 게임 플레이 푸티지가 생기면 그걸로 교체한다 (`docs/intro_video_storyboard.md`)
