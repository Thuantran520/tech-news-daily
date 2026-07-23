from newspaper import Article
import requests
html = "<html><body><h1>Test Title</h1><p>This is a test article body. It has multiple sentences. We need to make sure newspaper3k works nicely. It does NLP processing for summary.</p></body></html>"
article = Article('http://example.com')
article.set_html(html)
article.parse()
try:
    import nltk
    nltk.download('punkt', quiet=True)
    article.nlp()
    print("Summary:", article.summary)
    print("Text:", article.text)
except Exception as e:
    print("Error:", e)
