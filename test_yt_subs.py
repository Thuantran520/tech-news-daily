import sys
from youtube_transcript_api import YouTubeTranscriptApi
import urllib.parse

def test_get_transcript(url):
    print(f"[*] Đang kiểm tra video: {url}")
    try:
        # Bóc tách Video ID từ URL
        parsed = urllib.parse.urlparse(url)
        video_id = None
        if "youtu.be" in url:
            video_id = parsed.path[1:]
        elif "youtube.com" in url:
            qs = urllib.parse.parse_qs(parsed.query)
            if "v" in qs:
                video_id = qs["v"][0]
        
        if not video_id:
            print("[-] Không tìm thấy Video ID hợp lệ trong URL.")
            return

        print(f"[*] Video ID: {video_id}")
        print("[*] Đang kết nối lấy danh sách phụ đề...")
        
        # Lấy danh sách các loại phụ đề đang có của video này
        transcript_list = YouTubeTranscriptApi().list(video_id)
        
        print("\n--- DANH SÁCH PHỤ ĐỀ YOUTUBE CÓ SẴN ---")
        for t in transcript_list:
            loai = "Do người dùng tạo (Manual)" if not t.is_generated else "Dịch tự động (Auto-generated)"
            print(f" - Ngôn ngữ: {t.language_code} | Loại: {loai}")
            
        print("\n[*] Đang thử trích xuất & tự động dịch sang Tiếng Việt...")
        try:
            # Ưu tiên lấy phụ đề Tiếng Việt có sẵn
            transcript = transcript_list.find_transcript(['vi'])
            print("[+] Tìm thấy phụ đề Tiếng Việt gốc!")
        except Exception:
            # Nếu không có, ưu tiên tìm Tiếng Anh trước
            try:
                transcript = transcript_list.find_transcript(['en'])
                print(f"[-] Không có Tiếng Việt gốc. Đã lấy phụ đề: Tiếng Anh ({'Auto-generated' if transcript.is_generated else 'Manual'})")
            except Exception:
                # Cuối cùng mới lấy bừa bất kỳ ngôn ngữ nào có sẵn
                available = [t.language_code for t in transcript_list]
                transcript = transcript_list.find_transcript(available)
                print(f"[-] Không có Tiếng Anh/Việt gốc. Đã lấy phụ đề: {transcript.language_code} ({'Auto-generated' if transcript.is_generated else 'Manual'})")
                
            print("[+] Bỏ qua việc ép YouTube dịch sang Tiếng Việt (vì API của YouTube thỉnh thoảng sẽ chặn trả về dữ liệu nếu cố ép dịch). Gemini sẽ tự động đọc hiểu Tiếng Anh và tóm tắt ra Tiếng Việt!")
                
        # In ra 5 câu đầu tiên để test
        print("\n--- KẾT QUẢ TRÍCH XUẤT (SAU KHI LÀM SẠCH) ---")
        import re
        data = transcript.fetch()
        raw_texts = []
        for t in data:
            line = t.text.replace('\n', ' ').strip()
            line = re.sub(r'^\[.*?\]$|^\(.*?\)$', '', line).strip()
            if line:
                raw_texts.append(line)
                
        for i, text in enumerate(raw_texts[:5]):
            print(f"{i+1}. {text}")
            
        print(f"\n[+] THÀNH CÔNG! Đã lấy được tổng cộng {len(raw_texts)} câu phụ đề sạch (đã lọc bỏ các đoạn nhạc [Music]).")

    except Exception as e:
        err_msg = str(e)
        if "Subtitles are disabled" in err_msg:
            print("\n[LỖI] Video này hoàn toàn KHÔNG CÓ bất kỳ phụ đề nào (kể cả tự động).")
            print("Nguyên nhân: Video mới up / Chủ kênh tắt tính năng Auto-Caption / YouTube chưa nhận diện được giọng nói.")
        else:
            print(f"\n[LỖI KHÁC]: {e}")

if __name__ == "__main__":
    # Thay link video YouTube bạn muốn test vào đây
    TEST_URL = "https://www.youtube.com/watch?v=PVAstrvWPkQ"
    
    # Nếu chạy từ dòng lệnh: python test_yt_subs.py <url>
    if len(sys.argv) > 1:
        TEST_URL = sys.argv[1]
        
    test_get_transcript(TEST_URL)
