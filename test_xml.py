import urllib.request
import trafilatura
import xml.etree.ElementTree as ET
url = "https://www.security.nl/posting/945379/Microsoft+meldt+alsnog+actief+misbruik+van+kritiek+SharePoint-lek?channel=rss"
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
try:
    with urllib.request.urlopen(req) as response:
        html = response.read().decode('utf-8')
        extracted = trafilatura.extract(html, output_format="xml")
        root = ET.fromstring(extracted.strip())
        print("Parsed successfully!")
except Exception as e:
    print("Error:", e)
