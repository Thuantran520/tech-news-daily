const fs = require('fs');
const { JSDOM } = require('jsdom');

const html = fs.readFileSync('article.html', 'utf-8');
const articleJs = fs.readFileSync('js/article.js', 'utf-8');
const utilsJs = fs.readFileSync('js/utils.js', 'utf-8');

const dom = new JSDOM(html, {
  url: "http://localhost/article.html?id=00488802b81b0efb", 
  runScripts: "dangerously"
});

// Mock fetch
dom.window.fetch = async (url) => {
  if (url.includes('data/news.json')) {
    const data = fs.readFileSync('data/news.json', 'utf-8');
    return { json: async () => JSON.parse(data) };
  }
  throw new Error("404");
};

const scriptUtils = dom.window.document.createElement('script');
scriptUtils.textContent = utilsJs;
dom.window.document.body.appendChild(scriptUtils);

const scriptEl = dom.window.document.createElement('script');
scriptEl.textContent = articleJs;
dom.window.document.body.appendChild(scriptEl);

dom.window.addEventListener('load', () => {
    setTimeout(() => {
        const err = dom.window.document.getElementById('state-error').innerHTML;
        console.log("Error state:", err);
    }, 1000);
});
