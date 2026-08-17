from flask import Flask, render_template, jsonify, request, send_from_directory
from datetime import datetime
import logging
import os
import json
import psycopg2
import psycopg2.extras
from werkzeug.utils import secure_filename
import hashlib
import functools

# ==========================================================
# Инициализация приложения
# ==========================================================
app = Flask(__name__, 
            static_folder='static',
            template_folder='templates')

# ==========================================================
# Конфигурация приложения
# ==========================================================
app.config['SECRET_KEY'] = 'elegance-salon-secret-key-2025'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

# ==========================================================
# Настройка логгирования
# ==========================================================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('elegance.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ==========================================================
# Конфигурация базы данных
# ==========================================================
DB_CONFIG = {
    'host': 'your_host_address',
    'port': 5432,
    'database': 'your_database_name',
    'user': 'your_username',
    'password': 'your_password'
}


# ==========================================================
# Подключение к базе данных
# ==========================================================
def get_db_connection():
    """Получить соединение с PostgreSQL"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        logger.error(f"Ошибка подключения к БД: {e}")
        return None

# ==========================================================
# Инициализация базы данных
# ==========================================================
def init_database():
    """Создание таблиц если их нет"""
    conn = get_db_connection()
    if not conn:
        logger.error("Не удалось подключиться к БД")
        return False
    
    try:
        cur = conn.cursor()
        
        # Таблица пользователей
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                phone VARCHAR(20) UNIQUE NOT NULL,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(100),
                password VARCHAR(255),
                is_admin BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Таблица администраторов
        cur.execute("""
            CREATE TABLE IF NOT EXISTS admins (
                id SERIAL PRIMARY KEY,
                login VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                name VARCHAR(100) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Таблица мастеров
        cur.execute("""
            CREATE TABLE IF NOT EXISTS masters (
                id INTEGER PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                position VARCHAR(100),
                experience VARCHAR(50),
                specialties TEXT[],
                photo VARCHAR(255),
                instagram VARCHAR(100),
                telegram VARCHAR(100)
            )
        """)
        
        # Таблица услуг
        cur.execute("""
            CREATE TABLE IF NOT EXISTS services (
                id SERIAL PRIMARY KEY,
                service_id INTEGER UNIQUE NOT NULL,
                name VARCHAR(200) NOT NULL,
                description TEXT,
                price INTEGER,
                duration_minutes INTEGER,
                subcategory VARCHAR(100),
                category VARCHAR(50) NOT NULL
            )
        """)
        
        # Таблица записей
        cur.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id SERIAL PRIMARY KEY,
                booking_id INTEGER UNIQUE,
                user_id INTEGER REFERENCES users(id),
                name VARCHAR(100) NOT NULL,
                phone VARCHAR(20) NOT NULL,
                email VARCHAR(100),
                service_id INTEGER,
                service_name VARCHAR(200),
                service_price INTEGER,
                master_id INTEGER,
                master_name VARCHAR(100),
                booking_date DATE NOT NULL,
                booking_time TIME NOT NULL,
                message TEXT,
                status VARCHAR(20) DEFAULT 'new',
                review_text TEXT,
                review_rating INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Таблица отзывов
        cur.execute("""
            CREATE TABLE IF NOT EXISTS reviews (
                id SERIAL PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                text TEXT NOT NULL,
                rating INTEGER CHECK (rating >= 1 AND rating <= 5),
                service VARCHAR(50),
                master_id INTEGER,
                review_date DATE
            )
        """)
        
        conn.commit()
        logger.info("База данных инициализирована успешно")
        
        # Загружаем начальные данные
        load_initial_data(cur)
        conn.commit()
        
        cur.close()
        conn.close()
        return True
        
    except Exception as e:
        logger.error(f"Ошибка инициализации БД: {e}")
        conn.rollback()
        conn.close()
        return False

# ==========================================================
# Загрузка начальных данных
# ==========================================================
def load_initial_data(cur):
    """Загрузка начальных данных если таблицы пустые"""
    
    # Проверяем есть ли данные в таблице мастеров
    cur.execute("SELECT COUNT(*) FROM masters")
    count = cur.fetchone()[0]
    
    if count == 0:
        logger.info("Загрузка начальных данных...")
        
        # Данные мастеров
        masters_data = [
            (1, "Влада Арлеевская", "Топ-стилист, колорист", "15 лет", ["hairstyle", "cosmetology"], "vladusya.png", "#", "#"),
            (2, "Руслана Вертьянова", "Стилист-универсал", "10 лет", ["hairstyle"], "ruslana.jpg", "#", "#"),
            (3, "Елизавета Попова", "Колорист-технолог", "12 лет", ["hairstyle"], "elizaveta.jpg", "#", "#"),
            (4, "Мария Нестерова", "Мастер маникюра и педикюра", "8 лет", ["manicure", "pedicure"], "mariya.jpg", "#", "#"),
            (5, "Елена Прекрасная", "Нейл-дизайнер", "6 лет", ["manicure"], "elena.jpg", "#", "#"),
            (6, "Ульяна Чаматова", "Топ-мастер перманента", "10 лет", ["permanent"], "ulyadazzl.png", "#", "#"),
            (7, "Ольга Вечная", "Мастер перманента", "14 лет", ["permanent"], "olga.png", "#", "#"),
            (8, "Ангелина Дмитриева", "Массажист, косметолог", "12 лет", ["massage", "cosmetology"], "galchonak.png", "#", "#"),
            (9, "Дмитрий Сила", "Специалист по массажу", "9 лет", ["massage"], "dmitryi.jpg", "#", "#"),
            (10, "Янг Прия", "Мастер восточных практик", "18 лет", ["massage"], "yung.png", "#", "#"),
            (11, "Вероника Ваньченко", "Визажист, массажист", "8 лет", ["cosmetology", "massage"], "veronichka.png", "#", "#"),
            (12, "Кристина Филимонова", "Специалист по бровям", "7 лет", ["cosmetology"], "kristina.png", "#", "#")
        ]
        
        for master in masters_data:
            cur.execute("""
                INSERT INTO masters (id, name, position, experience, specialties, photo, instagram, telegram)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, master)
        
        # Данные услуг
        services_data = [
            (1, "Женская стрижка", "Стрижка и укладка любой сложности", 3500, 60, "Стрижки", "hairstyle"),
            (2, "Мужская стрижка", "Стрижка машинкой и ножницами", 2500, 45, "Стрижки", "hairstyle"),
            (3, "Детская стрижка", "Стрижка для детей до 12 лет", 2000, 40, "Стрижки", "hairstyle"),
            (4, "Стрижка каре", "Классическое или градуированное каре", 3500, 60, "Стрижки", "hairstyle"),
            (5, "Стрижка каскад", "Многослойная стрижка на любую длину", 3700, 60, "Стрижки", "hairstyle"),
            (6, "Стрижка пикси", "Короткая женская стрижка", 3300, 50, "Стрижки", "hairstyle"),
            (7, "Стрижка боб-каре", "Удлиненное каре с четкой формой", 3600, 60, "Стрижки", "hairstyle"),
            (8, "Окрашивание в один тон", "Классическое окрашивание", 5000, 120, "Окрашивание", "hairstyle"),
            (9, "Тонирование волос", "Оттеночное тонирование", 3500, 60, "Окрашивание", "hairstyle"),
            (10, "Мелирование", "Классическое мелирование", 6000, 150, "Окрашивание", "hairstyle"),
            (11, "Балаяж", "Плавный переход цвета", 7000, 180, "Окрашивание", "hairstyle"),
            (12, "Шатуш", "Эффект выгоревших волос", 6500, 150, "Окрашивание", "hairstyle"),
            (13, "Омбре", "Горизонтальное растяжение цвета", 6500, 150, "Окрашивание", "hairstyle"),
            (14, "AirTouch", "Сложное окрашивание с выдувом", 9000, 240, "Окрашивание", "hairstyle"),
            (15, "Вечерняя укладка", "Праздничная укладка", 4000, 60, "Укладки", "hairstyle"),
            (16, "Свадебная прическа", "Свадебная укладка + репетиция", 5500, 90, "Укладки", "hairstyle"),
            (17, "Укладка феном", "Объемная укладка брашингом", 3000, 45, "Укладки", "hairstyle"),
            (18, "Выпрямление волос", "Выпрямление утюжком", 2800, 45, "Укладки", "hairstyle"),
            (19, "Локоны и кудри", "Завивка на плойку или бигуди", 3500, 60, "Укладки", "hairstyle"),
            (20, "Лечение волос", "Восстанавливающие процедуры", 4500, 90, "Уход", "hairstyle"),
            (21, "Ламинирование волос", "Уход с эффектом ламинирования", 5000, 90, "Уход", "hairstyle"),
            (22, "Ботокс для волос", "Интенсивное восстановление", 5500, 120, "Уход", "hairstyle"),
            (23, "Классический маникюр", "Обрезной маникюр", 2500, 60, "Маникюр", "manicure"),
            (24, "Аппаратный маникюр", "Маникюр аппаратом", 3000, 75, "Маникюр", "manicure"),
            (25, "Комбинированный маникюр", "Сочетание техник", 2800, 70, "Маникюр", "manicure"),
            (26, "Покрытие гель-лак", "Стойкое покрытие", 2000, 45, "Покрытие", "manicure"),
            (27, "Дизайн ногтей", "Художественная роспись", 500, 20, "Дизайн", "manicure"),
            (28, "Наращивание ногтей", "Акригель или гель", 4000, 120, "Наращивание", "manicure"),
            (29, "Классический педикюр", "Обрезной педикюр", 3500, 90, "Педикюр", "pedicure"),
            (30, "Аппаратный педикюр", "Педикюр аппаратом", 4000, 105, "Педикюр", "pedicure"),
            (31, "SPA-педикюр", "С уходовыми процедурами", 4500, 120, "SPA", "pedicure"),
            (32, "Покрытие гель-лак (педикюр)", "Стойкое покрытие для ног", 2500, 60, "Покрытие", "pedicure"),
            (33, "Классический массаж спины", "Расслабляющий массаж", 3500, 60, "Классический", "massage"),
            (34, "Общий массаж тела", "Полный массаж всего тела", 5000, 90, "Классический", "massage"),
            (35, "Антицеллюлитный массаж", "Коррекция фигуры", 4000, 60, "Антицеллюлитный", "massage"),
            (36, "Массаж лица", "Косметический массаж лица", 3000, 45, "Массаж лица", "massage"),
            (37, "Скульптурный массаж лица", "Моделирующий массаж", 4000, 60, "Массаж лица", "massage"),
            (38, "Kobido массаж", "Японский лифтинг-массаж", 4500, 60, "Массаж лица", "massage"),
            (39, "Спортивный массаж", "Восстановительный массаж", 3800, 60, "Спортивный", "massage"),
            (40, "Тайский массаж", "Традиционный тайский массаж", 4500, 90, "Восточные практики", "massage"),
            (41, "Стоун-терапия", "Массаж горячими камнями", 5000, 90, "Восточные практики", "massage"),
            (42, "Ультразвуковая чистка лица", "Глубокая чистка", 4000, 60, "Чистка лица", "cosmetology"),
            (43, "Комбинированная чистка", "Механическая + ультразвук", 5000, 90, "Чистка лица", "cosmetology"),
            (44, "Биоревитализация", "Инъекционное увлажнение", 12000, 60, "Инъекционная", "cosmetology"),
            (45, "Мезотерапия лица", "Коктейли для лица", 10000, 60, "Инъекционная", "cosmetology"),
            (46, "Контурная пластика губ", "Коррекция объема губ", 15000, 45, "Инъекционная", "cosmetology"),
            (47, "Ботулинотерапия", "Коррекция морщин", 8000, 30, "Инъекционная", "cosmetology"),
            (48, "Пилинги", "Химические пилинги", 5000, 60, "Пилинги", "cosmetology"),
            (49, "Коррекция бровей", "Моделирование бровей", 1500, 30, "Брови", "cosmetology"),
            (50, "Окрашивание бровей", "Краска или хна", 1500, 30, "Брови", "cosmetology"),
            (51, "Ламинирование бровей", "Укладка и укрепление", 2500, 45, "Брови", "cosmetology"),
            (52, "Ламинирование ресниц", "Уход и подкручивание", 3000, 60, "Ресницы", "cosmetology"),
            (53, "ПМ бровей (пудровое)", "Мягкая растушевка", 12000, 120, "Брови", "permanent"),
            (54, "ПМ бровей (волосковый)", "Рисование волосков", 13000, 150, "Брови", "permanent"),
            (55, "ПМ губ (акварельный)", "Естественный эффект", 13000, 120, "Губы", "permanent"),
            (56, "ПМ губ (контур)", "Четкий контур с растушевкой", 13000, 120, "Губы", "permanent"),
            (57, "ПМ век (стрелки)", "Межресничное пространство", 11000, 90, "Глаза", "permanent"),
            (58, "ПМ век (растушевка)", "Стрелка с растушевкой", 12000, 120, "Глаза", "permanent"),
            (59, "Коррекция ПМ", "Коррекция через 1-2 месяца", 6000, 60, "Коррекция", "permanent")
        ]
        
        for service in services_data:
            cur.execute("""
                INSERT INTO services (service_id, name, description, price, duration_minutes, subcategory, category)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, service)
        
        # Добавляем администратора по умолчанию
        cur.execute("SELECT COUNT(*) FROM admins")
        admin_count = cur.fetchone()[0]
        if admin_count == 0:
            password_hash = hashlib.sha256("admin123".encode()).hexdigest()
            cur.execute("""
                INSERT INTO admins (login, password, name)
                VALUES (%s, %s, %s)
            """, ("admin", password_hash, "Главный администратор"))
        
        logger.info("Начальные данные загружены")

# ==========================================================
# Функции работы с базой данных - Мастера
# ==========================================================
def get_masters_from_db():
    """Получить всех мастеров из БД"""
    conn = get_db_connection()
    if not conn:
        return []
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT * FROM masters ORDER BY id")
        masters = cur.fetchall()
        cur.close()
        conn.close()
        return masters
    except Exception as e:
        logger.error(f"Ошибка получения мастеров: {e}")
        return []

def get_master_by_id_from_db(master_id):
    """Получить мастера по ID"""
    conn = get_db_connection()
    if not conn:
        return None
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT * FROM masters WHERE id = %s", (master_id,))
        master = cur.fetchone()
        cur.close()
        conn.close()
        return master
    except Exception as e:
        logger.error(f"Ошибка получения мастера: {e}")
        return None

# ==========================================================
# Функции работы с базой данных - Услуги
# ==========================================================
def get_services_from_db(category=None):
    """Получить услуги из БД по категории"""
    conn = get_db_connection()
    if not conn:
        return []
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        if category:
            cur.execute("SELECT * FROM services WHERE category = %s ORDER BY subcategory, name", (category,))
        else:
            cur.execute("SELECT * FROM services ORDER BY category, subcategory, name")
        services = cur.fetchall()
        cur.close()
        conn.close()
        return services
    except Exception as e:
        logger.error(f"Ошибка получения услуг: {e}")
        return []

def get_service_by_id_from_db(service_id):
    """Получить услугу по ID"""
    conn = get_db_connection()
    if not conn:
        return None
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT * FROM services WHERE service_id = %s", (service_id,))
        service = cur.fetchone()
        cur.close()
        conn.close()
        return service
    except Exception as e:
        logger.error(f"Ошибка получения услуги: {e}")
        return None

# ==========================================================
# Функции работы с базой данных - Записи
# ==========================================================
def save_booking_to_db(booking_data):
    """Сохранить запись в БД"""
    print(f"💾 save_booking_to_db вызван с данными: {booking_data}")  
    conn = get_db_connection()
    if not conn:
        return False
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO bookings (
                booking_id, user_id, name, phone, email, service_id, service_name, service_price,
                master_id, master_name, booking_date, booking_time, message, status
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            booking_data['id'],
            booking_data.get('user_id'),
            booking_data['name'],
            booking_data['phone'],
            booking_data.get('email', ''),
            booking_data['service']['id'],
            booking_data['service']['name'],
            booking_data['service']['price'],
            booking_data['master']['id'],
            booking_data['master']['name'],
            booking_data['date'],
            booking_data['time'],
            booking_data.get('message', ''),
            'new'
        ))
        conn.commit()
        cur.close()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"Ошибка сохранения записи: {e}")
        print(f"❌ Ошибка сохранения: {e}")
        return False

