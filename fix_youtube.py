import re

with open("fetch_news.py", "r", encoding="utf-8") as f:
    content = f.read()

# I will use a very simple regex to find the functions and replace them.
# Or better yet, just replace the body of extract_youtube_transcript and let the others stay as is or whatever.
# The previous replace corrupted the file again. Let's do `git checkout fetch_news.py` to restore, then patch carefully.
