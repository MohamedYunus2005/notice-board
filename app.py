from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory
import sqlite3
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
# The secret key is now retrieved from environment variables for security
app.secret_key = os.environ.get('SECRET_KEY', 'default_secret_key')
DATABASE = 'notices.db'
UPLOADS_FOLDER = 'static/uploads'  # Folder to save uploaded files
app.config['UPLOADS_FOLDER'] = UPLOADS_FOLDER

# Create the uploads folder if it doesn't exist
if not os.path.exists(UPLOADS_FOLDER):
    os.makedirs(UPLOADS_FOLDER)

def init_db():
    """Initializes the notices and seminar_events database tables if they don't exist."""
    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.cursor()
        # Updated notices table to store file_path and file_type
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS notices (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                department TEXT NOT NULL,
                is_management INTEGER DEFAULT 0,
                file_path TEXT,
                file_type TEXT
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS seminar_events (
                id INTEGER PRIMARY KEY,
                event_name TEXT NOT NULL,
                event_date TEXT NOT NULL,
                description TEXT NOT NULL
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS exam_schedules (
                id INTEGER PRIMARY KEY,
                exam_name TEXT NOT NULL,
                exam_date TEXT NOT NULL
            )
        ''')
        conn.commit()

@app.route('/')
def index():
    """Renders the main student dashboard with management notices and seminar events."""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM notices ORDER BY id DESC')
    all_notices = cursor.fetchall()
    
    cursor.execute('SELECT * FROM seminar_events ORDER BY event_date ASC')
    seminar_events = cursor.fetchall()

    cursor.execute('SELECT * FROM exam_schedules ORDER BY exam_date ASC')
    exam_schedules = cursor.fetchall()
    conn.close()
    
    management_notices = []
    department_notices = {}
    
    for notice in all_notices:
        department = notice[3]
        is_management = notice[4]
        
        if is_management:
            management_notices.append(notice)
        else:
            if department not in department_notices:
                department_notices[department] = []
            department_notices[department].append(notice)

    return render_template('index.html', management_notices=management_notices, department_notices=department_notices, seminar_events=seminar_events, exam_schedules=exam_schedules)

@app.route('/department/<dept_name>')
def department_page(dept_name):
    """Renders a specific department page with its notices."""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    # Now correctly fetching notices that match the department name
    cursor.execute('SELECT * FROM notices WHERE department = ? AND is_management = 0 ORDER BY id DESC', (dept_name.upper(),))
    dept_notices = cursor.fetchall()
    conn.close()
    
    department_names = {
        'cse': 'Computer Science Engineering',
        'eee': 'Electrical and Electronics Engineering',
        'mech': 'Mechanical Engineering',
        'civil': 'Civil Engineering',
        'it': 'Information Technology',
        'mba': 'Master of Business Administration',
        'ece': 'Electronics & Communication Engineering',
        'textile_chemistry': 'Textile Chemistry',
        'textile_technology': 'Textile Technology',
        'mca': 'Master of Computer Applications',
        'petrochemical': 'Petrochemical Engineering',
    }
    
    return render_template('department_template.html', 
                           full_dept_name=department_names.get(dept_name, dept_name.title()), 
                           notices=dept_notices)

@app.route('/admin_login')
def admin_login():
    """Renders the admin login page."""
    return render_template('admin_login.html')

@app.route('/login', methods=['POST'])
def login():
    """Handles admin login and sets a session variable upon success."""
    username = request.form['username']
    password = request.form['password']
    
    if username == 'admin' and password == '12082005dharani':
        session['logged_in'] = True
        return redirect(url_for('admin_panel'))
    else:
        return render_template('admin_login.html', error='Invalid username or password.')

@app.route('/admin')
def admin_panel():
    """Renders the admin panel, protected by a login check."""
    if not session.get('logged_in'):
        return redirect(url_for('admin_login'))
        
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM notices ORDER BY id DESC')
    notices = cursor.fetchall()
    cursor.execute('SELECT * FROM seminar_events ORDER BY event_date ASC')
    seminar_events = cursor.fetchall()
    cursor.execute('SELECT * FROM exam_schedules ORDER BY exam_date ASC')
    exam_schedules = cursor.fetchall()
    conn.close()
    
    departments = ["CSE", "EEE", "MECH", "CIVIL", "IT", "MBA", "ECE", "TEXTILE CHEMISTRY", "TEXTILE TECHNOLOGY", "MCA", "PETROCHEMICAL ENGINEERING", "Management"]
    return render_template('admin.html', notices=notices, departments=departments, seminar_events=seminar_events, exam_schedules=exam_schedules)

@app.route('/add_notice', methods=['POST'])
def add_notice():
    """Handles adding a new notice with an optional image."""
    if not session.get('logged_in'):
        return redirect(url_for('admin_login'))
        
    title = request.form['title']
    content = request.form['content']
    department = request.form['department']
    is_management = 1 if department == 'Management' else 0
    file_path = None
    file_type = None

    if 'media_file' in request.files:
        file = request.files['media_file']
        if file.filename != '':
            filename = secure_filename(file.filename)
            file_extension = filename.split('.')[-1].lower()
            if file_extension in ['jpg', 'jpeg', 'png', 'gif', 'pdf']:
                file.save(os.path.join(app.config['UPLOADS_FOLDER'], filename))
                file_path = filename
                file_type = 'image' if file_extension != 'pdf' else 'pdf'
            elif file_extension in ['mp3', 'wav', 'ogg']:
                file.save(os.path.join(app.config['UPLOADS_FOLDER'], filename))
                file_path = filename
                file_type = 'audio'

    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO notices (title, content, department, is_management, file_path, file_type) VALUES (?, ?, ?, ?, ?, ?)',
        (title, content, department, is_management, file_path, file_type)
    )
    conn.commit()
    conn.close()
    return redirect(url_for('admin_panel'))

@app.route('/add_seminar_event', methods=['GET', 'POST'])
def add_seminar_event():
    """Handles adding a new seminar event to the database, requires admin login."""
    if not session.get('logged_in'):
        return redirect(url_for('admin_login'))
    
    if request.method == 'POST':
        event_name = request.form['event_name']
        event_date = request.form['event_date']
        description = request.form['description']
        
        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO seminar_events (event_name, event_date, description) VALUES (?, ?, ?)',
            (event_name, event_date, description)
        )
        conn.commit()
        conn.close()
        return redirect(url_for('admin_panel'))
    else:
        return "Please use the admin page to add seminar events.", 405

@app.route('/add_exam_schedule', methods=['GET', 'POST'])
def add_exam_schedule():
    """Handles adding a new exam schedule to the database, requires admin login."""
    if not session.get('logged_in'):
        return redirect(url_for('admin_login'))

    if request.method == 'POST':
        exam_name = request.form['exam_name']
        exam_date = request.form['exam_date']

        conn = sqlite3.connect(DATABASE)
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO exam_schedules (exam_name, exam_date) VALUES (?, ?)',
            (exam_name, exam_date)
        )
        conn.commit()
        conn.close()
        return redirect(url_for('admin_panel'))
    else:
        return "Please use the admin page to add exam schedules.", 405


@app.route('/delete_notice/<int:id>')
def delete_notice(id):
    """Deletes a notice from the database, requires admin login."""
    if not session.get('logged_in'):
        return redirect(url_for('admin_login'))
        
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('SELECT file_path FROM notices WHERE id = ?', (id,))
    file_path = cursor.fetchone()[0]
    if file_path:
        filepath = os.path.join(app.config['UPLOADS_FOLDER'], file_path)
        if os.path.exists(filepath):
            os.remove(filepath)
    
    cursor.execute('DELETE FROM notices WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_panel'))

@app.route('/delete_seminar_event/<int:id>')
def delete_seminar_event(id):
    """Deletes a seminar event from the database, requires admin login."""
    if not session.get('logged_in'):
        return redirect(url_for('admin_login'))
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM seminar_events WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_panel'))

@app.route('/delete_exam_schedule/<int:id>')
def delete_exam_schedule(id):
    """Deletes an exam schedule from the database, requires admin login."""
    if not session.get('logged_in'):
        return redirect(url_for('admin_login'))
    
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM exam_schedules WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    return redirect(url_for('admin_panel'))

@app.route('/logout')
def logout():
    """Logs the admin out by clearing the session."""
    session.pop('logged_in', None)
    return redirect(url_for('index'))

@app.route('/manifest.json')
def serve_manifest():
    return send_from_directory(app.static_folder, 'manifest.json', mimetype='application/manifest+json')

@app.route('/service-worker.js')
def serve_service_worker():
    return send_from_directory(app.static_folder, 'service-worker.js', mimetype='application/javascript')

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', debug=True)