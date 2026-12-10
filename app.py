from flask import Flask, render_template, request, redirect, url_for, session, flash, g, jsonify
import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from markupsafe import Markup, escape
from dotenv import load_dotenv
import uuid
import json
import os
import re

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
DB_PATH = Path(os.getenv('DATABASE_PATH', str(BASE_DIR / "database.db"))).resolve()
UPLOAD_FOLDER = BASE_DIR / 'static' / 'imagenes'
ALLOWED_EXTENSIONS = {'jpg', 'jpeg'}

# ensure upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

app = Flask(__name__, template_folder='templates')
FLASK_ENVIRONMENT = os.getenv('FLASK_ENV', 'development').lower()
FLASK_SECRET = os.getenv('FLASK_SECRET')
ADMIN_USERNAME = os.getenv('ADMIN_USERNAME')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD')

if FLASK_ENVIRONMENT == 'production':
    missing = [name for name, value in (
        ('FLASK_SECRET', FLASK_SECRET),
        ('ADMIN_USERNAME', ADMIN_USERNAME),
        ('ADMIN_PASSWORD', ADMIN_PASSWORD),
    ) if not value]
    if missing:
        raise RuntimeError(f"Faltan variables obligatorias en produccion: {', '.join(missing)}")
else:
    FLASK_SECRET = FLASK_SECRET or 'clave-temporal-solo-desarrollo'
    ADMIN_USERNAME = ADMIN_USERNAME or 'aminav'
    ADMIN_PASSWORD = ADMIN_PASSWORD or 'admin123'

app.secret_key = FLASK_SECRET

@app.after_request
def disable_catalog_cache(response):
    if request.path in ('/store', '/admin_panel', '/api/products'):
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response.headers['Pragma'] = 'no-cache'
    return response

# ---------- Database helpers ----------

def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(str(DB_PATH))
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db:
        db.close()

