#!/bin/bash
echo "1. Đang đồng bộ dữ liệu mới nhất từ GitHub về máy..."
git stash
git pull --rebase
git stash pop || true

echo "2. Đang cào các video YouTube..."
python3 backend/fetch_news.py --youtube-only

echo "3. Đang đẩy dữ liệu YouTube lên GitHub..."
git add data/news.db data/news.json data/stats.json
git commit -m "🤖 Đồng bộ dữ liệu YouTube từ máy cá nhân"
git push

echo "🎉 HOÀN TẤT!"
