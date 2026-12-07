-- Match the terminal escape sequences used in Ghostty.
local function send_bytes(data)
  return function()
    local result = rex.block.call("com.superlogical.terminal", "write", { data = data })
    return result ~= nil
  end
end

rex.bind("shift+enter", send_bytes("\27\13"))
for _, key in ipairs({ "f", "b", "d" }) do
  rex.bind("alt+" .. key, send_bytes("\27" .. key))
end