def init_db():
    db = get_db()
    cur = db.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        email TEXT UNIQUE,
        password_hash TEXT,
        is_admin INTEGER DEFAULT 0
    )""")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        items TEXT,
        total REAL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )""")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        description TEXT NOT NULL,
        price REAL NOT NULL,
        image TEXT NOT NULL,
        image2 TEXT NOT NULL DEFAULT '',
        image3 TEXT NOT NULL DEFAULT ''
    )""")
    product_columns = {row['name'] for row in cur.execute("PRAGMA table_info(products)").fetchall()}
    if 'image2' not in product_columns:
        cur.execute("ALTER TABLE products ADD COLUMN image2 TEXT NOT NULL DEFAULT ''")
    if 'image3' not in product_columns:
        cur.execute("ALTER TABLE products ADD COLUMN image3 TEXT NOT NULL DEFAULT ''")
    db.commit()

with app.app_context():
    init_db()

# ---------- Seed and persistent products ----------
DEFAULT_PRODUCTS = [
    {"id": 1, "name": "Whey Protein 2kg", "desc": "Proteína de suero para recuperación y crecimiento.", "price": 249000, "img": "https://picsum.photos/seed/whey/400/300"},
    {"id": 2, "name": "Pre-Workout Booster", "desc": "Energía extra para entrenamientos intensos.", "price": 129000, "img": "https://picsum.photos/seed/prework/400/300"},
    {"id": 3, "name": "Creatine 300g", "desc": "Creatina monohidrato para fuerza y rendimiento.", "price": 89000, "img": "https://picsum.photos/seed/creatine/400/300"},
    {"id": 4, "name": "Vitamin Pack", "desc": "Pack de vitaminas para uso diario.", "price": 69000, "img": "https://picsum.photos/seed/vitamin/400/300"},
]


def load_products():
    db = get_db()
    rows = db.execute("SELECT id, name, description, price, image, image2, image3 FROM products ORDER BY id").fetchall()
    if not rows:
        db.executemany(
            "INSERT INTO products (id, name, description, price, image) VALUES (?, ?, ?, ?, ?)",
            [(p['id'], p['name'], p['desc'], p['price'], p['img']) for p in DEFAULT_PRODUCTS]
        )
        db.commit()
        rows = db.execute("SELECT id, name, description, price, image, image2, image3 FROM products ORDER BY id").fetchall()
    products = []
    for row in rows:
        images = [image for image in (row['image'], row['image2'], row['image3']) if image]
        products.append({
            "id": row['id'],
            "name": row['name'],
            "desc": row['description'],
            "price": row['price'],
            "img": images[0] if images else '',
            "images": images,
        })
    return products


def format_cop(value):
    return "COP $" + f"{float(value):,.0f}".replace(',', '.')


app.jinja_env.filters['cop'] = format_cop


def highlight_product(value):
    escaped_value = str(escape(value))
    highlighted = re.sub(
        r'\bproductos?\b',
        lambda match: f'<span class="product-highlight">{match.group(0)}</span>',
        escaped_value,
        flags=re.IGNORECASE
    )
    return Markup(highlighted)


app.jinja_env.filters['highlight_product'] = highlight_product

# ---------- Routes ----------
@app.route('/health')
def health():
    return jsonify({'status': 'ok'}), 200

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '').strip()
        if not username or not email or not password:
            flash('Completa todos los campos', 'danger')
            return redirect(url_for('register'))
        if username.lower() in ['admin', ADMIN_USERNAME.lower()]:
            flash('No se puede usar ese nombre de usuario.', 'danger')
            return redirect(url_for('register'))
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute('INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)',
                        (username, email, generate_password_hash(password)))
            db.commit()
            session['user'] = username
            session['is_user'] = True
            flash('Registro exitoso. Bienvenido a la tienda.', 'success')
            return redirect(url_for('store'))
        except sqlite3.IntegrityError:
            flash('Usuario o correo ya registrado.', 'danger')
            return redirect(url_for('register'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        if not username or not password:
            flash('Completa todos los campos', 'danger')
            return redirect(url_for('login'))
        db = get_db()
        cur = db.cursor()
        user = cur.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        if user and check_password_hash(user['password_hash'], password):
            session['user'] = username
            session['is_user'] = True
            flash(f'¡Bienvenido, {username}!', 'success')
            return redirect(url_for('store'))
        flash('Usuario o contraseña incorrectos.', 'danger')
        return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['user'] = ADMIN_USERNAME
            session['is_admin'] = True
            flash('Acceso de administrador concedido.', 'success')
            return redirect(url_for('admin_panel'))
        flash('Credenciales de administrador incorrectas.', 'danger')
        return redirect(url_for('admin_login'))
    return render_template('admin_login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Sesión cerrada.', 'info')
    return redirect(url_for('index'))

@app.route('/store')
def store():
    return render_template('store.html', products=load_products())

@app.route('/api/products')
def api_products():
    return jsonify({'ok': True, 'products': load_products()})

@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    try:
        prod_id = int(request.form.get('product_id'))
        qty = int(request.form.get('quantity', 1))
    except Exception:
        return jsonify({'ok': False, 'msg': 'Datos inválidos'}), 400
    if qty < 1 or qty > 99:
        return jsonify({'ok': False, 'msg': 'La cantidad debe estar entre 1 y 99'}), 400
    product = next((p for p in load_products() if p['id'] == prod_id), None)
    if product is None:
        return jsonify({'ok': False, 'msg': 'Artículo no encontrado'}), 404
    cart = session.get('cart', {})
    item = cart.get(str(prod_id), {'id': product['id'], 'name': product['name'], 'price': product['price'], 'qty': 0, 'img': product['img']})
    if item['qty'] + qty > 99:
        return jsonify({'ok': False, 'msg': 'La cantidad máxima por producto es 99'}), 400
    item['qty'] += qty
    cart[str(prod_id)] = item
    session['cart'] = cart
    session.modified = True
    return jsonify({'ok': True, 'cart_count': sum(i['qty'] for i in cart.values())})

@app.route('/cart')
def cart():
    # endpoint name 'cart' used in templates via url_for('cart')
    cart = session.get('cart', {})
    items = list(cart.values())
    total = sum(it['price'] * it['qty'] for it in items)
    return render_template('cart.html', items=items, total=total)

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    cart = session.get('cart', {})
    if not cart:
        flash('El carrito está vacío.', 'warning')
        return redirect(url_for('store'))
    items = list(cart.values())
    total = sum(it['price'] * it['qty'] for it in items)
    if request.method == 'POST':
        user_email = request.form.get('email', 'invitado@lungafit')
        db = get_db()
        cur = db.cursor()
        cur.execute('INSERT INTO orders (user_id, items, total) VALUES (?, ?, ?)',
                    (None, json.dumps(items), total))
        db.commit()
        session.pop('cart', None)
        flash('Pago simulado realizado. ¡Gracias por tu compra!', 'success')
        return render_template('checkout.html', success=True, total=total)
    return render_template('checkout.html', success=False, total=total)

@app.route('/clear_cart', methods=['POST'])
def clear_cart():
    session.pop('cart', None)
    return redirect(url_for('store'))

@app.route('/cart_count')
def cart_count():
    cart = session.get('cart', {})
    return jsonify({'count': sum(i['qty'] for i in cart.values())})

@app.route('/admin')
def admin():
    if session.get('is_admin'):
        return redirect(url_for('admin_panel'))
    return redirect(url_for('admin_login'))

@app.route('/admin_panel')
def admin_panel():
    if not session.get('is_admin'):
        flash('Acceso denegado. Solo administradores.', 'danger')
        return redirect(url_for('index'))
    return render_template('admin_panel.html', products=load_products())

@app.route('/admin_add_product', methods=['POST'])
def admin_add_product():
    if not session.get('is_admin'):
        return jsonify({'ok': False, 'msg': 'Acceso denegado'}), 403
    name = request.form.get('name', '').strip()
    desc = request.form.get('desc', '').strip()
    price = request.form.get('price', '')
    image_urls = []
    files = request.files.getlist('img_files')[:3]
    for file in files:
        if not file.filename:
            continue
        filename = secure_filename(file.filename)
        ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
        if ext not in ALLOWED_EXTENSIONS:
            flash('Solo se permiten imágenes .jpg/.jpeg', 'danger')
            return redirect(url_for('admin_panel'))
        unique_name = f"{uuid.uuid4().hex}.{ext}"
        dest = UPLOAD_FOLDER / unique_name
        file.save(str(dest))
        image_urls.append(f"/static/imagenes/{unique_name}")

    if not image_urls:
        image_urls = [url.strip() for url in request.form.getlist('img') if url.strip()][:3]

    if not name or not desc or not price or not image_urls:
        flash('Completa todos los campos', 'danger')
        return redirect(url_for('admin_panel'))
    try:
        price = float(price)
    except ValueError:
        flash('Precio debe ser un número válido', 'danger')
        return redirect(url_for('admin_panel'))
    if price < 0:
        flash('El precio no puede ser negativo', 'danger')
        return redirect(url_for('admin_panel'))
    db = get_db()
    new_id = db.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM products").fetchone()[0]
    image_urls += ['', '', '']
    db.execute(
        "INSERT INTO products (id, name, description, price, image, image2, image3) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (new_id, name, desc, price, image_urls[0], image_urls[1], image_urls[2])
    )
    db.commit()
    flash(f'Producto "{name}" agregado exitosamente.', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin_update_product/<int:product_id>', methods=['POST'])
def admin_update_product(product_id):
    if not session.get('is_admin'):
        return jsonify({'ok': False, 'msg': 'Acceso denegado'}), 403

    name = request.form.get('name', '').strip()
    desc = request.form.get('desc', '').strip()
    price_text = request.form.get('price', '').strip()

    if not name or not desc or not price_text:
        flash('Completa nombre, descripción y precio.', 'danger')
        return redirect(url_for('admin_panel'))

    try:
        price = float(price_text)
    except ValueError:
        flash('Precio debe ser un número válido.', 'danger')
        return redirect(url_for('admin_panel'))
    if price < 0:
        flash('El precio no puede ser negativo.', 'danger')
        return redirect(url_for('admin_panel'))

    db = get_db()
    current = db.execute(
        "SELECT image, image2, image3 FROM products WHERE id = ?",
        (product_id,)
    ).fetchone()
    if not current:
        flash('El producto no existe.', 'danger')
        return redirect(url_for('admin_panel'))

    image_urls = [
        request.form.get('img1', '').strip(),
        request.form.get('img2', '').strip(),
        request.form.get('img3', '').strip(),
    ]
    for index, url in enumerate(image_urls):
        if not url:
            image_urls[index] = [current['image'], current['image2'], current['image3']][index]

    uploaded_files = request.files.getlist('edit_img_files')[:3]
    for index, file in enumerate(uploaded_files):
        if not file or not file.filename:
            continue
        filename = secure_filename(file.filename)
        ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
        if ext not in ALLOWED_EXTENSIONS:
            flash('Solo se permiten imágenes .jpg/.jpeg', 'danger')
            return redirect(url_for('admin_panel'))
        unique_name = f"{uuid.uuid4().hex}.{ext}"
        file.save(str(UPLOAD_FOLDER / unique_name))
        image_urls[index] = f"/static/imagenes/{unique_name}"

    image_urls += ['', '', '']
    db.execute(
        "UPDATE products SET name = ?, description = ?, price = ?, image = ?, image2 = ?, image3 = ? WHERE id = ?",
        (name, desc, price, image_urls[0], image_urls[1], image_urls[2], product_id)
    )
    db.commit()
    flash('Producto modificado y guardado.', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin_delete_product/<int:product_id>', methods=['POST'])
def admin_delete_product(product_id):
    if not session.get('is_admin'):
        return jsonify({'ok': False, 'msg': 'Acceso denegado'}), 403
    db = get_db()
    db.execute("DELETE FROM products WHERE id = ?", (product_id,))
    db.commit()
    flash('Producto eliminado exitosamente.', 'success')
    return redirect(url_for('admin_panel'))

# ---------- Run ----------
if __name__ == '__main__':
    port = int(os.getenv('PORT', '5000'))
    is_production = os.getenv('FLASK_ENV') == 'production'
    app.run(host='0.0.0.0', port=port, debug=not is_production)
