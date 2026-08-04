import requests
from bs4 import BeautifulSoup

url = "https://cvefeed.io/vuln/detail/CVE-2024-21412"
req_headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept-Language": "vi,en-US;q=0.9,en;q=0.8"
}
resp = requests.get(url, headers=req_headers, timeout=15)
soup = BeautifulSoup(resp.text, "html.parser")
print(soup.title.text if soup.title else "No title")
desc_tag = soup.find('meta', attrs={'name': 'description'})
print("Meta Desc:", desc_tag['content'] if desc_tag else "No meta desc")

print("---")
# Just dump some text to see if it's SSR or SPA
print(soup.get_text()[:500])
