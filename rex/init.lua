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

    local home = os.getenv("HOME")
    local config = os.getenv("XDG_CONFIG_HOME") or (home .. "/.config")
    local script = config .. "/rex/status-bar.py"
    local file = assert(io.open(script), "Link rex/status-bar.py into your Rex config directory first")
    file:close()

    local process = anchor:process{} or {}
    local child = process.child
    local tty = ""
    if child and child.pid then
      local result = rex.exec({ "/bin/ps", "-p", tostring(child.pid), "-o", "tty=" })
      local suffix = result and result.stdout:match("s(%d+)")
      if suffix then tty = "/dev/ttys" .. suffix end
    end
    local directory = (process.foreground or {}).cwd or (child or {}).cwd or home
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