# ==========================================================
# Декоратор для проверки прав администратора
# ==========================================================
def admin_required(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
        admin_id = request.headers.get('X-Admin-Token')
        if not admin_id:
            return jsonify({'success': False, 'error': 'Требуется авторизация'}), 401
        
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT id FROM admins WHERE id = %s", (admin_id,))
        admin = cur.fetchone()
        cur.close()
        conn.close()
        
        if not admin:
            return jsonify({'success': False, 'error': 'Неверный токен'}), 401
        
        return f(*args, **kwargs)
    return decorated_function

# ==========================================================
# Маршруты - Основные страницы
# ==========================================================
@app.route('/')
def index():
    logger.info("Запрос главной страницы")
    return render_template('index.html')

@app.route('/services')
def services_page():
    return render_template('services.html')

@app.route('/admin')
def admin_panel():
    return render_template('admin.html')

# ==========================================================
# Маршруты - Health check
# ==========================================================
@app.route('/health')
def health_check():
    conn = get_db_connection()
    db_status = 'connected' if conn else 'disconnected'
    if conn:
        conn.close()
    
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'database': db_status,
        'version': '3.0.0'
    })

# ==========================================================
# API - Услуги
# ==========================================================
@app.route('/api/services')
def get_all_services():
    services = get_services_from_db()
    return jsonify(services)

