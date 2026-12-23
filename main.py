from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import inspect, text
from werkzeug.security import generate_password_hash, check_password_hash
import datetime

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///admission_committee.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'super_secret_academic_key_for_ogaek'

db = SQLAlchemy(app)

class Specialty(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    specialty_name = db.Column(db.String(150), nullable=False)
    admission_plan = db.Column(db.Integer, nullable=False)
    qualification = db.Column(db.String(150), nullable=False, default='')
    study_duration = db.Column(db.String(100), nullable=False)
    education_type = db.Column(db.String(10), nullable=False)

    def __repr__(self):
        return f'<Specialty {self.id}: {self.specialty_name}>'

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    fio = db.Column(db.String(150), nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='абитуриент')
    
    application = db.relationship('Application', backref='user', uselist=False, cascade="all, delete-orphan")
    certificate = db.relationship('Certificate', backref='user', uselist=False, cascade="all, delete-orphan")

class Certificate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), unique=True, nullable=False)
    graduation_year = db.Column(db.Integer, nullable=False)
    gpa = db.Column(db.Float, nullable=False)

class Application(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), unique=True, nullable=False)
    specialty_id = db.Column(db.Integer, db.ForeignKey('specialty.id'), nullable=False)
    submission_date = db.Column(db.String(20), nullable=False)
    needs_dorm = db.Column(db.String(5), nullable=False)
    has_privilege = db.Column(db.String(5), nullable=False, default='Нет')
    status = db.Column(db.String(50), nullable=False, default='Отправлено на проверку')
    comment = db.Column(db.Text, nullable=True, default='')

    specialty = db.relationship('Specialty', backref='applications')
# ==========================================================================
# ОСНОВНЫЕ МАРШРУТЫ САЙТА
# ==========================================================================

@app.route('/')
def index():
    return render_template('index.html', active_page='index')

@app.route('/about')
def about():
    return render_template('about.html', active_page='about')

@app.route('/specialties')
def specialties():
    specialties_sso = Specialty.query.filter_by(education_type='ССО').all()
    specialties_pto = Specialty.query.filter_by(education_type='ПТО').all()
    return render_template('specialties.html', specialties_sso=specialties_sso, specialties_pto=specialties_pto, active_page='specialties')

@app.route('/contacts', methods=['GET', 'POST'])
def contacts():
    if request.method == 'POST':
        email = request.form.get('email')
        subject = request.form.get('subject')
        message = request.form.get('message')
        if not email or not subject or not message:
            flash('Пожалуйста, заполните все поля формы!', 'error')
            return redirect(url_for('contacts'))
        flash(f'Ваше обращение по теме "{subject}" успешно принято приемной комиссией!', 'success')
        return redirect(url_for('contacts'))
    return render_template('contacts.html', active_page='contacts')

# ==========================================================================
# СИСТЕМА АВТЕНТИФИКАЦИИ И ЛИЧНЫЙ КАБИНЕТ
# ==========================================================================

@app.route('/account')
def account():
    if 'user_id' not in session:
        return render_template('auth.html', active_page='account')
    user = User.query.get(session['user_id'])
    all_specialties = Specialty.query.all()
    return render_template('dashboard.html', user=user, all_specialties=all_specialties, active_page='account')

@app.route('/register_page')
def register_page():
    if 'user_id' in session:
        return redirect(url_for('account'))
    return render_template('register.html', active_page='account')

@app.route('/register', methods=['POST'])
def register():
    fio = request.form.get('fio')
    passport = request.form.get('passport').strip().upper()
    password = request.form.get('password')
    if not fio or not passport or not password:
        flash('Заполните все регистрационные поля!', 'error')
        return redirect(url_for('register_page'))
    if User.query.filter_by(username=passport).first():
        flash('Абитуриент с такими паспортными данными уже зарегистрирован!', 'error')
        return redirect(url_for('register_page'))
    new_user = User(username=passport, fio=fio, password_hash=generate_password_hash(password), role='абитуриент')
    db.session.add(new_user)
    db.session.commit()
    flash('Регистрация успешно завершена! Теперь вы можете войти.', 'success')
    return redirect(url_for('account'))

@app.route('/login', methods=['POST'])
def login():
    username = request.form.get('username').strip()
    password = request.form.get('password')
    user = User.query.filter_by(username=username).first() or User.query.filter_by(username=username.upper()).first()
    if user and check_password_hash(user.password_hash, password):
        session['user_id'] = user.id
        session['role'] = user.role
        session['fio'] = user.fio
        flash('Успешный вход в систему!', 'success')
        return redirect(url_for('account'))
    flash('Неверный логин/паспорт или пароль!', 'error')
    return redirect(url_for('account'))

