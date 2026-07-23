import os
import json
from datetime import datetime, timezone

WALLET_PATH = "data/fan_wallet.json"

DEFAULT_STORE = [
    {
        "id": "item_stadium_upgrade",
        "name": "🏟️ Nâng cấp Sân vận động CLB",
        "desc": "Mở khóa giao diện Dashboard VVIP bóng đá & Đèn Neon",
        "cost": 50,
        "category": "STADIUM"
    },
    {
        "id": "item_gemini_booster",
        "name": "⚡ Mua Siêu Sao Hợp Đồng Gemini 2.0",
        "desc": "Ép dùng mô hình Gemini 2.0 Flash tóm tắt cho 5 bản tin tới",
        "cost": 100,
        "category": "TRANSFER"
    },
    {
        "id": "item_mutagen_x2",
        "name": "🧬 Thuốc Tăng Lực ADN x2",
        "desc": "Tăng gấp đôi cường độ đột biến cho CLB bạn yêu thích",
        "cost": 30,
        "category": "TRAINING"
    },
    {
        "id": "item_champions_vip_pass",
        "name": "🎟️ Vé VIP Xem Cúp Quốc Tế AI",
        "desc": "Mở khóa báo cáo so sánh chi tiết giữa thuật toán nội địa & Siêu AI Quốc tế",
        "cost": 150,
        "category": "VIP"
    }
]

def load_wallet() -> dict:
    if os.path.exists(WALLET_PATH):
        try:
            with open(WALLET_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "fan_name": "Nhà Quản Lý Tối Cao (Chủ Tịch CLB)",
        "coins": 100,  # Tặng 100 điểm thưởng làm vốn ban đầu
        "inventory": [],
        "transactions": []
    }

def save_wallet(wallet: dict):
    os.makedirs(os.path.dirname(WALLET_PATH), exist_ok=True)
    with open(WALLET_PATH, "w", encoding="utf-8") as f:
        json.dump(wallet, f, ensure_ascii=False, indent=2)

def earn_fan_coins(amount: int = 10, reason: str = "Tương tác Vote bài viết"):
    """Tích điểm Fan Coins khi người dùng tương tác vote hoặc đọc tin."""
    wallet = load_wallet()
    wallet["coins"] += amount
    wallet["transactions"].append({
        "time": datetime.now(timezone.utc).isoformat(),
        "type": "EARN",
        "amount": amount,
        "reason": reason
    })
    save_wallet(wallet)
    print(f"💰 [Chủ tịch CLB] Bạn nhận được +{amount} Fan Coins! (Tổng số dư: {wallet['coins']} Coins)")
    return wallet["coins"]

def redeem_store_item(item_id: str) -> tuple[bool, str]:
    """Cơ chế Đổi điểm Reward Store."""
    wallet = load_wallet()
    item = next((i for i in DEFAULT_STORE if i["id"] == item_id), None)
    
    if not item:
        return False, "Sản phẩm không tồn tại trong Cửa Hàng."
        
    if wallet["coins"] < item["cost"]:
        return False, f"Số dư không đủ! Bạn có {wallet['coins']} Coins, cần {item['cost']} Coins."
        
    wallet["coins"] -= item["cost"]
    wallet["inventory"].append({
        "item_id": item["id"],
        "name": item["name"],
        "purchased_at": datetime.now(timezone.utc).isoformat()
    })
    wallet["transactions"].append({
        "time": datetime.now(timezone.utc).isoformat(),
        "type": "REDEEM",
        "amount": -item["cost"],
        "reason": f"Đổi vật phẩm: {item['name']}"
    })
    
    save_wallet(wallet)
    return True, f"Thành công! Đã quy đổi '{item['name']}'. Số dư còn lại: {wallet['coins']} Coins."

def print_president_office():
    wallet = load_wallet()
    print("\n" + "💼 " * 15)
    print("  👔 VĂN PHÒNG CHỦ TỊCH CLB & CỬA HÀNG ĐỔI ĐIỂM REWARD STORE")
    print("💼 " * 15)
    print(f"  Quản lý      : {wallet['fan_name']}")
    print(f"  Ví Fan Coins : 💰 {wallet['coins']} Coins")
    print("\n  🛒 DANH SÁCH VẬT PHẨM ĐỔI ĐIỂM (STORE):")
    print("  " + "-" * 60)
    for idx, item in enumerate(DEFAULT_STORE, 1):
        print(f"  {idx}. {item['name']:<35} | Giá: {item['cost']:>3} Coins")
        print(f"     ↳ Mô tả: {item['desc']}")
    print("=" * 65)

if __name__ == "__main__":
    print_president_office()
