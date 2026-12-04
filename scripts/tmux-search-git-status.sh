#!/bin/sh
# Search pane history for the paths listed by git status.
pane=$1
cd "$2" || exit 1
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || exit 0

pattern=$(git status --porcelain=v1 -z | /usr/bin/perl -0ne '
  chomp;
  my $status = substr($_, 0, 2);
  my $path = substr($_, 3);
  # A rename or copy includes a second, NUL-delimited source path.
  my @paths = ($path);
  if ($status =~ /[RC]/) {
    my $source = <STDIN>;
    if (defined $source) {
      chomp $source;
      push @paths, $source;
    }
  }
  for my $name (@paths) {
    $name =~ s/([][.\\*^$()+?{|}])/\\$1/g;
    push @patterns, $name;
  }
  END { print join "|", @patterns }
')

if [ -z "$pattern" ]; then
  tmux display-message 'No changed files'
else
  tmux copy-mode -t "$pane" \; send-keys -t "$pane" -X search-backward -- "$pattern"
fi
