from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file
from db import get_db_connection
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config.from_pyfile('config.py')


@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')

        if not email or not password:
            flash('Email and password are required', 'warning')
            return render_template('login.html')

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email=%s and password=%s", (email,password))
        user = cursor.fetchone()

        if user:
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            cursor.close()
            conn.close()
            flash('Logged in successfully', 'success')
            return redirect(url_for('dashboard'))
        else:
            cursor.close()
            conn.close()
            flash('Invalid email or password', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out', 'info')
    return redirect(url_for('index'))


@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')

        # basic server-side validation
        if not name or not email or not password:
            flash('Name, email and password are required', 'warning')
            return render_template('register.html')

        if len(password) < 8:
            flash('Password must be at least 8 characters', 'warning')
            return render_template('register.html')

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
        existing = cursor.fetchone()
        if existing:
            cursor.close()
            conn.close()
            flash('An account with that email already exists', 'warning')
            return render_template('register.html')

        # hashed = generate_password_hash(password)
        cursor2 = conn.cursor()
        cursor2.execute("INSERT INTO users (name, email, password) VALUES (%s, %s, %s)", (name, email, password))
        conn.commit()
        cursor2.close()
        cursor.close()
        conn.close()

        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT COUNT(*) AS total_logs FROM logs WHERE user_id=%s", (session['user_id'],))
    stats = cursor.fetchone()

    # monthly counts for last 6 months
    cursor.execute("""
        SELECT DATE_FORMAT(date, '%%Y-%%m') AS month, COUNT(*) AS cnt
        FROM logs
        WHERE user_id=%s
        GROUP BY month
        ORDER BY month DESC
        LIMIT 6
    """, (session['user_id'],))
    monthly = cursor.fetchall()
    monthly.reverse()  # chronological order
    months = [row['month'] for row in monthly]
    counts = [row['cnt'] for row in monthly]

    # recent logs
    cursor.execute("SELECT id, title, date FROM logs WHERE user_id=%s ORDER BY date DESC LIMIT 5", (session['user_id'],))
    recent_logs = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template('dashboard.html', stats=stats, months=months, counts=counts, recent_logs=recent_logs)


@app.route('/logs')
def logs_list():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM logs WHERE user_id=%s ORDER BY date DESC", (session['user_id'],))
    logs = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template('logs_list.html', logs=logs)


@app.route('/reports', methods=['GET','POST'])
def reports():
    """Simple reports page: filter logs by date range, show totals, and allow CSV download."""
    if 'user_id' not in session:
        return redirect(url_for('login'))

    import datetime, io, csv

    # default date range: last 30 days
    today = datetime.date.today()
    default_start = (today - datetime.timedelta(days=30)).isoformat()
    default_end = today.isoformat()

    start = request.form.get('start') or request.args.get('start') or default_start
    end = request.form.get('end') or request.args.get('end') or default_end

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM logs WHERE user_id=%s AND date BETWEEN %s AND %s ORDER BY date DESC", (session['user_id'], start, end))
    logs = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) AS total FROM logs WHERE user_id=%s AND date BETWEEN %s AND %s", (session['user_id'], start, end))
    total_row = cursor.fetchone()
    total = total_row['total'] if total_row else 0

    cursor.close()
    conn.close()

    # If user requested download, generate CSV
    if request.method == 'POST' and request.form.get('download'):
        si = io.StringIO()
        cw = csv.writer(si)
        cw.writerow(['id', 'date', 'title', 'description'])
        for l in logs:
            cw.writerow([l.get('id'), l.get('date'), l.get('title'), l.get('description')])
        output = io.BytesIO()
        output.write(si.getvalue().encode('utf-8'))
        output.seek(0)
        filename = f'report_{start}_{end}.csv'
        return send_file(output, as_attachment=True, download_name=filename, mimetype='text/csv')

    return render_template('reports.html', logs=logs, total=total, start=start, end=end)


@app.route('/logs/add', methods=['GET', 'POST'])
@app.route('/logs/<int:log_id>/edit', methods=['GET', 'POST'])
def log_form(log_id=None):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    log = None
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if log_id:
        cursor.execute("SELECT * FROM logs WHERE id=%s AND user_id=%s", (log_id, session['user_id']))
        log = cursor.fetchone()

    if request.method == 'POST':
        date = request.form.get('date')
        title = request.form.get('title')
        description = request.form.get('description')

        if log_id and log:
            cursor.execute("UPDATE logs SET date=%s, title=%s, description=%s WHERE id=%s AND user_id=%s",
                           (date, title, description, log_id, session['user_id']))
            flash('Log updated successfully', 'success')
        else:
            cursor.execute("INSERT INTO logs (user_id, date, title, description) VALUES (%s, %s, %s, %s)",
                           (session['user_id'], date, title, description))
            flash('Log created successfully', 'success')

        conn.commit()
        cursor.close()
        conn.close()
        return redirect(url_for('logs_list'))

    cursor.close()
    conn.close()

    return render_template('log_form.html', log=log)


@app.route('/logs/<int:log_id>')
def log_view(log_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM logs WHERE id=%s AND user_id=%s", (log_id, session['user_id']))
    log = cursor.fetchone()
    cursor.close()
    conn.close()

    if not log:
        flash('Log not found', 'warning')
        return redirect(url_for('logs_list'))

    return render_template('log_view.html', log=log)


@app.route('/logs/<int:log_id>/delete', methods=['POST'])
def log_delete(log_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM logs WHERE id=%s AND user_id=%s", (log_id, session['user_id']))
    conn.commit()
    cursor.close()
    conn.close()

    flash('Log deleted', 'info')
    return redirect(url_for('logs_list'))


@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id=%s", (session['user_id'],))
    user = cursor.fetchone()

    if request.method == 'POST':
        name = request.form.get('name')
        cursor2 = conn.cursor()
        cursor2.execute("UPDATE users SET name=%s WHERE id=%s", (name, session['user_id']))
        conn.commit()
        cursor2.close()
        flash('Profile updated', 'success')
        session['user_name'] = name

    cursor.close()
    conn.close()

    return render_template('profile.html', user=user)


@app.route('/about')
def about():
    # About page is public (accessible from landing page)
    return render_template('about.html')


@app.route('/team')
def team():
    # Team page (public)
    return render_template('team.html')


@app.route('/contact', methods=['GET','POST'])
def contact():
    # Public contact page with a form
    if request.method == 'POST':
        name = request.form.get('name','').strip()
        email = request.form.get('email','').strip()
        subject = request.form.get('subject','').strip()
        message = request.form.get('message','').strip()

        if not name or not email or not message:
            flash('Name, email and message are required', 'warning')
            return render_template('contact.html', name=name, email=email, subject=subject, message=message)

        # Save submission to CSV for now
        import csv, os, datetime
        file_path = 'contacts.csv'
        exists = os.path.exists(file_path)
        with open(file_path, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not exists:
                writer.writerow(['timestamp','name','email','subject','message'])
            writer.writerow([datetime.datetime.utcnow().isoformat(), name, email, subject, message])

        flash('Thank you — your message has been received. We will get back to you shortly.', 'success')
        return redirect(url_for('contact'))

    return render_template('contact.html')


if __name__ == '__main__':
    app.run(debug=True)