@app.route('/api/services/<category>')
def get_services_by_category(category):
    services = get_services_from_db(category)
    if not services:
        return jsonify([]), 404
    return jsonify(services)

# ==========================================================
# API - Мастера
# ==========================================================
@app.route('/api/masters')
def get_masters():
    masters = get_masters_from_db()
    for master in masters:
        master['photo_url'] = f"/static/images/{master['photo']}"
    return jsonify(masters)

@app.route('/api/masters/category/<category>')
def get_masters_by_category(category):
    conn = get_db_connection()
    if not conn:
        return jsonify([])
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT * FROM masters WHERE %s = ANY(specialties)", (category,))
        masters = cur.fetchall()
        cur.close()
        conn.close()
        for master in masters:
            master['photo_url'] = f"/static/images/{master['photo']}"
        return jsonify(masters)
    except Exception as e:
        logger.error(f"Ошибка: {e}")
        return jsonify([])

@app.route('/api/masters/<int:master_id>')
def get_master(master_id):
    master = get_master_by_id_from_db(master_id)
    if master:
        master['photo_url'] = f"/static/images/{master['photo']}"
        return jsonify(master)
    return jsonify({'error': 'Мастер не найден'}), 404

# ==========================================================
# API - Записи
# ==========================================================
@app.route('/api/booking', methods=['POST'])
def create_booking():
    try:
        data = request.json
        logger.info(f"Новая запись: {data}")

        required_fields = ['name', 'phone', 'service_id', 'master_id', 'date', 'time']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    'success': False,
                    'error': f'Поле {field} обязательно'
                }), 400
            
        # Проверка времени работы
        time_str = data['time']
        try:
            hours = int(time_str.split(':')[0])
            minutes = int(time_str.split(':')[1])
            
            if hours < 9 or hours > 21 or (hours == 21 and minutes > 0):
                return jsonify({
                    'success': False,
                    'error': 'Салон работает с 09:00 до 21:00'
                }), 400
        except:
            return jsonify({
                'success': False,
                'error': 'Неверный формат времени'
            }), 400
        
        # Проверка даты (нельзя записаться на прошедшую дату)
        booking_date = datetime.strptime(data['date'], '%Y-%m-%d').date()
        today = datetime.now().date()
        
        if booking_date < today:
            return jsonify({
                'success': False,
                'error': 'Нельзя записаться на прошедшую дату'
            }), 400
        
        service = get_service_by_id_from_db(data['service_id'])
        master = get_master_by_id_from_db(data['master_id'])
        
        if not service:
            return jsonify({'success': False, 'error': 'Услуга не найдена'}), 404
        if not master:
            return jsonify({'success': False, 'error': 'Мастер не найден'}), 404
        
        # Ищем user_id по телефону
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT id FROM users WHERE phone = %s", (data['phone'],))
        user = cur.fetchone()
        user_id = user[0] if user else None
        cur.close()
        conn.close()
        
        booking_data = {
            'id': int(datetime.now().timestamp()),
            'user_id': user_id,
            'name': data['name'],
            'phone': data['phone'],
            'email': data.get('email', ''),
            'service': {
                'id': data['service_id'],
                'name': service['name'],
                'price': service['price']
            },
            'master': {
                'id': data['master_id'],
                'name': master['name']
            },
            'date': data['date'],
            'time': data['time'],
            'message': data.get('message', '')
        }
        
        print(f"📦 booking_data: {booking_data}")
        
        if save_booking_to_db(booking_data):
            logger.info(f"Запись успешно создана, ID: {booking_data['id']}")
            return jsonify({
                'success': True,
                'message': 'Запись успешно создана! Мы свяжемся с вами в течение 15 минут.',
                'booking_id': booking_data['id']
            })
        else:
            return jsonify({'success': False, 'error': 'Ошибка сохранения'}), 500
        
    except Exception as e:
        logger.error(f"Ошибка создания записи: {e}")
        print(f"❌ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': 'Внутренняя ошибка сервера'}), 500

# ==========================================================
# API - Отзывы к записям
# ==========================================================
@app.route('/api/booking/<int:booking_id>/review', methods=['POST'])
def add_review(booking_id):
    """Добавить отзыв к записи"""
    try:
        data = request.json
        review_text = data.get('review_text')
        review_rating = data.get('review_rating')
        
        if not review_text or not review_rating:
            return jsonify({'success': False, 'error': 'Текст и оценка обязательны'}), 400
        
        conn = get_db_connection()
        cur = conn.cursor()
        
        cur.execute("""
            UPDATE bookings 
            SET review_text = %s, review_rating = %s 
            WHERE id = %s
        """, (review_text, review_rating, booking_id))
        
        conn.commit()
        cur.close()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Спасибо за отзыв!'})
        
    except Exception as e:
        logger.error(f"Ошибка добавления отзыва: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ==========================================================
# API - Аутентификация пользователей
# ==========================================================
@app.route('/api/auth/register', methods=['POST'])
def register():
    """Регистрация пользователя с паролем"""
    try:
        data = request.json
        phone = data.get('phone')
        password = data.get('password')
        name = data.get('name', '')
        email = data.get('email', '')
        
        if not phone or not password:
            return jsonify({'success': False, 'error': 'Телефон и пароль обязательны'}), 400
        
        if len(password) < 4:
            return jsonify({'success': False, 'error': 'Пароль должен быть минимум 4 символа'}), 400
        
        conn = get_db_connection()
        cur = conn.cursor()
        
        # Проверяем существует ли пользователь
        cur.execute("SELECT id FROM users WHERE phone = %s", (phone,))
        existing = cur.fetchone()
        
        if existing:
            cur.close()
            conn.close()
            return jsonify({'success': False, 'error': 'Пользователь уже существует'}), 400
        
        # Хешируем пароль
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        
        cur.execute("""
            INSERT INTO users (phone, name, email, password)
            VALUES (%s, %s, %s, %s)
            RETURNING id
        """, (phone, name, email, password_hash))
        
        user_id = cur.fetchone()[0]
        conn.commit()
        cur.close()
        conn.close()
        
        return jsonify({
            'success': True,
            'user_id': user_id,
            'message': 'Регистрация успешна!'
        })
        
    except Exception as e:
        logger.error(f"Ошибка регистрации: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/auth/login', methods=['POST'])
def login():
    """Вход пользователя с паролем"""
    try:
        data = request.json
        phone = data.get('phone')
        password = data.get('password')
        
        if not phone or not password:
            return jsonify({'success': False, 'error': 'Телефон и пароль обязательны'}), 400
        
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        cur.execute("SELECT id, phone, name, email, is_admin FROM users WHERE phone = %s AND password = %s", 
                    (phone, password_hash))
        user = cur.fetchone()
        
        cur.close()
        conn.close()
        
        if not user:
            return jsonify({'success': False, 'error': 'Неверный телефон или пароль'}), 401
        
        return jsonify({
            'success': True,
            'user': dict(user)
        })
        
    except Exception as e:
        logger.error(f"Ошибка входа: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ==========================================================
# API - Профиль пользователя
# ==========================================================
@app.route('/api/profile/<int:user_id>')
def get_profile(user_id):
    """Получить профиль пользователя"""
    try:
        print(f"🔍 Запрос профиля для user_id: {user_id}")
        
        conn = get_db_connection()
        if not conn:
            return jsonify({'success': False, 'error': 'Ошибка базы данных'}), 500
        
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        # Получаем пользователя
        cur.execute("SELECT id, phone, name, email FROM users WHERE id = %s", (user_id,))
        user = cur.fetchone()
        
        if not user:
            cur.close()
            conn.close()
            return jsonify({'success': False, 'error': 'Пользователь не найден'}), 404
        
        # Получаем все записи пользователя
        cur.execute("""
            SELECT id, service_name, master_name, 
                   booking_date, booking_time, status
            FROM bookings 
            WHERE user_id = %s 
            ORDER BY booking_date DESC, booking_time DESC
        """, (user_id,))
        bookings = cur.fetchall()
        
        cur.close()
        conn.close()
        
        # Преобразуем в список словарей с правильными типами
        result_bookings = []
        for booking in bookings:
            result_bookings.append({
                'id': booking['id'],
                'service_name': booking['service_name'],
                'master_name': booking['master_name'],
                'booking_date': booking['booking_date'].strftime('%d.%m.%Y') if booking['booking_date'] else None,
                'booking_time': booking['booking_time'].strftime('%H:%M') if booking['booking_time'] else None,
                'status': booking['status']
            })
        
        return jsonify({
            'success': True,
            'user': dict(user),
            'bookings': result_bookings
        })
        
    except Exception as e:
        print(f"❌ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': str(e)}), 500

# ==========================================================
# API - Администратор
# ==========================================================
@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    try:
        data = request.json
        login = data.get('login')
        password = data.get('password')
        
        if not login or not password:
            return jsonify({'success': False, 'error': 'Логин и пароль обязательны'}), 400
        
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        cur.execute("SELECT * FROM admins WHERE login = %s AND password = %s", (login, password_hash))
        admin = cur.fetchone()
        
        cur.close()
        conn.close()
        
        if not admin:
            return jsonify({'success': False, 'error': 'Неверный логин или пароль'}), 401
        
        return jsonify({
            'success': True,
            'admin': {
                'id': admin['id'],
                'name': admin['name'],
                'login': admin['login']
            }
        })
        
    except Exception as e:
        logger.error(f"Ошибка входа админа: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/admin/bookings')
@admin_required
def admin_get_bookings():
    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        cur.execute("""
            SELECT 
                b.*,
                u.name as user_name,
                u.phone as user_phone
            FROM bookings b
            LEFT JOIN users u ON b.user_id = u.id
            ORDER BY b.booking_date DESC, b.booking_time DESC
        """)
        bookings = cur.fetchall()
        
        cur.close()
        conn.close()
        
        for booking in bookings:
            if booking.get('booking_date'):
                booking['booking_date'] = booking['booking_date'].strftime('%Y-%m-%d')
            if booking.get('booking_time'):
                booking['booking_time'] = booking['booking_time'].strftime('%H:%M')
            if booking.get('created_at'):
                booking['created_at'] = booking['created_at'].strftime('%Y-%m-%d %H:%M')
        
        return jsonify({'success': True, 'bookings': bookings})
        
    except Exception as e:
        logger.error(f"Ошибка получения записей: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/admin/bookings/<int:booking_id>', methods=['PUT'])
@admin_required
def admin_update_booking(booking_id):
    try:
        data = request.json
        status = data.get('status')
        
        if not status:
            return jsonify({'success': False, 'error': 'Статус обязателен'}), 400
        
        valid_statuses = ['new', 'confirmed', 'completed', 'cancelled']
        if status not in valid_statuses:
            return jsonify({'success': False, 'error': 'Неверный статус'}), 400
        
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("UPDATE bookings SET status = %s WHERE id = %s", (status, booking_id))
        conn.commit()
        cur.close()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Статус обновлен'})
        
    except Exception as e:
        logger.error(f"Ошибка обновления статуса: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/admin/bookings/<int:booking_id>', methods=['DELETE'])
@admin_required
def admin_delete_booking(booking_id):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM bookings WHERE id = %s", (booking_id,))
        conn.commit()
        cur.close()
        conn.close()
        
        return jsonify({'success': True, 'message': 'Запись удалена'})
        
    except Exception as e:
        logger.error(f"Ошибка удаления записи: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ==========================================================
# Статические файлы
# ==========================================================
@app.route('/static/images/<path:filename>')
def serve_image(filename):
    try:
        return send_from_directory('static/images', filename)
    except Exception:
        return send_from_directory('static/images', 'default-master.jpg')

# ==========================================================
# Обработчики ошибок
# ==========================================================
@app.errorhandler(404)
def not_found(error):
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Resource not found'}), 404
    return render_template('index.html'), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    if request.path.startswith('/api/'):
        return jsonify({'error': 'Internal server error'}), 500
    return render_template('index.html'), 500

# ==========================================================
# Запуск приложения
# ==========================================================
if __name__ == '__main__':
    # Инициализируем БД при старте
    init_database()
    
    print("\n" + "=" * 70)
    print("🌸 САЛОН КРАСОТЫ ELÈGANCE - ПРЕМИУМ КЛАСС 🌸")
    print("=" * 70)
    print("\n✅ СЕРВЕР ЗАПУЩЕН!")
    print(f"\n📱 Доступные URL:")
    print("   • Главная страница: http://127.0.0.1:5000")
    print("   • Проверка здоровья: http://127.0.0.1:5000/health")
    print("\n" + "=" * 70)
    print("\nДля остановки сервера нажмите Ctrl+C\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)