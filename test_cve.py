import cloudscraper
from bs4 import BeautifulSoup
import re

url = "https://cvefeed.io/vuln/detail/CVE-2026-58044"
scraper = cloudscraper.create_scraper(browser={'browser': 'chrome', 'platform': 'windows', 'mobile': False})
resp = scraper.get(url)
print(resp.status_code)
soup = BeautifulSoup(resp.text, 'html.parser')
solution_title = soup.find(lambda tag: tag.name == 'h6' and 'Solution' in tag.text)
if solution_title:
    card = solution_title.find_parent('div', class_='card')
    if card:
        body = card.find('div', class_='card-body')
        if body:
            print(body.prettify())
        else:
            print("No card body")
    else:
        print("No parent card")
else:
    print("No solution title")
