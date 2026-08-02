#!/bin/bash
echo "Installing Rust..."
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
source "$HOME/.cargo/env"
echo "Building project..."
cd news_renderer
cargo run
echo "Build complete."
