const fs = require('fs');
const data = JSON.parse(fs.readFileSync('data/news.json', 'utf-8'));
const articleData = data.items[0]; // test with the first item

let contentText = articleData.content || '';
let lang = 'vi';

let ratingHtml = `<button onclick="window.openUnifiedFeedback('${articleData.heuristic_algo}', '${articleData.id}', ${contentText && lang === 'vi'})" style="..."></button>`;

console.log(ratingHtml);

try {
  let length = contentText.length;
  console.log("length:", length);
} catch(e) {
  console.error("Crash!", e);
}
