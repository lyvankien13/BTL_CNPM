from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from .utils import add_user, verify_user, update_user, analyze_health, generate_training_plan, is_profile_outdated, add_feedback  # + add_feedback
from datetime import datetime  # để cập nhật timestamp

auth_bp = Blueprint("auth", __name__)

@auth_bp.route('/')
def home():
    if 'user' in session:
        # Chuyển hướng Admin đến dashboard
        if session['user'].get('role') == 'Admin':
            return redirect(url_for('admin.admin_dashboard'))
        return redirect(url_for('chat.chat'))
    return redirect(url_for('auth.login'))

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        if not email.endswith('@tnut.edu.vn'):
            flash("Chỉ chấp nhận email @tnut.edu.vn khi đăng ký.", "warning")
            return render_template('register.html')
        user = {
            "email": email,
            "password": request.form['password'],
            "name": request.form['name'],
            "role": request.form['role']
        }
        if add_user(user):
            flash("Đăng ký thành công!", "success")
            return redirect(url_for('auth.login'))
        else:
            flash("Email đã tồn tại hoặc không hợp lệ!", "danger")
    return render_template('register.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        user = verify_user(email, password)
        if user:
            session['user'] = user
            # Bắt buộc cập nhật hồ sơ nếu quá 7 ngày
            if is_profile_outdated(user):
                flash("Vui lòng cập nhật thông tin cá nhân (đã quá 7 ngày).", "warning")
                return redirect(url_for('auth.profile'))
            # Admin -> vào dashboard
            if user.get('role') == 'Admin':
                return redirect(url_for('admin.admin_dashboard'))
            # User cần có health_info trước khi vào chat
            if user.get('role') == 'User' and not user.get('health_info'):
                return redirect(url_for('auth.health_info'))
            return redirect(url_for('chat.chat'))
        else:
            flash("Sai thông tin đăng nhập!", "danger")
    return render_template('login.html')

@auth_bp.route('/logout')
def logout():
    session.pop('user', None)
    flash("Đã đăng xuất!", "info")
    return redirect(url_for('auth.login'))

# Trang nhập thông tin sức khỏe tổng thể (chỉ dành cho User)
@auth_bp.route('/health', methods=['GET', 'POST'])
def health_info():
    if 'user' not in session:
        return redirect(url_for('auth.login'))
    if session['user'].get('role') != 'User':
        return redirect(url_for('chat.chat'))

    if request.method == 'POST':
        # Thu thập dữ liệu từ form
        health = {
            "age": request.form.get('age', '').strip(),
            "height_cm": request.form.get('height_cm', '').strip(),
            "weight_kg": request.form.get('weight_kg', '').strip(),
            "blood_type": request.form.get('blood_type', '').strip(),
            "allergies": request.form.get('allergies', '').strip(),
            "chronic_conditions": request.form.get('chronic_conditions', '').strip(),
            "medications": request.form.get('medications', '').strip(),
            "lifestyle": request.form.get('lifestyle', '').strip(),
            "emergency_contact": request.form.get('emergency_contact', '').strip(),
        }

        # Kiểm tra tối thiểu
        if not health["age"] or not health["height_cm"] or not health["weight_kg"]:
            flash("Vui lòng điền đầy đủ: Tuổi, Chiều cao, Cân nặng.", "warning")
            return render_template('health.html', user=session['user'], health=health)

        # Phân tích + kế hoạch
        analysis = analyze_health(health)
        plan = generate_training_plan(health, analysis)
        summary = {"bmi": analysis["bmi"], "bmi_category": analysis["bmi_category"], "notes": analysis["notes"], "plan": plan}

        # Lưu vào users.json và cập nhật session
        email = session['user']['email']
        updated_user = update_user(email, {"health_info": health, "health_summary": summary})
        if updated_user:
            session['user'] = updated_user
            flash("Cập nhật thông tin sức khỏe và tạo kế hoạch thành công.", "success")
            # Hiển thị kết quả trên trang health
            return render_template('health.html', user=session['user'], health=health, show_result=True)

        flash("Không thể cập nhật thông tin. Vui lòng thử lại.", "danger")

    return render_template('health.html', user=session['user'])

@auth_bp.route('/profile', methods=['GET', 'POST'])
def profile():
    """
    Xem và cập nhật thông tin cá nhân đã đăng ký (tên). Yêu cầu cập nhật mỗi 7 ngày.
    """
    if 'user' not in session:
        return redirect(url_for('auth.login'))

    user = session['user']
    outdated = is_profile_outdated(user)

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        if not name:
            flash("Tên không được để trống.", "warning")
            return render_template('profile.html', user=user, outdated=outdated)

        # Cập nhật hồ sơ + mốc thời gian
        email = user['email']
        updated = update_user(email, {
            "name": name,
            "profile_last_updated": datetime.now().isoformat()
        })
        if updated:
            session['user'] = updated
            flash("Cập nhật hồ sơ thành công.", "success")
            # Sau khi cập nhật: nếu còn thiếu health_info của User thì chuyển sang health
            if updated.get('role') == 'User' and not updated.get('health_info'):
                return redirect(url_for('auth.health_info'))
            return redirect(url_for('chat.chat'))
        else:
            flash("Không thể cập nhật hồ sơ. Vui lòng thử lại.", "danger")

    return render_template('profile.html', user=user, outdated=outdated)

# Nhận góp ý từ người dùng và lưu lại dưới user.feedback
@auth_bp.route('/feedback', methods=['POST'])
def feedback():
    if 'user' not in session:
        return redirect(url_for('auth.login'))
    subject = (request.form.get('subject') or '').strip()
    message = (request.form.get('message') or '').strip()
    if not subject or not message:
        flash("Vui lòng nhập đầy đủ chủ đề và nội dung góp ý.", "warning")
        return redirect(url_for('auth.profile'))

    fb = {
        "subject": subject,
        "message": message,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    updated = add_feedback(session['user']['email'], fb)
    if not updated:
        flash("Không thể gửi góp ý. Vui lòng thử lại.", "danger")
        return redirect(url_for('auth.profile'))

    session['user'] = updated
    flash("Đã gửi góp ý đến ban quản trị. Cảm ơn bạn!", "success")
    return redirect(url_for('auth.profile'))
