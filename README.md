# Dotfiles for macOS

```
                    _   _                 _                   _       _    __ _ _
                   | | (_)               | |                 | |     | |  / _(_) |
__      _______   _| |_ _ _ __ ___   ___ | |_ ___  ___     __| | ___ | |_| |_ _| | ___  ___
\ \ /\ / / _ \ \ / / __| | '_ ` _ \ / _ \| __/ _ \/ _ \   / _` |/ _ \| __|  _| | |/ _ \/ __|
 \ V  V /  __/\ V /| |_| | | | | | | (_) | ||  __/ (_) | | (_| | (_) | |_| | | | |  __/\__ \
  \_/\_/ \___| \_/  \__|_|_| |_| |_|\___/ \__\___|\___/   \__,_|\___/ \__|_| |_|_|\___||___/

```

Personal macOS configuration optimized for development workflow efficiency and terminal-based productivity.

Also check the [Linux version](https://github.com/wevtimoteo/dotfiles/tree/linux).

## Philosophy

This setup prioritizes:
- **Terminal-first workflow** - Minimal GUI dependencies, maximum keyboard efficiency
- **Security by default** - GPG commit signing, proper credential handling
- **Reproducibility** - Easy setup across machines with automated installation
- **Modern tooling** - Rust-based alternatives (ripgrep, fd, eza) for better performance

## Core Tools

### Editor & Terminal
- [neovim](https://neovim.io/) - Modern Vim with LSP, configured with [LazyVim](https://www.lazyvim.org/)
- [Ghostty](https://ghostty.org/) - GPU-accelerated terminal emulator
- [tmux](https://github.com/tmux/tmux) - Terminal multiplexer for session management
- [starship](https://starship.rs/) - Fast, customizable shell prompt

### Development
- [gh](https://github.com/cli/cli) - GitHub CLI for PR/issue management
- [tig](https://jonas.github.io/tig/) - Text-mode interface for git with visual diffs
- [direnv](https://direnv.net/) - Automatic environment variable loading per project

### File Navigation & Search
- [ripgrep](https://github.com/BurntSushi/ripgrep) - Fast recursive grep
- [fd](https://github.com/sharkdp/fd) - Modern alternative to `find`
- [fzf](https://github.com/junegunn/fzf) - Fuzzy finder for files and command history
- [yazi](https://yazi-rs.github.io/) - Terminal file manager
- [eza](https://github.com/eza-community/eza) - Modern replacement for `ls`
- [bat](https://github.com/sharkdp/bat) - Syntax-highlighted `cat` clone

### Writing & Code Quality
- [codespell](https://github.com/codespell-project/codespell) - Spell checker for code
- [vale](https://vale.sh/) - Prose linter with style enforcement
- [gitleaks](https://github.com/gitleaks/gitleaks) - Secret scanner (aliased to docker image)

### System Maintenance
- [topgrade](https://github.com/topgrade-rs/topgrade) - Unified update tool for all package managers
- [overmind](https://github.com/DarthSim/overmind) - Process manager for Procfile-based apps

## Setup

### Initial Installation

```bash
# Clone the repository
git clone --branch macos https://github.com/wevtimoteo/dotfiles.git
cd dotfiles

# Preview what will be symlinked (dry run)
./install.zsh --simulate

# Install packages via Homebrew
brew bundle

# Create symlinks and install tmux plugins
./install.zsh
```

The installer keeps symlinks that already point to this checkout. If it finds a conflicting file, directory or symlink, including during a dry run, it reports the path before making any changes. Move the conflicting item somewhere safe before rerunning the installer.

### Post-Installation Configuration

Open a new shell to load the shell configuration.

#### 1. Git Configuration

Create `~/.gitconfig.local` with your personal information:

```ini
[user]
  name = Your Name
  email = your.email@example.com
  signingkey = YOUR_GPG_KEY_ID
```

#### 2. Codespell Ignore Words

Create `~/.config/codespell/ignore-words.txt`:

```txt
SourceLevel
Dotfiles
```

#### 3. Vale Styles

Sync Vale writing styles:

```bash
vale sync
```

#### 4. Environment Variables

For project-specific or sensitive environment variables, create `~/.custom_exports` (automatically sourced by zshrc):

```bash
# Example: API keys, tokens, etc.
export GROQ_API_KEY="your-key-here"
export OPENAI_API_KEY="your-key-here"
```

## Maintenance

### Update All Tools

Use [topgrade](https://github.com/topgrade-rs/topgrade) to update everything at once:

```bash
# Dry run to see what would be updated
topgrade -n

# Actually run updates
topgrade
```

This will update:
- Homebrew packages and casks
- npm global packages
- Neovim plugins
- asdf plugins
- System software

### Update Specific Components

```bash
# Update Homebrew packages only
brew update && brew upgrade

# Update Neovim plugins
nvim --headless "+Lazy! sync" +qa
```

## Key Features

### Git Workflow Enhancements
- **GPG Commit Signing** - Automatically sign commits (configured in gitconfig)
- **Custom Aliases** - Shortcuts like `git update` (fetch + rebase), `git changes` (show modified files)
- **Smart Diffs** - Uses [git-split-diffs](https://github.com/banga/git-split-diffs) for improved readability
- **Auto-rebase** - Automatically rebase on pull instead of merge

### Shell Configuration
- **Zsh** with [antidote](https://getantidote.github.io/) plugin manager
- **Starship prompt** - Fast, informative prompt with git status
- **Smart history** - Ignore duplicates and commands starting with space
- **Directory shortcuts** - Auto-cd to `~/Sites`, `~/Apps` without typing `cd`

### Neovim Setup
- Based on [LazyVim](https://www.lazyvim.org/) starter configuration
- AI assistance with [Avante.nvim](https://github.com/yetone/avante.nvim)
- LSP configured for multiple languages
- Telescope for fuzzy finding
- Which-key for keybinding discovery

#### ElixirLS in Docker

Build the language-server image once from the dotfiles checkout:

```sh
docker build -t dotfiles-elixir-ls:0.31.1 nvim/elixir-ls
```

With Docker running, open an Elixir file in Neovim and check `:LspInfo`. Neovim uses the detected Mix root, including umbrella roots, or the file's directory for standalone scripts. Standalone directories are mounted read-only. For Mix projects, ElixirLS can write its build cache and uses dependencies already available from the checkout. Prepare missing dependencies through your usual project workflow.

The default image uses Elixir 1.20.4 and OTP 29. For another toolchain, launch Neovim with `ELIXIR_LS_IMAGE` set to a local image that starts ElixirLS over standard input and output.

### Rex on macOS

1. In **Settings → Themes → Import Theme**, import [Purple Frappe](rex/Purple%20Frappe). In **Settings → Interface**, select **Dark** to keep it active in both macOS appearance modes. The palette uses [Catppuccin Frappé](https://catppuccin.com/palette/) with the overrides from [Ghostty](ghostty/config).
2. In **Settings → Terminal**, choose **JuliaMono**, set the size to **13.5 pt** and line height adjustment to **10%**, and select a **Block** cursor with blink speed **Off**. Set **Option key** to **Right sends Alt**. In **Advanced Font Settings**, enable font smoothing and add **Symbols Nerd Font Mono** as a fallback.
3. In **Settings → Interface → Customize panes**, set horizontal padding to **6 pt** and vertical padding to **4 pt**.
4. Put [init.lua](rex/init.lua) in `${XDG_CONFIG_HOME:-$HOME/.config}/rex/`, or merge it into an existing `init.lua`. Run `rex config reload` from a Rex terminal to load the shortcuts. [Rex configuration reference](https://www.superlogical.com/rex/docs/customize/config)

From this checkout, link the status bar into the same configuration directory. Keep it symlinked so it can find the existing Spotify and latency scripts.

```sh
ln -s "$PWD/rex/status-bar.py" "${XDG_CONFIG_HOME:-$HOME/.config}/rex/status-bar.py"
```

Press **Ctrl+Shift+B** in a local Rex terminal to toggle the compact Powerline. The status text sits on one line beside a 50 × 50 px Spotify cover. It includes image icons for directory, session, time, battery, CPU, load and latency as space allows, plus the window list for an attached client on the default tmux socket.

The tmux status bar is off by default. Run `tmux set status on` inside a tmux session to show it there.

Link [tmux-footer.py](rex/tmux-footer.py) into the Rex configuration directory and reload the config to use a three-row footer in the Rex pane hosting tmux. This mode requires one attached client in the tmux session, RGB colour and tmux graphics passthrough. **Ctrl+Shift+B** opens the footer when available and opens a dedicated Rex pane from other terminals. Toggling the footer off restores the session’s previous status settings.

## Keybindings

These are the bindings configured in this repository. Keys separated by **then** are pressed in sequence. Uppercase letters require Shift.

### tmux

Press **Ctrl+a**, then a key below. See [tmux.conf](tmux.conf) for the configuration.

| Key after Ctrl+a | Action |
| --- | --- |
| F | Show tmux-fingers hints for visible paths, URLs, hashes and IDs. Type a hint to copy it. |
| Ctrl+\ | Open tmux-menus. |
| \|, - | Split left/right or top/bottom in the current directory. |
| h, j, k, l | Select the pane to the left, below, above or to the right. Ctrl+h/j/k/l also work. |
| H, J, K, L | Resize the pane left, down, up or right. |
| Ctrl+s | Toggle sending input to all panes in the current window. |
| / | Prompt for a regular expression and search backwards in pane history. |
| Ctrl+f, Ctrl+u, Ctrl+d | Search backwards for file paths, URLs or numbers. |
| Alt+h, Alt+i | Search backwards for hashes or IP addresses. |
| Ctrl+g | Search backwards for paths from the current repository's Git status. |
| r | Reload the tmux configuration. |
| Ctrl+a | Send the prefix through to the application or nested tmux session. |

In Vi copy mode, **v** starts a selection, **y** copies the selection or current search match and stays in copy mode, and **Enter** exits. **n** and **N** repeat a search in the same or opposite direction.

Other bundled plugin bindings use the same prefix. **c** opens a window in the current directory. **%** and **"** split left/right or top/bottom. <kbd>\</kbd> and **_** split across the full width or height of the window. **<** and **>** move the window in the list. **y** copies the current pane line and **Y** copies its working directory. In copy mode, **Y** copies and pastes the selection, **Alt+y** also sends it to the system clipboard, and **!** copies without newlines.

On a fresh install, complete the tmux-fingers binary setup when its wizard appears, then reload tmux. [tmux-fingers installation](https://github.com/Morantron/tmux-fingers#installation)

### Ghostty, Rex and Zsh

| Context | Shortcut | Action |
| --- | --- | --- |
| Ghostty and Rex | Shift+Enter | Send a distinct modified Enter to terminal apps. |
| Ghostty and Rex | Left Option+f, Left Option+b | Send Meta+f or Meta+b for word movement. |
| Ghostty, Rex and Zsh | Left Option+d | Send Meta+d. In Zsh, type a character afterwards to delete through its next occurrence. |
| Zsh | Ctrl+r | Search shell history backwards. |

See [Ghostty](ghostty/config), [Rex](rex/init.lua) and [Zsh](zshrc) for the bindings.

### Neovim and Vim

| Context | Shortcut | Action |
| --- | --- | --- |
| Neovim normal mode | Leader+e | Open netrw. |
| Neovim normal mode | Ctrl+j, Ctrl+k | Move five lines down or up. |
| Neovim normal mode | Tab, Shift+Tab | Switch to the next or previous tab page. |
| Neovim normal mode | Leader+tc, Leader+z | Close the tab or toggle the current split's maximised size. |
| Neovim normal mode | <kbd>;</kbd>, Leader+h | Open the command line or convert old Ruby hash syntax with confirmation. |
| Neovim normal mode | Up, Down | Increment or decrement the number under the cursor. |
| Neovim command line | Ctrl+e | Insert the current file's directory. |
| Neovim normal and insert mode | Left, Right | Disabled. Up and Down are also disabled in insert mode. |
| Telescope and fzf-lua file pickers | Ctrl+t | Open the selected file in a new tab. |
| Neovim search and replace | Leader+sr | Open Grug Far to replace text across files. |
| Neotest | Leader+tn, Leader+tt, Leader+tf | Run the nearest test, the last test or the whole file. |
| Neotest | Leader+ts, Leader+te, Leader+tE | Toggle the summary, open test output or toggle the output panel. |
| Blink completion | Tab or Alt+1, Alt+2, Alt+3 | Accept the current item, the second item or the third item respectively. |
| Blink completion | Ctrl+h, Ctrl+l | Jump backwards or forwards through snippet fields. |
| Blink completion | Ctrl+Space, Ctrl+r | Show snippets or show completion candidates. |
| Vim | j, k | Move between display lines. |
| Vim | /, Leader+Space | Start a very-magic search or clear the search highlight. |
| Vim | F1 | Toggle fullscreen where the Vim build supports it. |
| Vim | Leader+q, Leader+l, <kbd>;</kbd> | Format a paragraph, toggle whitespace markers or open the command line. |

Sources: [Neovim mappings](nvim/lua/config/keymaps.lua), [pickers](nvim/lua/plugins/finder.lua), [tests](nvim/lua/plugins/testing.lua), [completion](nvim/lua/plugins/cmp.lua) and [Vim](vimrc).

### Tig

These groups cover the bindings in [tigrc](tigrc). Press **h** inside Tig to inspect the effective bindings for each view.

| Context | Keys and actions |
| --- | --- |
| Views | **m** main, **d** diff, **l** log, **t** tree, **f** file, **b** blame, **r** refs, **p** pager, **h** help, **s/S** status, **c** stage, **y** stash, **g** grep. |
| View controls | **Enter** open entry, **<** back, **Down/Ctrl+n/J** next, **Up/Ctrl+p/K** previous, **,** parent, **Tab** next view, **R/F5** refresh, **O** maximise, **q** close view, **Q/Ctrl+c** quit. |
| Cursor | **j/k** down/up, **Ctrl+d/Ctrl+u** half-page down/up, **Page Down/Space** page down, **Page Up/-** page up, **Home/End** first/last line. |
| Scrolling | **\|** first column, **Left/Right** horizontal scroll, **Insert/Ctrl+y** line up, **Delete/Ctrl+e** line down, **ScrollBack/ScrollFwd** page scroll. |
| Search | **/** search forwards, **?** backwards, **n/N** next/previous. In search view, **Down/Ctrl+n/Ctrl+j** go to the next result, **Up/Ctrl+p/Ctrl+k** go to the previous result, and **Ctrl+c** closes the view. |
| Main | **C** cherry-pick, **G** toggle the revision graph, **F** toggle refs. |
| Status | **C** commit, **u** stage or unstage, **!** revert, **M** open the merge tool. |
| Stage and diff | **@** next hunk, **[ / ]** decrease/increase context. In stage view, **u** stage or unstage a hunk, **1** stage or unstage a line, **!** revert a hunk, <kbd>\</kbd> split a hunk. |
| Stash and refs | In stash view, **A** apply, **P** pop, **!** drop. In refs view, **C** check out a branch, **!** delete it. |
| Options | **o** options menu, **I/i** sort order/field, **#** line numbers, **D** dates, **A** authors, **~** line graphics, **F** file names, **W** whitespace, **X** commit ID, **$** title overflow, **%** file filter. |
| Other | **e** edit, **:** prompt, **Ctrl+l** redraw, **z** stop loading, **v** show version. |

## References & Inspiration

- [dynaum/dotfiles](https://github.com/dynaum/dotfiles)
- [DailyVim](http://dailyvim.tumblr.com)
- [BrunoGrasselli/vim_files](https://github.com/BrunoGrasselli/vim_files)
- [georgeguimaraes/nvim-config](https://github.com/georgeguimaraes/nvim-config)

## License

MIT License - see [LICENSE](LICENSE) file for details
