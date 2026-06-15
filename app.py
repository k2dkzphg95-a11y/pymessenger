from flask import Flask, render_template, request, send_from_directory
from flask_socketio import SocketIO, emit
import sqlite3
from datetime import datetime
import os  # <-- Добавлено для получения порта от Railway

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

DB_NAME = "chat.db"

def init_db():
    """Создает таблицу для сообщений, если её еще нет"""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            text TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

# Инициализируем БД при запуске
init_db()

def get_db_connection():
    """Вспомогательная функция для подключения к БД"""
    conn = sqlite3.connect(DB_NAME)
    return conn

@app.route('/')
def index():
    return render_template('index.html')

# ==========================================
# МАРШРУТЫ ДЛЯ PWA
# ==========================================
@app.route('/manifest.json')
def manifest():
    return send_from_directory('templates', 'manifest.json')

@app.route('/service-worker.js')
def service_worker():
    return send_from_directory('templates', 'service-worker.js')

# ==========================================
# WEBSOCKET ОБРАБОТЧИКИ
# ==========================================
@socketio.on('connect')
def handle_connect():
    print("Новый пользователь подключился!")
    conn = get_db_connection()
    
    cursor = conn.execute('SELECT username, text, timestamp FROM messages ORDER BY id DESC LIMIT 50')
    columns = [column[0] for column in cursor.description]
    messages = [dict(zip(columns, row)) for row in cursor.fetchall()]
    conn.close()
    
    messages = list(reversed(messages))
    emit('load_history', messages)

@socketio.on('send_message')
def handle_message(data):
    """Принимает сообщение, сохраняет в БД и рассылает всем"""
    username = data.get('username', 'Аноним')
    text = data.get('text', '')
    
    if text.strip():
        conn = get_db_connection()
        conn.execute('INSERT INTO messages (username, text) VALUES (?, ?)', (username, text))
        conn.commit()
        
        cursor = conn.execute('SELECT username, text, timestamp FROM messages ORDER BY id DESC LIMIT 1')
        columns = [column[0] for column in cursor.description]
        new_msg = dict(zip(columns, cursor.fetchone()))
        conn.close()
        
        emit('new_message', {
            'username': new_msg['username'],
            'text': new_msg['text'],
            'timestamp': new_msg['timestamp']
        }, broadcast=True)

# ==========================================
# ЗАПУСК СЕРВЕРА (Оптимизировано для Railway)
# ==========================================
if __name__ == '__main__':
    # Берем порт из настроек Railway, или 5000 по умолчанию для локальной разработки
    port = int(os.environ.get('PORT', 5000))
    
    # host='0.0.0.0' обязателен для работы на внешних серверах (Railway)
    # debug=False важен для стабильной работы в интернете (продакшен)
    socketio.run(app, host='0.0.0.0', port=port, debug=False)