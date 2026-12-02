--[[
	WallConfig.lua
	숫자 설정을 한 곳에 모은다. (AGENTS.md 원칙과 동일: 숫자는 코드가, 해석은 사람/디자인이)
	ReplicatedStorage에 둬서 서버·클라이언트 양쪽에서 require 할 수 있게 한다.
]]

return {
	-- 벽돌 하나가 성벽을 늘리는 길이 (studs)
	BRICK_LENGTH_STUDS = 4,

	-- 라운드 종료 조건: 성벽 전체 길이가 이 값에 도달하면 라운드 종료
	WALL_GOAL_STUDS = 400,

	-- 플레이어가 벽돌 생성기를 다시 밟을 수 있을 때까지의 쿨다운 (초)
	BRICK_PICKUP_COOLDOWN_SECONDS = 1.5,

	-- 라운드 종료 시 기여도 상위 N명에게 보상
	REWARD_TOP_N = 3,
	REWARD_COINS_BY_RANK = { 50, 30, 15 }, -- 1등/2등/3등

	-- 라운드 종료 후 다음 라운드 시작까지 대기 (초)
	ROUND_COOLDOWN_SECONDS = 10,

	-- 필요한 파트/폴더 이름 (Studio에서 직접 배치해야 함)
	PART_NAMES = {
		BRICK_SPAWNER = "BrickSpawner", -- Workspace의 Part, Touched 이벤트로 벽돌 지급
		WALL_END = "WallEnd",           -- Workspace의 Part, 성벽이 늘어나는 기준점
		LEADERSTATS_FOLDER = "leaderstats",
	},
}
