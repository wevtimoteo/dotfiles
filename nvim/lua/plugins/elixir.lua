return {
  {
    "nvim-treesitter/nvim-treesitter",
    opts = function(_, opts)
      vim.list_extend(opts.ensure_installed, {
        "elixir",
        "heex",
        "eex",
      })
    end,
  },
  {
    "neovim/nvim-lspconfig",
    opts = {
      setup = {
        elixirls = function(server, opts)
          -- Keep an existing Mason installation from overriding the Docker command.
          vim.lsp.config(server, opts)
          vim.lsp.enable(server)
          return true
        end,
      },
      servers = {
        elixirls = {
          mason = false,
          root_dir = function(bufnr, on_dir)
            local filename = vim.api.nvim_buf_get_name(bufnr)
            if filename ~= "" then
              -- As in nvim-lspconfig, prefer the umbrella root over the child app.
              local projects = vim.fs.find("mix.exs", { path = filename, upward = true, limit = 2 })
              on_dir(vim.fs.dirname(projects[#projects] or filename))
            end
          end,
          cmd = function(dispatchers, config)
            local root = config.root_dir
            local path = root:gsub('"', '""')
            local mount = ('type=bind,"source=%s","target=%s"'):format(path, path)
            if not vim.uv.fs_stat(root .. "/mix.exs") then
              mount = mount .. ",readonly"
            end
            return vim.lsp.rpc.start({
              "docker",
              "run",
              "--rm",
              "--interactive",
              "--pull=never",
              "--mount",
              mount,
              "--workdir",
              root,
              vim.env.ELIXIR_LS_IMAGE or "dotfiles-elixir-ls:0.31.1",
            }, dispatchers)
          end,
          before_init = function(params)
            -- The server cannot monitor a macOS PID in the container.
            params.processId = vim.NIL
          end,
          settings = { elixirLS = { fetchDeps = false } },
        },
      },
    },
  },
}
