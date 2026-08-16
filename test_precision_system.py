#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_precision_system.py
===============================================================================
Bộ Kiểm Thử Toàn Diện Hệ Thống Trích Lọc & Xác Thực Nguồn Tin Chuẩn Xác
(Precision & Source Credibility System Test Suite)
===============================================================================
"""

import os
import sys
import json
import unittest

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, BASE_DIR)

from precision_filter_engine import (
    PrecisionFilterEngine,
    run_precision_extraction_pipeline,
    SOURCE_DEFAULT_PRIORS,
)


class TestPrecisionSystem(unittest.TestCase):
    """Kiểm thử tất cả các module của hệ thống trích lọc & học máy uy tín nguồn."""

    def setUp(self):
        self.engine = PrecisionFilterEngine()

    def test_01_fact_and_metric_extraction(self):
        """Kiểm tra trích xuất chính xác các thực thể số liệu và CVE."""
        title = "NVIDIA ra mắt chip AI Blackwell B200 với 208 tỷ bóng bán dẫn"
        content = "Kiến trúc B200 đạt hiệu năng 20 Petaflops, tiêu thụ 1200 Watt và giảm 25 lần chi phí. Lỗ hổng CVE-2026-1122 đã được vá trong phiên bản v4.5.2."
        
        result = self.engine.extract_factual_elements(title, content)
        
        self.assertGreaterEqual(result["factuality_score"], 60.0)
        self.assertGreaterEqual(result["total_facts_count"], 4)
        tokens = [t.lower() for t in result["fact_tokens"]]
        
        self.assertTrue(any("nvidia" in t for t in tokens))
        self.assertTrue(any("cve-2026-1122" in t for t in tokens))
        self.assertTrue(len(result["verified_facts"]) > 0)
        print("  ✅ Test 1 (Fact & Metric Extraction): PASSED")

    def test_02_clickbait_and_noise_filtering(self):
        """Kiểm tra phát hiện và gắn cờ giật tít, phóng đại, quảng cáo rác."""
        # Bài giật tít nặng
        bad_title = "CỰC SỐC!!! Sự thật ngã ngửa về chip AI khiến đối thủ khóc thét!!!"
        bad_body = "Bạn sẽ không thể tin nổi bí mật động trời này! Mua ngay để nhận ưu đãi giảm giá và voucher khủng!"
        
        bad_result = self.engine.detect_noise_and_clickbait(bad_title, bad_body)
        self.assertFalse(bad_result["is_clean"])
        self.assertGreaterEqual(bad_result["noise_score"], 0.40)
        self.assertTrue(bad_result["clickbait_detected"])
        self.assertTrue(bad_result["promo_detected"])

        # Bài trung tính, chuẩn xác
        clean_title = "Google phát hành bản cập nhật bảo mật Android tháng 8"
        clean_body = "Bản vá giải quyết 45 lỗ hổng bảo mật bao gồm CVE-2026-9901 trong framework hệ thống. Người dùng nên cập nhật thiết bị lên phiên bản mới nhất."
        
        clean_result = self.engine.detect_noise_and_clickbait(clean_title, clean_body)
        self.assertTrue(clean_result["is_clean"])
        self.assertLess(clean_result["noise_score"], 0.25)
        print("  ✅ Test 2 (Clickbait & Noise Filtering): PASSED")

    def test_03_cross_source_consensus_verification(self):
        """Kiểm tra ma trận đồng thuận xác thực chéo giữa nhiều nguồn báo."""
        corpus = [
            {
                "id": "c1",
                "title": "NVIDIA Blackwell B200 công bố tại GTC 2026",
                "source": "Ars Technica",
                "content": "GPU NVIDIA Blackwell B200 sở hữu 208 tỷ bóng bán dẫn và hiệu năng 20 Petaflops.",
                "region": "intl"
            },
            {
                "id": "c2",
                "title": "NVIDIA ra mắt kiến trúc Blackwell 208 tỷ transistor",
                "source": "TechCrunch",
                "content": "Tại sự kiện, NVIDIA giới thiệu Blackwell B200 hỗ trợ huấn luyện AI mô hình 10 nghìn tỷ tham số.",
                "region": "intl"
            },
            {
                "id": "c3",
                "title": "Báo cáo lỗ hổng CVE-2026-4444 trên hệ điều hành Linux",
                "source": "CVE Feed",
                "content": "Lỗ hổng CVE-2026-4444 cho phép leo thang đặc quyền với điểm CVSS 8.8.",
                "region": "intl"
            }
        ]
        
        enriched = self.engine.verify_articles_corpus(corpus)
        
        # Bài c1 và c2 cùng nói về NVIDIA Blackwell -> phải được xác thực chéo
        c1_art = next(a for a in enriched if a["id"] == "c1")
        self.assertIn(c1_art["cross_verification"]["status"], ["cross_verified", "multi_source", "verified_authority"])
        self.assertGreaterEqual(c1_art["precision_score"], 70.0)

        # Bài c3 là CVE -> được gắn cờ Nguồn gốc chính thống / Xác thực bảo mật
        c3_art = next(a for a in enriched if a["id"] == "c3")
        self.assertIn(c3_art["cross_verification"]["status"], ["primary_source", "cross_verified"])
        print("  ✅ Test 3 (Cross-Source Consensus): PASSED")

    def test_04_bayesian_source_credibility_learning(self):
        """Kiểm tra học máy Bayes cập nhật phân phối độ tin cậy của nguồn."""
        initial_cred = self.engine.get_source_credibility("Ars Technica")
        initial_alpha = initial_cred["alpha"]
        initial_trust = initial_cred["trust_score"]

        high_quality_articles = [
            {
                "source": "Ars Technica",
                "factuality_score": 95.0,
                "noise_filter_applied": False,
                "cross_verification": {"corroborating_count": 3}
            }
            for _ in range(5)
        ]

        self.engine.update_from_feedback_and_corpus(high_quality_articles)
        updated_cred = self.engine.get_source_credibility("Ars Technica")
        
        self.assertGreater(updated_cred["alpha"], initial_alpha)
        self.assertGreaterEqual(updated_cred["trust_score"], initial_trust)
        print("  ✅ Test 4 (Bayesian Credibility Learning): PASSED")

    def test_05_end_to_end_pipeline_and_reporting(self):
        """Kiểm tra hàm chạy toàn trình và xuất báo cáo metrics JSON."""
        sample_dataset = [
            {
                "id": "e2e-1",
                "title": "Microsoft mua lại công ty bảo mật đám mây giá 2.5 tỷ USD",
                "source": "TechCrunch",
                "content": "Microsoft đã hoàn tất thương vụ mua lại trị giá 2.5 tỷ USD để tăng cường khả năng phòng thủ mạng đám mây Azure.",
                "region": "intl"
            },
            {
                "id": "e2e-2",
                "title": "CẢNH BÁO SỐC: Lỗ hổng CVE-2026-7788 bị tin tặc khai thác trên diện rộng!",
                "source": "BleepingComputer",
                "content": "Chuyên gia phát hiện lỗ hổng zero-day CVE-2026-7788 với điểm CVSS 9.8 đang bị tấn công thực tế.",
                "region": "intl"
            }
        ]

        enriched, report = run_precision_extraction_pipeline(sample_dataset)
        
        self.assertEqual(len(enriched), 2)
        self.assertIn("overall_precision_index", report)
        self.assertIn("top_credible_sources", report)
        self.assertGreater(report["overall_precision_index"], 50.0)
        self.assertTrue(os.path.exists(self.engine.metrics_file))
        print("  ✅ Test 5 (End-to-End Pipeline & Reporting): PASSED")


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("🧪 CHẠY TẬP KIỂM THỬ PRECISION & SOURCE CREDIBILITY SYSTEM")
    print("=" * 70)
    suite = unittest.TestLoader().loadTestsFromTestCase(TestPrecisionSystem)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if result.wasSuccessful():
        print("\n🎉 TOÀN BỘ CÁC BÀI TEST ĐÃ VƯỢT QUA THÀNH CÔNG 100%!")
        sys.exit(0)
    else:
        print("\n❌ CÓ BÀI TEST THẤT BẠI!")
        sys.exit(1)
