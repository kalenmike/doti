#!/bin/bash
# Use this for manual testing if needed
# doti -c ./manual_testing/test_config.yaml
# Cleanup rm -r ./test

# Get the directory where the script is located
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TEST_DIR="$BASE_DIR/manual_testing"
REPO_DIR="$TEST_DIR/repo"
HOME_DIR="$TEST_DIR/home"

echo "Creating test structure in $TEST_DIR..."

# Create Repo Folders and Files
mkdir -p "$REPO_DIR/config/nvim"
mkdir -p "$REPO_DIR/config/i3"
mkdir -p "$REPO_DIR/config/rofi"

echo "repo/config/nvim/init.lua" >"$REPO_DIR/config/nvim/init.lua"
echo "repo/config/i3/config" >"$REPO_DIR/config/i3/config"
echo "repo/config/rofi/config.rasi" >"$REPO_DIR/config/rofi/config.rasi"
echo "repo/zshrc" >"$REPO_DIR/zshrc"
echo "repo/gitconfig" >"$REPO_DIR/gitconfig"
echo "repo/vimrc" >"$REPO_DIR/vimrc"

# Create Home Folders and Standard Files
mkdir -p "$HOME_DIR/.config/nvim"
mkdir -p "$HOME_DIR/.config/kitty"

echo "home/.config/nvim/init.lua" >"$HOME_DIR/.config/nvim/init.lua"
echo "home/.config/kitty/kitty.conf" >"$HOME_DIR/.config/kitty/kitty.conf"
echo "home/.zshrc" >"$HOME_DIR/.zshrc"
echo "home/.xinitrc" >"$HOME_DIR/.xinitrc"

# 3. Create Symlinks
ln -s $REPO_DIR/config/rofi $HOME_DIR/.config/rofi
ln -s $REPO_DIR/vimrc $HOME_DIR/.vimrc

echo -e "dotfiles: '$TEST_DIR/repo'\nhome: '$TEST_DIR/home'" >$TEST_DIR/test_config.yaml

echo "Structure created successfully!"
