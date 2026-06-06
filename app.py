import sqlite3
import hashlib
import os
from flask import Flask, request, render_template, redirect, url_for, session, send_file, g

app = Flask(__name__)
app.secret_key = 'secret-key-for-sessions'
DATABASE = 'database.db'
STORAGE_FOLDER = 'storage'
app.config['STORAGE_FOLDER'] = STORAGE_FOLDER
os.makedirs(STORAGE_FOLDER, exist_ok=True)

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    with app.app_context():
        db = get_db()
        cursor = db.cursor()
        cursor.executescript('''
            CREATE TABLE IF NOT EXISTS user (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                email TEXT
            );
            CREATE TABLE IF NOT EXISTS file (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                FOREIGN KEY (owner_id) REFERENCES user(id)
            );
        ''')
        cursor.execute("SELECT COUNT(*) FROM user")
        if cursor.fetchone()[0] == 0:
            cursor.execute("INSERT INTO user (username, password, email) VALUES (?, ?, ?)",
                           ('user1', hashlib.md5('pass'.encode()).hexdigest(), 'user1@test.com'))
            cursor.execute("INSERT INTO user (username, password, email) VALUES (?, ?, ?)",
                           ('user2', hashlib.md5('pass'.encode()).hexdigest(), 'user2@test.com'))
            cursor.execute("INSERT INTO user (username, password, email) VALUES (?, ?, ?)",
                           ('admin', hashlib.md5('adminpass'.encode()).hexdigest(), 'admin@example.com'))
        db.commit()

init_db()

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('files'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        email = request.form.get('email', '')
        hashed = hashlib.md5(password.encode()).hexdigest()
        db = get_db()
        try:
            db.execute("INSERT INTO user (username, password, email) VALUES (?, ?, ?)",
                       (username, hashed, email))
            db.commit()
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            return "Пользователь уже существует"
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        hashed = hashlib.md5(password.encode()).hexdigest()
        db = get_db()
        user = db.execute("SELECT * FROM user WHERE username = ? AND password = ?",
                          (username, hashed)).fetchone()
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('files'))
        else:
            return "Неверные учётные данные"
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/files')
def files():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    q = request.args.get('q', '')
    db = get_db()
    query = f"SELECT * FROM file WHERE owner_id = {user_id} AND filename LIKE '%{q}%'"
    files_list = db.execute(query).fetchall()
    return render_template('files.html', files=files_list, search=q)

@app.route('/upload', methods=['POST'])
def upload():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user_id = session['user_id']
    if 'file' not in request.files:
        return "Нет файла"
    file = request.files['file']
    if file.filename == '':
        return "Пустое имя"
    filename = file.filename
    user_folder = os.path.join(app.config['STORAGE_FOLDER'], str(user_id))
    os.makedirs(user_folder, exist_ok=True)
    save_path = os.path.join(user_folder, filename)
    file.save(save_path)
    db = get_db()
    db.execute("INSERT INTO file (owner_id, filename) VALUES (?, ?)", (user_id, filename))
    db.commit()
    return redirect(url_for('files'))

@app.route('/download/<int:file_id>')
def download(file_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    file_record = db.execute("SELECT * FROM file WHERE id = ?", (file_id,)).fetchone()
    if not file_record:
        return "Файл не найден"
    user_folder = os.path.join(app.config['STORAGE_FOLDER'], str(file_record['owner_id']))
    file_path = os.path.join(user_folder, file_record['filename'])
    return send_file(file_path, as_attachment=True)

@app.route('/delete/<int:file_id>')
def delete(file_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    file_record = db.execute("SELECT * FROM file WHERE id = ?", (file_id,)).fetchone()
    if not file_record:
        return "Файл не найден"
    user_folder = os.path.join(app.config['STORAGE_FOLDER'], str(file_record['owner_id']))
    file_path = os.path.join(user_folder, file_record['filename'])
    if os.path.exists(file_path):
        os.remove(file_path)
    db.execute("DELETE FROM file WHERE id = ?", (file_id,))
    db.commit()
    return redirect(url_for('files'))

@app.route('/admin')
def admin():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    files = db.execute("SELECT file.*, user.username FROM file JOIN user ON file.owner_id = user.id").fetchall()
    return render_template('admin.html', files=files)

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    total_files = db.execute("SELECT COUNT(*) FROM file WHERE owner_id = ?", (session['user_id'],)).fetchone()[0]
    total_size = db.execute("SELECT SUM(LENGTH(filename)) FROM file WHERE owner_id = ?", (session['user_id'],)).fetchone()[0] or 0
    shared = db.execute("SELECT COUNT(*) FROM shared_files WHERE owner_id = ?", (session['user_id'],)).fetchone()[0]
    favorites = db.execute("SELECT COUNT(*) FROM favorites WHERE user_id = ?", (session['user_id'],)).fetchone()[0]
    activities = db.execute("SELECT * FROM activity_log WHERE user_id = ? ORDER BY created_at DESC LIMIT 10", (session['user_id'],)).fetchall()
    stats = {
        'total_files': total_files,
        'total_size': round(total_size / 1024, 2),
        'shared_folders': shared,
        'favorites': favorites
    }
    return render_template('dashboard.html', stats=stats, activities=activities)

@app.route('/file/<int:file_id>')
def file_preview(file_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    file_record = db.execute("SELECT * FROM file WHERE id = ?", (file_id,)).fetchone()
    if not file_record:
        return "Файл не найден"
    user_folder = os.path.join(app.config['STORAGE_FOLDER'], str(file_record['owner_id']))
    file_path = os.path.join(user_folder, file_record['filename'])
    if os.path.exists(file_path) and file_record['filename'].endswith('.txt'):
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        return render_template('file_preview.html', filename=file_record['filename'], content=content)
    return send_file(file_path, as_attachment=True)

@app.route('/add_favorite/<int:file_id>')
def add_favorite(file_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    db.execute("INSERT OR IGNORE INTO favorites (user_id, file_id) VALUES (?, ?)", (session['user_id'], file_id))
    db.commit()
    return redirect(url_for('files'))

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)