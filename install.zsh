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

link_sources=()
link_targets=()

plan_link() {
  link_sources+=("$PWD/$1")
  link_targets+=("$2")
}

link_matches() {
  [[ -L $2 && ${2:A} == ${1:A} ]]
}

home_files=(zshrc zsh irbrc alias vimrc gitconfig gitignore_global gemrc tmux.conf tmux tigrc exports ackrc vale.ini codespellrc)
for file in "${home_files[@]}"; do
  plan_link "$file" "$HOME/.$file"
done

config_files=(nvim topgrade.toml starship.toml ghostty)
for file in "${config_files[@]}"; do
  plan_link "$file" "$config_dir/$file"
done

plan_link git-edit "$HOME/.local/bin/git-edit"
plan_link agentsview/desktop.env "$HOME/.agentsview/desktop.env"

install_dirs=("$config_dir" "$HOME/.local/bin" "$HOME/.agentsview")
conflicts=no
for directory in "$HOME/.local" "${install_dirs[@]}"; do
  if [[ ( -e $directory || -L $directory ) && ! -d $directory ]]; then
    print -ru2 -- "Refusing to replace $directory"
    conflicts=yes
  fi
done

for (( i = 1; i <= ${#link_targets}; ++i )); do
  source_path=${link_sources[i]}
  target_path=${link_targets[i]}
  if [[ -e $target_path || -L $target_path ]] && ! link_matches "$source_path" "$target_path"; then
    print -ru2 -- "Refusing to replace $target_path"
    conflicts=yes
  fi
done
[[ $conflicts == no ]] || exit 1

run_step mkdir -p "${install_dirs[@]}"

for (( i = 1; i <= ${#link_targets}; ++i )); do
  source_path=${link_sources[i]}
  target_path=${link_targets[i]}
  if link_matches "$source_path" "$target_path"; then
    continue
  fi
  if [[ -e $target_path || -L $target_path ]]; then
    print -ru2 -- "Refusing to replace $target_path"
    exit 1
  fi
  run_step ln -sh "$source_path" "$target_path"
done

run_step git submodule update --init tmux/plugins/tpm
run_step "$HOME/.tmux/plugins/tpm/bin/install_plugins"
