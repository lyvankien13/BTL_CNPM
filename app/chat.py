from flask import Blueprint, render_template, session, redirect, url_for, request, flash  # + flash
from flask_socketio import emit, join_room
from .utils import log_chat, is_profile_outdated, get_doctors, add_appointment, get_appointments_for_doctor, is_slot_available  # + is_slot_available
from . import socketio
from datetime import datetime  # + datetime

chat_bp = Blueprint("chat", __name__, url_prefix="/chat")

@chat_bp.route('/')
def chat():
    if 'user' not in session:
        return redirect(url_for('auth.login'))
    user = session['user']
    # Buộc cập nhật hồ sơ nếu quá hạn
    if is_profile_outdated(user):
        flash("Bạn cần cập nhật thông tin cá nhân định kỳ.", "warning")
        return redirect(url_for('auth.profile'))
    # Bắt buộc User điền thông tin sức khỏe trước
    if user.get('role') == 'User' and not user.get('health_info'):
        return redirect(url_for('auth.health_info'))
    doctors = get_doctors()
    appointments = user.get('appointments', [])
    # Lấy lịch hẹn dành cho bác sĩ
    doctor_appointments = get_appointments_for_doctor(user['email']) if user.get('role') == 'Doctor' else []
    return render_template('chat.html', user=user, doctors=doctors, appointments=appointments, doctor_appointments=doctor_appointments)

@chat_bp.route('/book', methods=['POST'])
def book_appointment():
    if 'user' not in session:
        return redirect(url_for('auth.login'))
    user = session['user']

    doctor_email = request.form.get('doctor_email', '').strip()
    date = request.form.get('date', '').strip()
    time = request.form.get('time', '').strip()
    note = request.form.get('note', '').strip()

    if not doctor_email or not date or not time:
        flash("Vui lòng chọn bác sĩ, ngày và giờ.", "warning")
        return redirect(url_for('chat.chat'))

    # Chặn trùng lịch cho cùng bác sĩ cùng ngày-giờ
    if not is_slot_available(doctor_email, date, time):
        flash("Khung giờ này đã được đặt cho bác sĩ đã chọn. Vui lòng chọn thời gian khác.", "warning")
        return redirect(url_for('chat.chat'))

    # Lấy tên bác sĩ
    doctor_name = None
    for d in get_doctors():
        if d['email'] == doctor_email:
            doctor_name = d['name']
            break
    if doctor_name is None:
        flash("Bác sĩ không hợp lệ.", "danger")
        return redirect(url_for('chat.chat'))

    appt = {
        "doctor_email": doctor_email,
        "doctor_name": doctor_name,
        "date": date,
        "time": time,
        "note": note,
        "status": "scheduled",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    updated = add_appointment(user['email'], appt)
    if not updated:
        flash("Không thể tạo lịch hẹn. Vui lòng thử lại.", "danger")
        return redirect(url_for('chat.chat'))

    session['user'] = updated
    flash("Đã đặt lịch khám thành công.", "success")
    return redirect(url_for('chat.chat'))

@socketio.on('join')
def handle_join(data):
    join_room(data['room'])
    emit('system_message', {'msg': f"{data['user']} đã tham gia phòng {data['room']}"}, room=data['room'])

@socketio.on('send_message')
def handle_message(data):
    msg = data['msg']
    sender = data['user']
    room = data['room']
    pinned = data.get('is_pinned', False)
    log_chat(room, sender, msg, pinned)
    emit('receive_message', {'user': sender, 'msg': msg, 'is_pinned': pinned}, room=room)

# ===== Tin nhắn chung toàn hệ thống =====
@socketio.on('send_global_message')
def handle_global_message(data):
    msg = data.get('msg', '')
    sender = data.get('user', 'Ẩn danh')
    pinned = data.get('is_pinned', False)
    if not isinstance(msg, str) or not msg.strip():
        return
    # Ghi log với room = GLOBAL
    log_chat("GLOBAL", sender, msg.strip(), pinned)
    # Phát tới tất cả người dùng
    emit('receive_global_message', {'user': sender, 'msg': msg.strip(), 'is_pinned': pinned}, broadcast=True)
