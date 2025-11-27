import json, os
from datetime import datetime, timedelta  # thêm timedelta

USERS_FILE = "users.json"
CHAT_LOG_FILE = "chat_logs.json"

def load_json(path, default):
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(default, f, indent=4)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def add_user(user):
    data = load_json(USERS_FILE, {})
    email = (user.get("email") or "").strip().lower()
    # Chỉ cho phép domain @tnut.edu.vn
    if not email.endswith("@tnut.edu.vn"):
        return False
    if email in data:
        return False
    # thêm thời điểm cập nhật hồ sơ lần đầu
    record = dict(user)
    record["email"] = email
    record.setdefault("profile_last_updated", datetime.now().isoformat())
    data[email] = record
    save_json(USERS_FILE, data)
    return True

def verify_user(email, password):
    data = load_json(USERS_FILE, {})
    if email in data and data[email]["password"] == password:
        return data[email]
    return None

def log_chat(room, sender, msg, pinned=False):
    logs = load_json(CHAT_LOG_FILE, [])
    logs.append({
        "room": room,
        "sender": sender,
        "message": msg,
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "is_pinned": pinned
    })
    save_json(CHAT_LOG_FILE, logs)

def update_user(email, updates):
    """
    Cập nhật thông tin người dùng theo email và trả về bản ghi user đã cập nhật.
    """
    data = load_json(USERS_FILE, {})
    if email not in data:
        return None
    data[email].update(updates)
    save_json(USERS_FILE, data)
    return data[email]

# ====== Lấy danh sách bác sĩ và thêm lịch hẹn ======
def get_doctors():
    """
    Trả về danh sách bác sĩ: [{email, name}]
    """
    data = load_json(USERS_FILE, {})
    return [
        {"email": email, "name": u.get("name", "Bác sĩ")}
        for email, u in data.items()
        if u.get("role") == "Doctor"
    ]

def add_appointment(patient_email, appointment):
    """
    Thêm lịch hẹn vào hồ sơ user và trả về user đã cập nhật.
    """
    data = load_json(USERS_FILE, {})
    if patient_email not in data:
        return None
    user = data[patient_email]
    appts = user.get("appointments") or []
    appts.append(appointment)
    user["appointments"] = appts
    data[patient_email] = user
    save_json(USERS_FILE, data)
    return user

# ====== Góp ý người dùng ======
def add_feedback(email, feedback):
    """
    Thêm góp ý vào hồ sơ user và trả về user đã cập nhật.
    feedback: {subject, message, created_at}
    """
    data = load_json(USERS_FILE, {})
    if email not in data:
        return None
    user = data[email]
    items = user.get("feedback") or []
    items.append(feedback)
    user["feedback"] = items
    data[email] = user
    save_json(USERS_FILE, data)
    return user

# ====== Lấy lịch hẹn của bác sĩ ======
def get_appointments_for_doctor(doctor_email: str):
    """
    Trả về danh sách lịch hẹn có bác sĩ là 'doctor_email'.
    Mỗi phần tử gồm thông tin bệnh nhân (patient_name, patient_email) và lịch hẹn.
    """
    data = load_json(USERS_FILE, {})
    result = []
    for email, u in data.items():
        for appt in (u.get("appointments") or []):
            if appt.get("doctor_email") == doctor_email:
                item = dict(appt)
                item["patient_email"] = email
                item["patient_name"] = u.get("name", email)
                result.append(item)
    return result

# ====== Lịch hẹn toàn hệ thống + kiểm tra trùng lịch ======
def get_all_appointments():
    """
    Trả về tất cả lịch hẹn trong hệ thống, kèm thông tin bệnh nhân.
    Mỗi item: {patient_name, patient_email, doctor_name, doctor_email, date, time, note, status, created_at}
    """
    data = load_json(USERS_FILE, {})
    result = []
    for email, u in data.items():
        for appt in (u.get("appointments") or []):
            item = dict(appt)
            item["patient_email"] = email
            item["patient_name"] = u.get("name", email)
            result.append(item)
    return result