@app.route('/logout')
def logout():
    session.clear()
    flash('Вы вышли из учетной записи.', 'success')
    return redirect(url_for('account'))
# ==========================================================================
# ФУНКЦИОНАЛ АБИТУРИЕНТА (ПОДАЧА ЗАЯВЛЕНИЙ)
# ==========================================================================

@app.route('/submit_application', methods=['POST'])
def submit_application():
    if 'user_id' not in session or session.get('role') != 'абитуриент':
        return redirect(url_for('account'))
    specialty_id = request.form.get('specialty_id')
    graduation_year = request.form.get('graduation_year')
    gpa = request.form.get('gpa')
    needs_dorm = request.form.get('needs_dorm', 'Нет')
    has_privilege = request.form.get('has_privilege', 'Нет')
    today = datetime.date.today().strftime('%d.%m.%Y')

    cert = Certificate.query.filter_by(user_id=session['user_id']).first()
    if cert:
        cert.graduation_year = int(graduation_year)
        cert.gpa = float(gpa)
    else:
        db.session.add(Certificate(user_id=session['user_id'], graduation_year=int(graduation_year), gpa=float(gpa)))

    app_entry = Application.query.filter_by(user_id=session['user_id']).first()
    if app_entry:
        app_entry.specialty_id = int(specialty_id)
        app_entry.submission_date = today
        app_entry.needs_dorm = needs_dorm
        app_entry.has_privilege = has_privilege
        app_entry.status = 'Отправлено на проверку'
        app_entry.comment = ''
    else:
        db.session.add(Application(
            user_id=session['user_id'], 
            specialty_id=int(specialty_id), 
            submission_date=today, 
            needs_dorm=needs_dorm, 
            has_privilege=has_privilege,
            status='Отправлено на проверку',
            comment=''
        ))
    db.session.commit()
    flash('Ваше электронное заявление и данные аттестата успешно сохранены!', 'success')
    return redirect(url_for('account'))

# ==========================================================================
# АДМИНИСТРАТИВНЫЙ ИНТЕРФЕЙС (CRUD СПЕЦИАЛЬНОСТЕЙ + МОДЕРАЦИЯ ЗАЯВЛЕНИЙ)
# ==========================================================================

@app.route('/admin/manage_specialties')
def manage_specialties():
    if 'user_id' not in session or session.get('role') != 'admin':
        flash('Доступ запрещен!', 'error')
        return redirect(url_for('account'))
    all_specs = Specialty.query.order_by(Specialty.education_type.desc()).all()
    return render_template('manage_specialties.html', specialties=all_specs, active_page='account')

@app.route('/admin/review_applications')
def review_applications():
    if 'user_id' not in session or session.get('role') != 'admin':
        flash('Доступ запрещен!', 'error')
        return redirect(url_for('account'))
    all_apps = Application.query.all()
    return render_template('review_applications.html', apps=all_apps, active_page='account')

@app.route('/admin/moderate_application/<int:id>', methods=['POST'])
def moderate_application(id):
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('account'))
        
    app_entry = Application.query.get_or_404(id)
    action = request.form.get('action')
    comment = request.form.get('comment', '').strip()
    
    if action == 'approve':
        app_entry.status = 'Одобрено'
        app_entry.comment = comment if comment else 'Проверка пройдена успешно. Ждем вас в колледже.'
        flash(f'Заявление абитуриента {app_entry.user.fio} успешно одобрено!', 'success')
    elif action == 'reject':
        app_entry.status = 'Отклонено'
        app_entry.comment = comment if comment else 'Документы заполнены некорректно или содержат ошибки.'
        flash(f'Заявление абитуриента {app_entry.user.fio} отклонено.', 'error')
        
    db.session.commit()
    return redirect(url_for('review_applications'))

@app.route('/add_specialty', methods=['GET', 'POST'])
def add_specialty():
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('account'))
    if request.method == 'POST':
        specialty_name = request.form.get('specialty_name')
        admission_plan = request.form.get('admission_plan')
        qualification = request.form.get('qualification')
        study_duration = request.form.get('study_duration')
        education_type = request.form.get('education_type')
        if education_type not in ('ССО', 'ПТО'):
            flash('Ошибка: выберите тип образования ССО или ПТО.', 'error')
            return redirect(url_for('add_specialty'))
        specialty = Specialty(specialty_name=specialty_name, admission_plan=int(admission_plan) if admission_plan and admission_plan.isdigit() else 0, qualification=qualification, study_duration=study_duration, education_type=education_type)
        try:
            db.session.add(specialty)
            db.session.commit()
            flash('Специальность успешно добавлена!', 'success')
            return redirect(url_for('manage_specialties'))
        except Exception as error:
            db.session.rollback()
            return f"Произошла ошибка: {error}"
    return render_template('add_specialty.html', active_page='account')

