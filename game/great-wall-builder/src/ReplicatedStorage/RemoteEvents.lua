--[[
	RemoteEvents.lua
	클라이언트(UI)와 서버가 주고받는 RemoteEvent를 한 곳에서 만들고 돌려준다.
	서버 스크립트, 클라이언트 스크립트 양쪽에서 동일하게 require해서 쓴다.
]]

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local FOLDER_NAME = "GreatWallRemotes"

local function getOrCreateFolder()
	local folder = ReplicatedStorage:FindFirstChild(FOLDER_NAME)
	if not folder then
		folder = Instance.new("Folder")
		folder.Name = FOLDER_NAME
		folder.Parent = ReplicatedStorage
	end
	return folder
end

local function getOrCreateRemote(name)
	local folder = getOrCreateFolder()
	local remote = folder:FindFirstChild(name)
	if not remote then
		remote = Instance.new("RemoteEvent")
		remote.Name = name
		remote.Parent = folder
	end
	return remote
end

return {
	-- 서버 → 클라이언트: 성벽 진행도(studs, goal, 기여도 랭킹) 갱신
	WallProgressUpdated = getOrCreateRemote("WallProgressUpdated"),

	-- 서버 → 클라이언트: 라운드 종료 + 보상 결과 알림
	RoundEnded = getOrCreateRemote("RoundEnded"),
}
