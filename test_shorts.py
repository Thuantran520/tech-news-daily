import requests

def is_short(video_id):
    url = f"https://www.youtube.com/shorts/{video_id}"
    try:
        r = requests.head(url, allow_redirects=False, timeout=5)
        # If it returns 200, it's a short. If 303, it redirects to /watch
        print(f"{video_id}: {r.status_code} {r.headers.get('Location')}")
    except Exception as e:
        print(e)

# Regular video
is_short('jNQXAC9IVRw') # Me at the zoo
# Short
is_short('k2qgadSvNyU') # random short
