-- Optional read-only observer. Install only in the isolated 8.60 lab.
local scout = tonumber(os.getenv("ASTRA_LAB_SANTIAGO_SCOUT_GUID") or "")
if not scout or scout < 1 or scout % 1 ~= 0 then return end

local action = TalkAction("!qajournal")
function action.onSay(player, _, tag)
  if player:getGuid() ~= scout or player:getName() ~= "Rook Tutorial Scout" then return false end
  if #tag ~= 34 or not tag:match("^%x+_[1-6]$") then return false end
  local tutorial = player:questKV("the-beginning")
  local value = tutorial:scoped("santiago"):get("journal")
  if value == nil then value = 0 end
  if type(value) ~= "number" or value % 1 ~= 0 or value < 0 or value > 11 then return false end
  local claimed = tutorial:scoped("chests"):get("50080") and 1 or 0
  player:sendTextMessage(MESSAGE_EVENT_ADVANCE, string.format("ASTRA_SANTIAGO_V1 %s %d %d %d", tag, value, claimed, player:getItemCount(3562)))
  return false
end
action:separator(" ")
action:register()
