#!/usr/bin/env zsh

set -e

if (( $# > 1 )) || [[ $# == 1 && $1 != --simulate ]]; then
  print -u2 'Usage: ./install.zsh [--simulate]'
  exit 2
fi

cd "${0:A:h}"
config_dir="$HOME/.config"

run_step() {
  if [[ $simulate == yes ]]; then
    printf '%q ' "$@"
    printf '\n'
  else
    "$@"
  fi
}

simulate=no
if [[ ${1:-} == --simulate ]]; then
  simulate=yes
fi

run_step mkdir -p "$config_dir" "$HOME/.local/bin" "$HOME/.agentsview"

home_files=(zshrc zsh irbrc alias vimrc gitconfig gitignore_global gemrc tmux.conf tmux tigrc exports ackrc vale.ini codespellrc)
for file in "${home_files[@]}"; do
  run_step ln -sfn "$PWD/$file" "$HOME/.$file"
done

config_files=(nvim topgrade.toml starship.toml ghostty)
for file in "${config_files[@]}"; do
  run_step ln -sfn "$PWD/$file" "$config_dir/$file"
done

run_step ln -sfn "$PWD/git-edit" "$HOME/.local/bin/git-edit"
run_step ln -sfn "$PWD/agentsview/desktop.env" "$HOME/.agentsview/desktop.env"

run_step git submodule update --init tmux/plugins/tpm
run_step "$HOME/.tmux/plugins/tpm/bin/install_plugins"
