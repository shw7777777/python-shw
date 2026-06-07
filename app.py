from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///grades.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)


# ====================== 数据库模型 ======================
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(80), nullable=False)


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    teacher = db.relationship('User', backref='courses')


class Grade(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    score = db.Column(db.Float, nullable=False)


# ====================== 初始化函数 ======================
def init_db():
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            print("🚀 正在创建测试数据...")

            # 1. 创建用户
            admin = User(username='admin', password=generate_password_hash('123456'), role='admin', name='管理员')
            teacher = User(username='t001', password=generate_password_hash('123456'), role='teacher', name='张老师')
            student = User(username='s001', password=generate_password_hash('123456'), role='student', name='小明')

            db.session.add_all([admin, teacher, student])
            db.session.commit()

            # 2. 创建课程
            course = Course(name='Python程序设计', teacher_id=teacher.id)
            db.session.add(course)
            db.session.commit()

            # 3. 录入初始成绩
            grade = Grade(student_id=student.id, course_id=course.id, score=95.5)
            db.session.add(grade)
            db.session.commit()
            print("✅ 测试数据创建成功！")


# ====================== 路由 ======================
@app.route('/')
def index():
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()

        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['role'] = user.role
            session['name'] = user.name

            if user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            elif user.role == 'teacher':
                return redirect(url_for('teacher_dashboard'))
            elif user.role == 'student':
                return redirect(url_for('student_dashboard'))
        flash('用户名或密码错误')
    return render_template('login.html')


# --- 管理员（添加课程管理） ---
@app.route('/admin')
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))

    # 获取所有教师（用于课程表单）
    teachers = User.query.filter_by(role='teacher').all()
    # 获取所有课程（带教师信息）
    courses = Course.query.join(User).add_entity(User).all()

    return render_template('admin.html',
                           users=User.query.all(),
                           teachers=teachers,
                           courses=courses)


@app.route('/add_user', methods=['POST'])
def add_user():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    if User.query.filter_by(username=request.form['username']).first():
        flash('账号已存在')
        return redirect(url_for('admin_dashboard'))

    user = User(
        username=request.form['username'],
        password=generate_password_hash(request.form['password']),
        role=request.form['role'],
        name=request.form['name']
    )
    db.session.add(user)
    db.session.commit()
    flash('添加成功')
    return redirect(url_for('admin_dashboard'))


# ++++++++++++++++++++++++ 新增：添加课程路由 ++++++++++++++++++++++++
@app.route('/add_course', methods=['POST'])
def add_course():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))

    course_name = request.form['course_name']
    teacher_id = int(request.form['teacher_id'])

    # 检查课程是否已存在
    existing_course = Course.query.filter_by(name=course_name, teacher_id=teacher_id).first()
    if existing_course:
        flash('该教师已开设同名课程！')
        return redirect(url_for('admin_dashboard'))

    new_course = Course(
        name=course_name,
        teacher_id=teacher_id
    )
    db.session.add(new_course)
    db.session.commit()
    flash(f'课程 "{course_name}" 添加成功！')
    return redirect(url_for('admin_dashboard'))


# ++++++++++++++++++++++++ 新增：删除课程路由 ++++++++++++++++++++++++
@app.route('/delete_course/<int:course_id>', methods=['POST'])
def delete_course(course_id):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))

    course_to_delete = Course.query.get_or_404(course_id)

    # 删除该课程的所有成绩记录
    Grade.query.filter_by(course_id=course_id).delete()

    db.session.delete(course_to_delete)
    db.session.commit()
    flash(f'课程 "{course_to_delete.name}" 已删除！')
    return redirect(url_for('admin_dashboard'))


@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))

    user_to_delete = User.query.get_or_404(user_id)

    # 防止管理员删除自己
    if user_to_delete.id == session.get('user_id'):
        flash('不能删除当前登录的管理员账号！')
        return redirect(url_for('admin_dashboard'))

    # 防止删除默认管理员
    if user_to_delete.username == 'admin':
        flash('不能删除系统默认管理员！')
        return redirect(url_for('admin_dashboard'))

    # 删除关联数据
    if user_to_delete.role == 'teacher':
        # 删除该教师的所有课程
        courses = Course.query.filter_by(teacher_id=user_id).all()
        for course in courses:
            Grade.query.filter_by(course_id=course.id).delete()
        Course.query.filter_by(teacher_id=user_id).delete()
    if user_to_delete.role == 'student':
        Grade.query.filter_by(student_id=user_id).delete()

    db.session.delete(user_to_delete)
    db.session.commit()
    flash(f'用户 "{user_to_delete.name}" 已成功删除！')
    return redirect(url_for('admin_dashboard'))


# --- 教师 ---
@app.route('/teacher')
def teacher_dashboard():
    if session.get('role') != 'teacher':
        return redirect(url_for('login'))

    teacher_id = session['user_id']
    courses = Course.query.filter_by(teacher_id=teacher_id).all()
    students = User.query.filter_by(role='student').all()

    # 获取所有成绩（用于显示）
    grades = []
    if courses:
        course_ids = [c.id for c in courses]
        grades = Grade.query.filter(Grade.course_id.in_(course_ids)).all()

    return render_template('teacher.html',
                           courses=courses,
                           students=students,
                           grades=grades)


@app.route('/add_grade', methods=['POST'])
def add_grade():
    if session.get('role') != 'teacher':
        return redirect(url_for('login'))

    student_id = int(request.form['student_id'])
    course_id = int(request.form['course_id'])
    score = float(request.form['score'])

    # 验证课程是否属于当前教师
    course = Course.query.filter_by(id=course_id, teacher_id=session['user_id']).first()
    if not course:
        flash('无效课程！')
        return redirect(url_for('teacher_dashboard'))

    # 检查是否已存在该成绩记录
    existing_grade = Grade.query.filter_by(student_id=student_id, course_id=course_id).first()
    if existing_grade:
        existing_grade.score = score
        flash('成绩已更新！')
    else:
        new_grade = Grade(student_id=student_id, course_id=course_id, score=score)
        db.session.add(new_grade)
        flash('成绩录入成功！')

    db.session.commit()
    return redirect(url_for('teacher_dashboard'))


# --- 学生 ---
@app.route('/student')
def student_dashboard():
    if session.get('role') != 'student':
        return redirect(url_for('login'))

    student_id = session['user_id']

    # 使用更简单的查询方式，确保能查到数据
    grades = Grade.query.filter_by(student_id=student_id).all()

    # 为每个成绩添加课程名称
    grades_with_course = []
    for grade in grades:
        course = Course.query.get(grade.course_id)
        teacher = User.query.get(course.teacher_id) if course else None
        grades_with_course.append({
            'score': grade.score,
            'course_name': course.name if course else '未知课程',
            'teacher_name': teacher.name if teacher else '未知教师'
        })

    return render_template('student.html',
                           grades=grades_with_course,
                           student_name=session['name'])


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ====================== 启动 ======================
if __name__ == '__main__':
    init_db()
    app.run(debug=True)