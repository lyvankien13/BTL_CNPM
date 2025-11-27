from flask import Blueprint, render_template, session, redirect, url_for
from .utils import load_json, USERS_FILE, CHAT_LOG_FILE, get_all_appointments  # + get_all_appointments
from datetime import datetime, timedelta  # + thời gian tính hoạt động

# Tạo Blueprint cho phần quản trị
admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

@admin_bp.route('/')
def admin_dashboard():
    # Kiểm tra quyền truy cập
    if 'user' not in session:
        return redirect(url_for('auth.login'))

    current_user = session['user']
    if current_user['role'] != 'Admin':
        return redirect(url_for('auth.login'))

    # Lấy danh sách người dùng và log chat
    users = load_json(USERS_FILE, {})
    chats = load_json(CHAT_LOG_FILE, [])

    # Phòng chat đang hoạt động trong 120 phút gần đây
    window = timedelta(minutes=120)
    now = datetime.now()
    rooms_map = {}
    for c in chats:
        room = c.get("room") or ""
        if not room:
            continue
        ts = None
        try:
            ts = datetime.strptime(c.get("timestamp") or "", "%Y-%m-%d %H:%M:%S")
        except Exception:
            pass
        info = rooms_map.setdefault(room, {"name": room, "last": None, "messages": []})
        info["messages"].append(c)
        if ts and (info["last"] is None or ts > info["last"]):
            info["last"] = ts

    rooms = []
    for r in rooms_map.values():
        if r["last"] and (now - r["last"]) <= window:
            # sắp xếp và chỉ lấy 10 tin cuối
            r["messages"] = sorted(r["messages"], key=lambda x: x.get("timestamp") or "")[-10:]
            r["last_str"] = r["last"].strftime("%Y-%m-%d %H:%M:%S")
            rooms.append(r)
    rooms.sort(key=lambda x: x["last"], reverse=True)

    # Lịch hẹn toàn hệ thống (sắp xếp theo ngày-giờ tăng dần)
    appointments = sorted(
        get_all_appointments(),
        key=lambda a: ((a.get("date") or ""), (a.get("time") or ""))
    )

    return render_template('admin.html', users=users, chats=chats, rooms=rooms, appointments=appointments)
