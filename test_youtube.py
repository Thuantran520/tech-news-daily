from youtube_transcript_api import YouTubeTranscriptApi
video_id = 'jNQXAC9IVRw'
try:
    transcript_list = YouTubeTranscriptApi().list(video_id)
    print("Available:", [t.language_code for t in transcript_list])
    transcript = transcript_list.find_transcript(['en'])
    print("Found en!")
    texts = transcript.fetch()
    print(texts[0])
except Exception as e:
    print(e)
