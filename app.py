import os
import sqlite3
from flask import Flask, render_template, redirect, url_for, session, flash, request, abort
from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, PasswordField
from wtforms.validators import DataRequired, Email, Length

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-very-secure-secret-key-123456'
DB_PATH = 'app.db'
# 1. 找到原本引入 Flask 的地方，補上 CSRFProtect
from flask import Flask, render_template, redirect, url_for, session, flash, request, abort
from flask_wtf import FlaskForm
from flask_wtf.csrf import CSRFProtect  # <-- 新增這行

from wtforms import StringField, SubmitField, PasswordField
from wtforms.validators import DataRequired, Email, Length

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-very-secure-secret-key-123456'
DB_PATH = 'app.db'

# 2. 在 app 下方初始化 CSRF 保護機制
csrf = CSRFProtect(app)  # <-- 新增這行

# ==========================================
# 後面的程式碼（LoginForm、CustomerForm...）都保持不變
# ==========================================

# ==========================================
# 表單類別定義 (Flask-WTF)
# ==========================================
class LoginForm(FlaskForm):
    username = StringField('帳號', validators=[DataRequired('請輸入帳號')])
    password = PasswordField('密碼', validators=[DataRequired('請輸入密碼')])
    submit = SubmitField('登入')

class CustomerForm(FlaskForm):
    cid = StringField('客戶編號', validators=[
        DataRequired('客戶編號必填'), 
        Length(3, 10, message='客戶編號長度需為 3~10 字元')
    ])
    cname = StringField('客戶姓名', validators=[DataRequired('姓名必填')])
    email = StringField('電子郵件', validators=[
        DataRequired('Email 必填'), 
        Email('請輸入有效的 Email 格式')
    ])
    phone = StringField('聯絡電話', validators=[
        DataRequired('電話必填'), 
        Length(10, 10, message='電話必須為 10 碼')
    ])
    address = StringField('地址')
    submit = SubmitField('儲存')

# ==========================================
# 資料庫輔助函式與初始化
# ==========================================
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # 允許透過欄位名稱存取資料
    return conn

def init_db():
    conn = get_db_connection()
    try:
        with conn:
            conn.execute('''
                CREATE TABLE IF NOT EXISTS customer (
                    cid TEXT PRIMARY KEY,
                    cname TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    phone TEXT NOT NULL,
                    address TEXT
                );
            ''')
    finally:
        conn.close()

init_db()

# ==========================================
# 權限保護裝飾器 (Decorator)
# ==========================================
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            flash('請先登入系統。', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# ==========================================
# 路由控制 (Routes)
# ==========================================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user' in session:
        return redirect(url_for('customer_list'))
        
    form = LoginForm()
    if form.validate_on_submit():
        # 內建預設管理員驗證
        if form.username.data == 'admin' and form.password.data == 'admin123':
            session['user'] = form.username.data
            flash('登入成功！', 'success')
            return redirect(url_for('customer_list'))
        else:
            flash('帳號或密碼錯誤。', 'error')
            
    return render_template('login.html', form=form)

@app.route('/logout')
def logout():
    session.pop('user', None)
    flash('您已成功登出。', 'success')
    return redirect(url_for('login'))

@app.route('/customers')
@login_required
def customer_list():
    conn = get_db_connection()
    try:
        customers = conn.execute('SELECT * FROM customer').fetchall()
    finally:
        conn.close()
    return render_template('customers.html', customers=customers)

@app.route('/customer/add', methods=['GET', 'POST'])
@login_required
def customer_add():
    form = CustomerForm()
    if form.validate_on_submit():
        conn = get_db_connection()
        try:
            with conn:
                conn.execute(
                    'INSERT INTO customer (cid, cname, email, phone, address) VALUES (?, ?, ?, ?, ?)',
                    (form.cid.data, form.cname.data, form.email.data, form.phone.data, form.address.data)
                )
            flash('客戶新增成功！', 'success')
            return redirect(url_for('customer_list'))
        except sqlite3.IntegrityError:
            flash('客戶編號或 Email 已存在，請重新輸入。', 'error')
        finally:
            conn.close()
            
    return render_template('customer_form.html', form=form, title="新增客戶", is_edit=False)

@app.route('/customer/<cid>/edit', methods=['GET', 'POST'])
@login_required
def customer_edit(cid):
    form = CustomerForm()
    
    if request.method == 'GET':
        conn = get_db_connection()
        try:
            row = conn.execute('SELECT * FROM customer WHERE cid = ?', (cid,)).fetchone()
            if row is None:
                abort(404)
            # 將資料庫資料帶入表單中
            form.cid.data = row['cid']
            form.cname.data = row['cname']
            form.email.data = row['email']
            form.phone.data = row['phone']
            form.address.data = row['address']
        finally:
            conn.close()

    elif form.validate_on_submit():
        conn = get_db_connection()
        try:
            with conn:
                conn.execute(
                    'UPDATE customer SET cname = ?, email = ?, phone = ?, address = ? WHERE cid = ?',
                    (form.cname.data, form.email.data, form.phone.data, form.address.data, cid)
                )
            flash('客戶資料更新成功！', 'success')
            return redirect(url_for('customer_list'))
        except sqlite3.IntegrityError:
            flash('更新失敗：Email 已被其他客戶使用。', 'error')
        finally:
            conn.close()

    return render_template('customer_form.html', form=form, title="編輯客戶", is_edit=True)

@app.route('/customer/<cid>/delete', methods=['POST'])
@login_required
def customer_delete(cid):
    conn = get_db_connection()
    try:
        with conn:
            conn.execute('DELETE FROM customer WHERE cid = ?', (cid,))
        flash('客戶資料已成功刪除。', 'success')
    finally:
        conn.close()
    return redirect(url_for('customer_list'))

if __name__ == '__main__':
    app.run(debug=True)