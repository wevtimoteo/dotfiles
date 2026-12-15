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

local function status_script(name)
  local home = os.getenv("HOME")
  local config = os.getenv("XDG_CONFIG_HOME") or (home .. "/.config")
  local script = config .. "/rex/" .. name
  local file = io.open(script)
  if not file then return end
  file:close()
  return script
end

local function terminal_info(anchor)
  local process = anchor:process{} or {}
  local child = process.child or {}
  local tty = ""
  if child.pid then
    local result = rex.exec({ "/bin/ps", "-p", tostring(child.pid), "-o", "tty=" })
    local suffix = result and result.stdout:match("s(%d+)")
    if suffix then tty = "/dev/ttys" .. suffix end
  end
  return tty, (process.foreground or {}).cwd or child.cwd or os.getenv("HOME")
end

local function toggle_footer(anchor, tty)
  local script = status_script("tmux-footer.py")
  if not script or tty == "" then return false end
  local result = assert(rex.exec({ "/usr/bin/python3", script, "--toggle-state", tty }))
  assert(result.code == 0, result.stderr)
  local state = result.stdout:match("%S+")
  if state == "unavailable" then return false end
  if state == "stopping" then return true end
  assert(state == "start", "Could not determine the image footer state")

  local size = anchor:size{} or {}
  local width = size.cell_width_px or 0
  local height = size.cell_height_px or 0
  assert(rex.session.new_block{
    flavor = "com.superlogical.terminal.shell",
    label = "tmux image footer " .. anchor.id,
    options = {
      shell = "none",
      command = { "/usr/bin/python3", script, tty,
        tostring(width > 0 and width or 8), tostring(height > 0 and height or 18) },
    },
  })
  return true
end

rex.action{
  name = "toggle_image_status_bar",
  title = "Toggle image status bar",
  run = function(ctx)
    local anchor = assert(rex.block(ctx.block_id))
    local detail = assert(rex.session.describe_block{ block_id = anchor })
    local view = assert(rex.session.view{})
    local window
    for _, candidate in ipairs(view.windows) do
      if candidate.window_id == detail.block.window_id then window = candidate; break end
    end
    if not window then return end

    local label = "Image status bar"
    local tiled = window.layers[1]
    for _, block in ipairs(tiled.blocks) do
      if block.label == label then
        assert(rex.block(block.block_id)):close()
        return
      end
    end

    local tty, directory = terminal_info(anchor)
    if toggle_footer(anchor, tty) then return end

    local script = assert(status_script("status-bar.py"), "Link rex/status-bar.py into your Rex config directory first")
    local root = tiled.layout
    assert(rex.session.new_split{
      anchor_id = root.block_id or root.split.split_id,
      direction = "vertical",
      side = "after",
      ratio = 0.99,
      layout = {
        block = {
          flavor = "com.superlogical.terminal.shell",
          label = label,
          options = {
            shell = "none",
            command = { "/usr/bin/python3", script, tty, directory, view.label or "Rex",
              view.session_id, tiled.blocks[1].block_id },
          },
        },
      },
    })
  end,
}

rex.bind("ctrl+shift+b", "toggle_image_status_bar")
