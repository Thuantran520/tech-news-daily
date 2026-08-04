const { JSDOM } = require('jsdom');
const dom = new JSDOM();
global.DOMParser = dom.window.DOMParser;

function formatArticleContent(text) {
    if (!text) return '';
    let txt = text.trim();
    
    if (!txt.includes('<p>') && !txt.includes('<br>') && !txt.includes('<div>')) {
      if (txt.length > 300 && !txt.includes('\n')) {
        txt = txt.replace(/\.\s+(?=[A-ZĂÂĐÊÔƠƯÁÀÃẢẠÉÈẼẺẸÍÌĨỈỊÓÒÕỎỌÚÙŨỦỤÝỲỸỶỴ0-9"'])/g, '.\n\n');
      } else if (txt.includes('\n') && !txt.includes('\n\n')) {
        txt = txt.replace(/\n/g, '\n\n');
      }
      return txt;
    }

    try {
      const parser = new DOMParser();
      const doc = parser.parseFromString(txt, 'text/html');
      const elements = doc.querySelectorAll('p, div');
      
      elements.forEach(el => {
        if (el.textContent.length > 400 && !el.querySelector('p, div, ul, table, img')) {
           let html = el.innerHTML;
           let newHtml = html.replace(/\.\s+(?=[A-ZĂÂĐÊÔƠƯÁÀÃẢẠÉÈẼẺẸÍÌĨỈỊÓÒÕỎỌÚÙŨỦỤÝỲỸỶỴ0-9"'])/g, '.<br><br>');
           if (newHtml !== html) {
             el.innerHTML = newHtml;
           }
        }
      });
      return doc.body.innerHTML;
    } catch (e) {
      return txt;
    }
}

const input = `<p class="lang-vi translated-text">“Rất khó để đưa ra dự đoán, đặc biệt là về tương lai” là một câu ngạn ngữ thường được cho là của Niels Bohr. Tôi thường trích dẫn nó như một cách nói đùa để bày tỏ lòng thương xót về những khó khăn khi làm việc trong một ngành kinh doanh mà việc cố gắng dự đoán tương lai là công việc hàng ngày (tôi điều hành một công ty AI). Chồng tôi khẳng định rằng bản chất của vũ trụ này thật trớ trêu. Thực tế là các máy dự đoán thống kê next-token hiện đang chi phối việc xây dựng tương lai của chúng ta (và do đó, định hình hiện tại của chúng ta) là một sự kiện kỳ lạ mà chính Douglas Hofstadter có lẽ sẽ không phản đối khi gọi Vòng lặp kỳ lạ: rất khó để đưa ra dự đoán, đặc biệt là về tương lai, đặc biệt khi bản thân dự đoán chính là tương lai. Tôi đã bị ám ảnh bởi trí tuệ nhân tạo từ khi còn là một đứa trẻ, giống như rất nhiều người khác: ai trong số chúng ta, những người đã trải qua niềm vui say mê và khắt khe của tính toán lại không vạch ra được đường lối cho tư duy và trí thông minh?</p>`;
console.log(formatArticleContent(input));