@app.route('/edit_specialty/<int:id>', methods=['GET', 'POST'])
def edit_specialty(id):
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('account'))
    spec = Specialty.query.get_or_404(id)
    if request.method == 'POST':
        spec.specialty_name = request.form.get('specialty_name')
        spec.admission_plan = int(request.form.get('admission_plan', 0))
        spec.qualification = request.form.get('qualification')
        spec.study_duration = request.form.get('study_duration')
        spec.education_type = request.form.get('education_type')
        try:
            db.session.commit()
            flash('Изменения успешно сохранены!', 'success')
            return redirect(url_for('manage_specialties'))
        except Exception as error:
            db.session.rollback()
            return f"Ошибка обновления: {error}"
    return render_template('edit_specialty.html', specialty=spec, active_page='account')

@app.route('/delete_specialty/<int:id>', methods=['POST'])
def delete_specialty(id):
    if 'user_id' not in session or session.get('role') != 'admin':
        return redirect(url_for('account'))
    spec = Specialty.query.get_or_404(id)
    try:
        db.session.delete(spec)
        db.session.commit()
        flash('Специальность успешно удалена из базы.', 'success')
    except Exception as error:
        db.session.rollback()
        flash(f'Не удалось удалить запись: {error}', 'error')
    return redirect(url_for('manage_specialties'))

# ==========================================================================
# ИНИЦИАЛИЗАЦИЯ И УПРАВЛЕНИЕ СПИСКОМ СЕКРЕТАРЕЙ БЕЗ УДАЛЕНИЯ ДАННЫХ
# ==========================================================================
def update_database():
    db.create_all()
    inspector = inspect(db.engine)
    
    # Проверка и создание полей модерации в таблице заявлений
    columns = {column['name'] for column in inspector.get_columns('application')}
    with db.engine.begin() as connection:
        if 'status' not in columns:
            connection.execute(text("ALTER TABLE application ADD COLUMN status VARCHAR(50) NOT NULL DEFAULT 'Отправлено на проверку'"))
        if 'comment' not in columns:
            connection.execute(text("ALTER TABLE application ADD COLUMN comment TEXT DEFAULT ''"))
            
    # Проверка и создание квалификации в таблице специальностей
    spec_columns = {column['name'] for column in inspector.get_columns('specialty')}
    if 'qualification' not in spec_columns:
        with db.engine.begin() as connection:
            connection.execute(text("ALTER TABLE specialty ADD COLUMN qualification VARCHAR(150) NOT NULL DEFAULT ''"))
            
    # ВОТ СПИСОК, ГДЕ ТЫ МОЖЕШЬ МЕНЯТЬ ЛОГИНЫ, ФИО И ПАРОЛИ СЕКРЕТАРЕЙ:
    secretaries = [
        {"username": "admin", "fio": "Бартанович Алексей Маркович (Секретарь 1)", "password": "admin"},
        {"username": "admin2", "fio": "ЫЫ ЫЫ ЫЫ (Секретарь 2)", "password": "admin2"},
        {"username": "admin3", "fio": "Петров Дмитрий Игоревич (Секретарь 3)", "password": "admin3"},
        {"username": "admin4", "fio": "Ковалев Андрей Николаевич (Секретарь 4)", "password": "admin4"},
        ]
    
    # Умный код: сканирует твой список secretaries и принудительно обновляет данные в базе
    for sec in secretaries:
        existing_sec = User.query.filter_by(username=sec["username"]).first()
        if not existing_sec:
            # Если ты написал НОВЫЙ ЛОГИН, система автоматически создаст его в базе с твоим паролем
            new_admin = User(
                username=sec["username"],
                fio=sec["fio"],
                password_hash=generate_password_hash(sec["password"]),
                role='admin'
            )
            db.session.add(new_admin)
        else:
            # Если логин СТАРЫЙ, но ты изменил ему в списке пароль или ФИО, система принудительно их обновит!
            existing_sec.fio = sec["fio"]
            existing_sec.password_hash = generate_password_hash(sec["password"])
            existing_sec.role = 'admin'
            
    db.session.commit()


if __name__ == '__main__':
    with app.app_context():
        update_database()
    app.run(debug=True)
