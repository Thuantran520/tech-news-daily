from fetch_news import fetch_youtube_transcript
url = "https://www.youtube.com/watch?v=PVAstrvWPkQ"
print("URL:", url)
res = fetch_youtube_transcript(url)
print("Result length:", len(res) if res else "None")
