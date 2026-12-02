--[[
	GreatWallServer.server.lua

	만리장성 만들기 — 피라미드 건설 게임 메커닉을 그대로 가져온 버전.
	"블록을 주워서 구조물까지 날라 놓으면 구조물이 자란다 → 목표 도달 시 보상 →
	초기화 후 새 라운드"의 흐름은 피라미드 게임과 동일하고, 쌓는 방향만
	"위로"에서 "옆으로(성벽 길이)"로 바꿨다.

	Studio에 미리 배치해야 하는 것 (WallConfig.PART_NAMES 참고):
	- Workspace.BrickSpawner : Part (플레이어가 밟으면 벽돌을 "소지" 상태로 만듦)
	- Workspace.WallEnd      : Part (성벽이 늘어나는 기준점. 이 파트를 매 벽돌마다
	                            BRICK_LENGTH_STUDS만큼 뒤로 이동시켜 "성벽이 길어지는"
	                            시각 효과를 만든다)
]]

local Players = game:GetService("Players")
local Workspace = game:GetService("workspace")
local ServerStorage = game:GetService("ServerStorage")

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Config = require(ReplicatedStorage:WaitForChild("WallConfig"))
local Remotes = require(ReplicatedStorage:WaitForChild("RemoteEvents"))

-- ============================================================================
-- 상태
-- ============================================================================

local wallLengthStuds = 0
local contributionByUserId = {} -- [userId] = 벽돌 수
local playerHoldingBrick = {}   -- [userId] = true/false (벽돌 소지 여부)
local roundActive = true

-- ============================================================================
-- leaderstats (플레이어별 기여도 표시)
-- ============================================================================

local function setupLeaderstats(player)
	local folder = Instance.new("Folder")
	folder.Name = Config.PART_NAMES.LEADERSTATS_FOLDER
	folder.Parent = player

	local bricks = Instance.new("IntValue")
	bricks.Name = "쌓은 벽돌"
	bricks.Value = 0
	bricks.Parent = folder

	local coins = Instance.new("IntValue")
	coins.Name = "코인"
	coins.Value = 0
	coins.Parent = folder
end

Players.PlayerAdded:Connect(function(player)
	setupLeaderstats(player)
	contributionByUserId[player.UserId] = 0
	playerHoldingBrick[player.UserId] = false
end)

Players.PlayerRemoving:Connect(function(player)
	contributionByUserId[player.UserId] = nil
	playerHoldingBrick[player.UserId] = nil
end)

-- ============================================================================
-- 진행도 브로드캐스트
-- ============================================================================

local function broadcastProgress()
	-- 기여도 상위 5명만 간단히 보여준다 (피라미드 게임의 "기여 순위" UI와 동일한 역할)
	local ranking = {}
	for _, player in ipairs(Players:GetPlayers()) do
		local count = contributionByUserId[player.UserId] or 0
		table.insert(ranking, { name = player.Name, count = count })
	end
	table.sort(ranking, function(a, b)
		return a.count > b.count
	end)
	local top = {}
	for i = 1, math.min(5, #ranking) do
		top[i] = ranking[i]
	end

	Remotes.WallProgressUpdated:FireAllClients({
		wallLengthStuds = wallLengthStuds,
		goalStuds = Config.WALL_GOAL_STUDS,
		topContributors = top,
	})
end

-- ============================================================================
-- 벽돌 줍기 (BrickSpawner를 밟으면 벽돌을 "소지" 상태로 바꾼다)
-- ============================================================================

local function onBrickSpawnerTouched(hit)
	if not roundActive then
		return
	end
	local character = hit.Parent
	local player = Players:GetPlayerFromCharacter(character)
	if not player then
		return
	end
	if playerHoldingBrick[player.UserId] then
		return -- 이미 벽돌을 들고 있으면 다시 줍지 않음
	end

	playerHoldingBrick[player.UserId] = true

	-- 쿨다운: 같은 플레이어가 연속으로 밟아도 중복 지급되지 않게 함
	task.delay(Config.BRICK_PICKUP_COOLDOWN_SECONDS, function()
		-- (실제 게임에서는 여기서 캐릭터 손에 벽돌 모델을 Weld하는 연출을 추가한다.
		--  이 스크립트는 메커닉 로직만 다루고 시각 연출은 다루지 않는다.)
	end)
end

-- ============================================================================
-- 성벽에 벽돌 놓기 (WallEnd에 닿으면 벽돌을 소비하고 성벽을 늘린다)
-- ============================================================================

local function endRound()
	roundActive = false

	local ranking = {}
	for _, player in ipairs(Players:GetPlayers()) do
		table.insert(ranking, { player = player, count = contributionByUserId[player.UserId] or 0 })
	end
	table.sort(ranking, function(a, b)
		return a.count > b.count
	end)

	local rewardResults = {}
	for rank = 1, math.min(Config.REWARD_TOP_N, #ranking) do
		local entry = ranking[rank]
		local coinReward = Config.REWARD_COINS_BY_RANK[rank] or 0
		local leaderstats = entry.player:FindFirstChild(Config.PART_NAMES.LEADERSTATS_FOLDER)
		if leaderstats then
			local coins = leaderstats:FindFirstChild("코인")
			if coins then
				coins.Value += coinReward
			end
		end
		table.insert(rewardResults, { name = entry.player.Name, rank = rank, coins = coinReward })
	end

	Remotes.RoundEnded:FireAllClients({ rewards = rewardResults, finalWallLengthStuds = wallLengthStuds })

	task.delay(Config.ROUND_COOLDOWN_SECONDS, function()
		wallLengthStuds = 0
		for userId in pairs(contributionByUserId) do
			contributionByUserId[userId] = 0
		end
		roundActive = true
		broadcastProgress()
	end)
end

local function onWallEndTouched(hit)
	if not roundActive then
		return
	end
	local character = hit.Parent
	local player = Players:GetPlayerFromCharacter(character)
	if not player then
		return
	end
	if not playerHoldingBrick[player.UserId] then
		return -- 벽돌이 없으면 성벽을 늘릴 수 없음
	end

	-- 벽돌 소비, 성벽 연장
	playerHoldingBrick[player.UserId] = false
	wallLengthStuds += Config.BRICK_LENGTH_STUDS
	contributionByUserId[player.UserId] = (contributionByUserId[player.UserId] or 0) + 1

	local leaderstats = player:FindFirstChild(Config.PART_NAMES.LEADERSTATS_FOLDER)
	if leaderstats then
		local bricks = leaderstats:FindFirstChild("쌓은 벽돌")
		if bricks then
			bricks.Value += 1
		end
	end

	-- WallEnd 파트를 뒤로 밀어 "성벽이 길어지는" 시각 효과
	local wallEnd = Workspace:FindFirstChild(Config.PART_NAMES.WALL_END)
	if wallEnd and wallEnd:IsA("BasePart") then
		wallEnd.Position += wallEnd.CFrame.LookVector * Config.BRICK_LENGTH_STUDS
	end

	broadcastProgress()

	if wallLengthStuds >= Config.WALL_GOAL_STUDS then
		endRound()
	end
end

-- ============================================================================
-- 연결
-- ============================================================================

local brickSpawner = Workspace:WaitForChild(Config.PART_NAMES.BRICK_SPAWNER)
local wallEnd = Workspace:WaitForChild(Config.PART_NAMES.WALL_END)

brickSpawner.Touched:Connect(onBrickSpawnerTouched)
wallEnd.Touched:Connect(onWallEndTouched)

broadcastProgress()
