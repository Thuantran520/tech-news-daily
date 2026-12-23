@echo off
echo 1. Dang dong bo du lieu moi nhat tu GitHub ve may...
git stash
git pull --rebase
git stash pop

echo 2. Dang cao cac video YouTube...
python backend\fetch_news.py --youtube-only

echo 3. Dang day du lieu YouTube len GitHub...
git add data/news.db data/news.json data/stats.json
git commit -m "🤖 Dong bo du lieu YouTube tu may ca nhan"
git push

echo 🎉 HOAN TAT!
pause
