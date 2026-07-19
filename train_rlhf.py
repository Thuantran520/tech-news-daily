#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Script Huấn luyện lại (Fine-tune) mô hình ViT5 dựa trên phản hồi của người dùng (RLHF).
Chạy định kỳ (ví dụ: cuối tuần) để cải thiện chất lượng tóm tắt.
"""

import sqlite3
import sys
import os
import torch
from datasets import Dataset
from transformers import T5ForConditionalGeneration, T5Tokenizer, Seq2SeqTrainer, Seq2SeqTrainingArguments

DB_PATH = "data/news.db"
MODEL_NAME = "VietAI/vit5-base-vietnamese-summarization"
OUTPUT_DIR = "./vit5_custom_model"

def main():
    print("[1] Đang kết nối Database để lấy dữ liệu huấn luyện...")
    if not os.path.exists(DB_PATH):
        print(f"Lỗi: Không tìm thấy database tại {DB_PATH}")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    # Bước 1: Lấy các bài viết được đánh giá tốt (human_feedback = 1) và chưa được train
    cur.execute("SELECT id, content, summary FROM articles WHERE human_feedback = 1 AND is_trained = 0")
    rows = cur.fetchall()

    # Bước 2: Kiểm tra dữ liệu, gom tối thiểu 10 bài mới chạy để tránh overfitting
    if len(rows) < 10:
        print(f"[CẢNH BÁO] Số lượng bài (chất lượng tốt) lấy ra là {len(rows)}. Dữ liệu quá ít để train, hãy gom thêm (tối thiểu 10 bài)!")
        sys.exit(0)
        
    print(f"-> Gom thành công {len(rows)} bài viết chất lượng cao để tiến hành Fine-tune.")

    # Tách dữ liệu
    article_ids = []
    inputs_text = []
    targets_summary = []
    
    for row in rows:
        article_id, content, summary = row
        # Skip nếu dữ liệu bị rỗng (đề phòng lỗi vặt)
        if not content or not summary:
            continue
            
        article_ids.append(article_id)
        # BƯỚC QUAN TRỌNG: Prefix "summarize: " là chuẩn bắt buộc của họ model T5
        inputs_text.append("summarize: " + content)
        targets_summary.append(summary)

    print("[2] Chuẩn bị dữ liệu (HuggingFace Dataset)...")
    data = {
        "input": inputs_text,
        "target": targets_summary
    }
    dataset = Dataset.from_dict(data)

    print("[3] Tải Tokenizer và Model ViT5...")
    try:
        tokenizer = T5Tokenizer.from_pretrained(MODEL_NAME)
        model = T5ForConditionalGeneration.from_pretrained(MODEL_NAME)
    except Exception as e:
        print(f"Lỗi tải mô hình gốc: {e}")
        sys.exit(1)

    # Hàm tiền xử lý (Tokenize) văn bản
    def preprocess_function(examples):
        # Mã hóa Input (Nội dung bài báo)
        model_inputs = tokenizer(
            examples["input"], 
            max_length=1024, 
            truncation=True, 
            padding="max_length"
        )
        
        # Mã hóa Target (Bản tóm tắt chuẩn)
        # Sử dụng text_target theo chuẩn API mới của transformers thay vì dùng as_target_tokenizer()
        labels = tokenizer(
            text_target=examples["target"], 
            max_length=150, 
            truncation=True, 
            padding="max_length"
        )
        model_inputs["labels"] = labels["input_ids"]
        return model_inputs

    print("  -> Đang Tokenize dữ liệu...")
    tokenized_datasets = dataset.map(preprocess_function, batched=True)

    print("[4] Thiết lập cấu hình Trainer...")
    # Cấu hình tối ưu cho máy tính cá nhân (RAM yếu)
    training_args = Seq2SeqTrainingArguments(
        output_dir=OUTPUT_DIR,
        evaluation_strategy="no",       # Bỏ qua evaluation lúc train để tiết kiệm thời gian/RAM
        learning_rate=2e-5,
        per_device_train_batch_size=2,  # Batch size = 2 giúp chống tràn RAM hiệu quả
        weight_decay=0.01,
        save_total_limit=1,             # Chỉ giữ lại 1 thư mục checkpoint gần nhất
        num_train_epochs=3,             # Train 3 epochs (vòng lặp qua data) là vừa đủ
        predict_with_generate=True,
        fp16=False,                     # Để False đảm bảo an toàn trên CPU. Bật True nếu có GPU tốt
        logging_steps=5
    )

    trainer = Seq2SeqTrainer(
        model=model,
        args=training_args,
        train_dataset=tokenized_datasets,
        tokenizer=tokenizer,
    )

    print("[5] Bắt đầu quá trình Fine-tuning (Vui lòng chờ)...")
    try:
        trainer.train()
    except RuntimeError as e:
        # Bắt lỗi quá tải RAM/VRAM phổ biến khi train model AI
        if "out of memory" in str(e).lower():
            print("\n[LỖI NGHIÊM TRỌNG] Máy tính bị thiếu RAM/VRAM (Out of Memory)!")
            print("Cách khắc phục: Hãy thử tắt bớt ứng dụng khác hoặc giảm tham số per_device_train_batch_size xuống 1.")
            if torch.cuda.is_available():
                torch.cuda.empty_cache() # Dọn dẹp cache GPU nếu có
            sys.exit(1)
        else:
            print(f"\n[LỖI TRONG QUÁ TRÌNH HUẤN LUYỆN] {e}")
            sys.exit(1)
    except Exception as e:
        print(f"\n[LỖI KHÔNG XÁC ĐỊNH] {e}")
        sys.exit(1)

    # BƯỚC HẬU XỬ LÝ (QUAN TRỌNG)
    print(f"[6] Huấn luyện thành công! Đang lưu mô hình mới tại: {OUTPUT_DIR}...")
    trainer.save_model(OUTPUT_DIR)
    tokenizer.save_pretrained(OUTPUT_DIR) # Nhớ lưu cả tokenizer đi kèm model

    print("[7] Đang cập nhật trạng thái Database...")
    try:
        # Chuyển toàn bộ các bài vừa train thành is_trained = 1
        # Kỹ thuật placeholder (?) đảm bảo an toàn cho câu lệnh SQL chống Injection
        placeholders = ','.join('?' for _ in article_ids)
        update_query = f"UPDATE articles SET is_trained = 1 WHERE id IN ({placeholders})"
        cur.execute(update_query, article_ids)
        conn.commit()
        print(f"-> Đã đánh dấu {len(article_ids)} bài viết (is_trained = 1) để tuần sau không train trùng lại.")
    except Exception as e:
        print(f"Lỗi khi cập nhật DB: {e}")
        conn.rollback() # Hoàn tác nếu có lỗi
    finally:
        conn.close()

    print("\n--- HOÀN TẤT KIẾN TRÚC FLYWHEEL ---")
    print("Mô hình mới đã sẵn sàng. Hãy vào file `fetch_news.py`, sửa dòng khởi tạo model thành:")
    print('model = T5ForConditionalGeneration.from_pretrained("./vit5_custom_model")')

if __name__ == "__main__":
    main()
