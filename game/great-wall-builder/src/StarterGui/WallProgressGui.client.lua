--[[
	WallProgressGui.client.lua

	서버가 보내는 진행도·라운드 종료 이벤트를 받아 간단한 진행바/순위 UI를 그린다.
	피라미드 게임의 "건설 진행도 바" UI와 같은 역할.
]]

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Remotes = require(ReplicatedStorage:WaitForChild("RemoteEvents"))

local player = Players.LocalPlayer
local playerGui = player:WaitForChild("PlayerGui")

-- ============================================================================
-- UI 생성
-- ============================================================================

local screenGui = Instance.new("ScreenGui")
screenGui.Name = "WallProgressGui"
screenGui.ResetOnSpawn = false
screenGui.Parent = playerGui

local frame = Instance.new("Frame")
frame.Size = UDim2.new(0, 320, 0, 110)
frame.Position = UDim2.new(0.5, -160, 0, 20)
frame.BackgroundColor3 = Color3.fromRGB(20, 20, 28)
frame.BackgroundTransparency = 0.15
frame.Parent = screenGui

local corner = Instance.new("UICorner")
corner.CornerRadius = UDim.new(0, 8)
corner.Parent = frame

local title = Instance.new("TextLabel")
title.Size = UDim2.new(1, -16, 0, 22)
title.Position = UDim2.new(0, 8, 0, 6)
title.BackgroundTransparency = 1
title.Text = "만리장성 진행도"
title.TextColor3 = Color3.fromRGB(255, 255, 255)
title.Font = Enum.Font.GothamBold
title.TextSize = 16
title.TextXAlignment = Enum.TextXAlignment.Left
title.Parent = frame

local barBackground = Instance.new("Frame")
barBackground.Size = UDim2.new(1, -16, 0, 14)
barBackground.Position = UDim2.new(0, 8, 0, 32)
barBackground.BackgroundColor3 = Color3.fromRGB(50, 50, 60)
barBackground.Parent = frame

local barCorner = Instance.new("UICorner")
barCorner.CornerRadius = UDim.new(0, 6)
barCorner.Parent = barBackground

local barFill = Instance.new("Frame")
barFill.Size = UDim2.new(0, 0, 1, 0)
barFill.BackgroundColor3 = Color3.fromRGB(90, 160, 90)
barFill.Parent = barBackground

local barFillCorner = Instance.new("UICorner")
barFillCorner.CornerRadius = UDim.new(0, 6)
barFillCorner.Parent = barFill

local progressLabel = Instance.new("TextLabel")
progressLabel.Size = UDim2.new(1, -16, 0, 16)
progressLabel.Position = UDim2.new(0, 8, 0, 50)
progressLabel.BackgroundTransparency = 1
progressLabel.Text = "0 / 0 studs"
progressLabel.TextColor3 = Color3.fromRGB(220, 220, 220)
progressLabel.Font = Enum.Font.Gotham
progressLabel.TextSize = 12
progressLabel.TextXAlignment = Enum.TextXAlignment.Left
progressLabel.Parent = frame

local rankingLabel = Instance.new("TextLabel")
rankingLabel.Size = UDim2.new(1, -16, 0, 40)
rankingLabel.Position = UDim2.new(0, 8, 0, 68)
rankingLabel.BackgroundTransparency = 1
rankingLabel.Text = ""
rankingLabel.TextColor3 = Color3.fromRGB(200, 200, 200)
rankingLabel.Font = Enum.Font.Gotham
rankingLabel.TextSize = 11
rankingLabel.TextXAlignment = Enum.TextXAlignment.Left
rankingLabel.TextYAlignment = Enum.TextYAlignment.Top
rankingLabel.TextWrapped = true
rankingLabel.Parent = frame

-- ============================================================================
-- 이벤트 처리
-- ============================================================================

Remotes.WallProgressUpdated.OnClientEvent:Connect(function(data)
	local ratio = 0
	if data.goalStuds > 0 then
		ratio = math.clamp(data.wallLengthStuds / data.goalStuds, 0, 1)
	end
	barFill.Size = UDim2.new(ratio, 0, 1, 0)
	progressLabel.Text = string.format("%d / %d studs", data.wallLengthStuds, data.goalStuds)

	local lines = {}
	for i, entry in ipairs(data.topContributors) do
		table.insert(lines, string.format("%d. %s — 벽돌 %d개", i, entry.name, entry.count))
	end
	rankingLabel.Text = table.concat(lines, "\n")
end)

Remotes.RoundEnded.OnClientEvent:Connect(function(data)
	local lines = { string.format("라운드 종료! 최종 길이 %d studs", data.finalWallLengthStuds) }
	for _, reward in ipairs(data.rewards) do
		table.insert(lines, string.format("%d등 %s — 코인 +%d", reward.rank, reward.name, reward.coins))
	end
	rankingLabel.Text = table.concat(lines, "\n")
end)
