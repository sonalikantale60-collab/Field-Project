# Simple E-LogBook (Flask + MySQL)

Basic CRUD E-LogBook using Flask, MySQL, HTML, CSS, JS.

## Setup

1. Create virtual env (optional but recommended)

```bash
python -m venv venv
venv\Scripts\activate
```

2. Install dependencies

```bash
pip install -r requirements.txt
```

3. Create MySQL database and tables

```sql
CREATE DATABASE elogbook_db CHARACTER SET utf8mb4;
USE fpelogbook;

CREATE TABLE users (
    id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    password VARCHAR(100) NOT NULL
);

CREATE TABLE logs (
    id INT PRIMARY KEY AUTO_INCREMENT,
    user_id INT NOT NULL,
    date DATE NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
```

4. Configure MySQL in `config.py`

```python
MYSQL_HOST = 'localhost'
MYSQL_USER = 'root'
MYSQL_PASSWORD = 'your_mysql_password'
MYSQL_DATABASE = 'elogbook_db'
```

5. Run the app

```bash
python app.py
```

Open http://127.0.0.1:5000 in browser.
