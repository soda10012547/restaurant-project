import json, os

STATUS_FILE = os.path.join(os.path.dirname(__file__), "resturant", "reservation_status.json")

if os.path.exists(STATUS_FILE):
    with open(STATUS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    fixed = False
    for k, v in data.items():
        if isinstance(v, dict):
            if "adults" not in v:
                v["adults"] = 0
                fixed = True
            if "children" not in v:
                v["children"] = 0
                fixed = True
        else:
            # ถ้าเก่ามาก ๆ เก็บเป็น string ("Pending", "Confirmed")
            data[k] = {"status": v, "adults": 0, "children": 0}
            fixed = True

    if fixed:
        with open(STATUS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print("✅ reservation_status.json ถูกแก้ไขเรียบร้อยแล้ว")
    else:
        print("ℹ️ ไม่มีอะไรต้องแก้")
else:
    print("❌ ไม่เจอไฟล์ reservation_status.json")
