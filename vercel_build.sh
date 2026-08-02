#!/bin/bash
echo "Installing Rust..."
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
source "$HOME/.cargo/env"
echo "Building project..."
cd news_renderer
cargo run
cd ..
# Copy necessary static assets so old paths and scripts still work
cp -r css js data article.html sources.html build/ 2>/dev/null || true
echo "Build complete."
