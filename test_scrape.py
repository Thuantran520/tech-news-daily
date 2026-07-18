import urllib.request
import trafilatura
from fetch_news import translate_text, clean_content_text
url = "https://www.security.nl/posting/945379/Microsoft+meldt+alsnog+actief+misbruik+van+kritiek+SharePoint-lek?channel=rss"
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
try:
    with urllib.request.urlopen(req) as response:
        html = response.read().decode('utf-8')
        extracted = trafilatura.extract(html, output_format="xml")
        print("Extracted length:", len(extracted) if extracted else 0)
        if extracted:
            print(extracted[:200])
except Exception as e:
    print("Error:", e)