def is_slot_available(doctor_email: str, date: str, time: str) -> bool:
    """
    Kiểm tra khung giờ của 1 bác sĩ đã được đặt hay chưa.
    Trùng khi cùng doctor_email, date, time và status khác 'cancelled'.
    """
    for appt in get_all_appointments():
        if (
            appt.get("doctor_email") == doctor_email
            and appt.get("date") == date
            and appt.get("time") == time
            and (appt.get("status") or "scheduled") != "cancelled"
        ):
            return False
    return True

# ====== Thêm: Phân tích sức khỏe và kế hoạch tập luyện ======
def calculate_bmi(height_cm, weight_kg):
    try:
        h = float(height_cm) / 100.0
        w = float(weight_kg)
        if h <= 0:
            return None
        bmi = w / (h * h)
        return round(bmi, 1)
    except Exception:
        return None

def _bmi_category(bmi):
    if bmi is None:
        return "Không xác định"
    if bmi < 18.5:
        return "Thiếu cân"
    if bmi < 25:
        return "Bình thường"
    if bmi < 30:
        return "Thừa cân"
    return "Béo phì"

def analyze_health(health):
    """
    Trả về: {
      'bmi': float|None,
      'bmi_category': str,
      'notes': [str]
    }
    """
    age = None
    try:
        age = int(health.get("age") or 0)
    except Exception:
        age = None

    bmi = calculate_bmi(health.get("height_cm"), health.get("weight_kg"))
    cat = _bmi_category(bmi)

    notes = []
    if bmi is None:
        notes.append("Không tính được BMI. Vui lòng kiểm tra lại chiều cao/cân nặng.")
    else:
        notes.append(f"BMI: {bmi} - Phân loại: {cat}.")
        if cat == "Thiếu cân":
            notes.append("Nguy cơ thiếu hụt vi chất, nên tăng cân an toàn và theo dõi dinh dưỡng.")
        elif cat == "Bình thường":
            notes.append("Duy trì thói quen sức khỏe hiện tại, kết hợp vận động đều đặn.")
        elif cat == "Thừa cân":
            notes.append("Nên giảm mỡ cơ thể an toàn, tăng cường hoạt động thể lực.")
        elif cat == "Béo phì":
            notes.append("Nguy cơ tim mạch/chuyển hóa tăng. Cần kế hoạch giảm cân và tái khám khi cần.")

    chronic = (health.get("chronic_conditions") or "").lower()
    if "huyết áp" in chronic:
        notes.append("Bệnh lý nền: cao huyết áp - nên tránh gắng sức quá mức, ưu tiên vận động cường độ vừa.")
    if "tiểu đường" in chronic or "đái tháo đường" in chronic:
        notes.append("Bệnh lý nền: đái tháo đường - chú ý kiểm soát đường huyết và chế độ ăn.")
    if age is not None and age >= 50:
        notes.append("Tuổi ≥ 50: tăng thời gian khởi động/giãn cơ, theo dõi nhịp tim khi tập.")

    return {"bmi": bmi, "bmi_category": cat, "notes": notes}

def generate_training_plan(health, analysis):
    """
    Trả về kế hoạch gợi ý:
    {
      'goal': str,
      'weekly_schedule': [str],
      'nutrition': [str],
      'warnings': [str]
    }
    """
    bmi_cat = analysis.get("bmi_category")
    age = None
    try:
        age = int(health.get("age") or 0)
    except Exception:
        age = None

    chronic = (health.get("chronic_conditions") or "").lower()
    warnings = []
    if "huyết áp" in chronic:
        warnings.append("Cao huyết áp: tránh nâng tạ nín thở (Valsalva), ưu tiên cardio cường độ vừa.")
    if "tiểu đường" in chronic or "đái tháo đường" in chronic:
        warnings.append("Đái tháo đường: theo dõi đường huyết trước/sau tập; mang theo đồ ngọt khi cần.")
    if age is not None and age >= 50:
        warnings.append("Tuổi ≥ 50: tăng thời lượng khởi động/giãn cơ, tránh bài plyometric cường độ cao.")

    if bmi_cat == "Thiếu cân":
        goal = "Tăng cân lành mạnh (tăng cơ)"
        weekly = [
            "3-4 buổi/tuần: Tạ toàn thân (Full-body/Upper-Lower), 6-12 reps/hiệp, 60-75 phút",
            "2-3 buổi nhẹ: Cardio nhẹ 20-30 phút để cải thiện tim mạch",
            "Mỗi buổi: khởi động 10 phút + giãn cơ 10 phút"
        ]
        nutrition = [
            "Tăng 300-500 kcal/ngày so với TDEE, ưu tiên protein 1.6-2.2 g/kg",
            "Chia 3-4 bữa chính + 1-2 bữa phụ; ngủ đủ giấc 7-8h"
        ]
    elif bmi_cat == "Bình thường":
        goal = "Duy trì vóc dáng và sức bền"
        weekly = [
            "2-3 buổi: Tạ toàn thân hoặc split nhẹ, 45-60 phút",
            "2-3 buổi: Cardio vừa (Zone 2) 30-45 phút",
            "1 buổi: Linh hoạt/yoga/giãn cơ"
        ]
        nutrition = [
            "Duy trì kcal gần mức TDEE, đủ đạm 1.2-1.6 g/kg",
            "Tăng rau xanh, trái cây; hạn chế đồ ngọt, nước có ga"
        ]
    elif bmi_cat == "Thừa cân":
        goal = "Giảm mỡ an toàn, bảo toàn khối cơ"
        weekly = [
            "3 buổi: Tạ toàn thân, compound (Squat/Deadlift/Press/Row) 45-60 phút",
            "3 buổi: Cardio vừa 30-45 phút (đi bộ nhanh, đạp xe)",
            "Có thể thêm 1 buổi HIIT nhẹ nếu không có chống chỉ định"
        ]
        nutrition = [
            "Giảm 300-500 kcal/ngày so với TDEE",
            "Đủ đạm 1.6-2.0 g/kg; tăng chất xơ, hạn chế tinh bột tinh chế"
        ]
    else:  # Béo phì hoặc không xác định
        goal = "Giảm cân, cải thiện sức khỏe chuyển hóa"
        weekly = [
            "3-4 buổi: Cardio cường độ thấp-vừa 30-45 phút (ưu tiên không gây đau khớp)",
            "2-3 buổi: Tập sức mạnh cơ bản với tạ/kháng lực dây, 30-45 phút",
            "Giãn cơ và vận động nhẹ hằng ngày (8-10k bước/ngày nếu phù hợp)"
        ]
        nutrition = [
            "Giảm 400-700 kcal/ngày so với TDEE tùy đáp ứng",
            "Chia nhỏ bữa, ưu tiên thực phẩm ít chế biến; theo dõi cân/chu vi vòng eo hàng tuần"
        ]

    return {"goal": goal, "weekly_schedule": weekly, "nutrition": nutrition, "warnings": warnings}

# ====== Thêm: kiểm tra hạn cập nhật hồ sơ ======
def _parse_iso(ts):
    try:
        return datetime.fromisoformat(ts)
    except Exception:
        return None

def is_profile_outdated(user, days: int = 7) -> bool:
    """
    Trả về True nếu hồ sơ chưa có mốc thời gian hoặc đã quá 'days' ngày.
    """
    ts = user.get("profile_last_updated")
    if not ts:
        return True
    dt = _parse_iso(ts)
    if not dt:
        return True
    return (datetime.now() - dt) >= timedelta(days=days)
