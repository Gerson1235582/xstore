from flask import Flask, render_template, send_from_directory, request, redirect, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import time
import re
import random
import string
from datetime import datetime

app = Flask(__name__)
app.secret_key = "llave_secreta_para_sesiones_seguras_xstore_2026"

DB_FILE = "usuarios.db"
ADMIN_USER = "GERRL"
ADMIN_PASS = "petoto1126"
SESSION_TIMEOUT = 15 * 60  # RNF-24: 15 minutos de inactividad
STOCK_MINIMO = 3           # Umbral para alertas de bajo stock de keys (proceso 9)


# ── CATÁLOGO (Definición del portafolio de juegos y plataformas) ──────
# Catálogo maestro en memoria. El precio/plataforma SIEMPRE se lee desde
# aquí en el servidor (nunca del formulario del cliente) para evitar que
# alguien manipule precios desde el HTML.
JUEGOS = [
    {"id": 1, "nombre": "Red Dead Redemption 2", "desc": "La épica aventura del salvaje oeste de Rockstar Games.",
     "precio": 199.00, "precio_antes": None, "img": "rdr2.jpg", "plataforma": "Rockstar",
     "categoria": "Acción", "destacado": True},
    {"id": 2, "nombre": "Left 4 Dead 2", "desc": "Acción cooperativa contra hordas de zombies de Valve.",
     "precio": 37.00, "precio_antes": None, "img": "l2d4.jpg", "plataforma": "Steam",
     "categoria": "Acción", "destacado": False},
    {"id": 3, "nombre": "Dead Space Remake", "desc": "Terror de ciencia ficción a bordo de la USG Ishimura.",
     "precio": 219.00, "precio_antes": None, "img": "ds2.jpg", "plataforma": "EA",
     "categoria": "Terror", "destacado": False},
    {"id": 4, "nombre": "Resident Evil 7", "desc": "La continuación del horror de supervivencia de Capcom.",
     "precio": 269.00, "precio_antes": None, "img": "re7.jpg", "plataforma": "Steam",
     "categoria": "Terror", "destacado": True},
    {"id": 5, "nombre": "Silent Hill 2 Remake", "desc": "El regreso del clásico del terror psicológico con gráficos modernos.",
     "precio": 239.00, "precio_antes": None, "img": "sl.jpg", "plataforma": "Steam",
     "categoria": "Terror", "destacado": True},
    {"id": 6, "nombre": "Borderlands 3", "desc": "Acción desorbitada, millones de armas y cooperativa épica.",
     "precio": 149.00, "precio_antes": None, "img": "br3.jpg", "plataforma": "Epic",
     "categoria": "Acción", "destacado": False},
    {"id": 7, "nombre": "EA Sports FC 25", "desc": "El fútbol más realista del mercado, desarrollado por EA.",
     "precio": 349.00, "precio_antes": None, "img": "ea25.jpg", "plataforma": "EA",
     "categoria": "Deportes", "destacado": False},
    {"id": 8, "nombre": "Cyberpunk 2077", "desc": "Videojuego de rol en mundo abierto de CD Projekt RED.",
     "precio": 120.00, "precio_antes": 240.00, "img": "cp2077.jpg", "plataforma": "Steam",
     "categoria": "RPG", "destacado": True},
    {"id": 9, "nombre": "Crash Bandicoot 4", "desc": "Plataformas frenéticas en el universo de Crash de Activision.",
     "precio": 299.00, "precio_antes": None, "img": "cb4.jpg", "plataforma": "Steam",
     "categoria": "Plataformas", "destacado": False},
    {"id": 10, "nombre": "Dark Souls 2", "desc": "El desafiante RPG de acción de FromSoftware.",
     "precio": 95.00, "precio_antes": None, "img": "dso2.jpg", "plataforma": "Steam",
     "categoria": "RPG", "destacado": False},
]
JUEGOS_POR_ID = {j["id"]: j for j in JUEGOS}
PLATAFORMAS_VALIDAS = {"Steam", "Epic", "Rockstar", "EA"}
MOTIVOS_RECLAMO = ["Key inválida", "Key duplicada", "No recibí la key", "Otro problema"]

# Reseñas semilla (Promoción/credibilidad inicial del catálogo)
_RESENAS_SEED = [
    (1, "DiegoGamerPE", 5, "Llegó la key al instante y funcionó perfecto en Rockstar Launcher."),
    (1, "Valeria_GG", 4, "Buen precio, tardó unos minutos en activarse pero todo bien."),
    (2, "ZombieHunterPE", 5, "Clásico que nunca falla, la key fue válida al toque."),
    (3, "Andre_Ishimura", 4, "Excelente terror, la entrega digital fue rápida."),
    (4, "TerrorFan021", 5, "RE7 a buen precio y soporte respondió rápido una duda que tuve."),
    (4, "Camila.RE", 4, "Todo bien, solo demoró un poco el correo de confirmación."),
    (5, "SilentPeru", 5, "La mejor compra, key 100% original verificada."),
    (6, "Vault_Hunter77", 4, "Divertidísimo, sin problemas con la key de Epic."),
    (7, "FutbolGamerLima", 3, "El juego está bien, pero esperaba un precio más bajo."),
    (8, "NightCity_Pe", 5, "Cyberpunk con descuento y key válida en Steam, recomendado."),
    (8, "V_Lima", 4, "Buena oferta de la semana, todo correcto."),
    (9, "CrashFan_98", 4, "Nostalgia pura, la clave se canjeó sin problemas."),
    (10, "DarkSoulsPeru", 5, "FromSoftware nunca decepciona, entrega inmediata."),
]


# ── BASE DE DATOS ─────────────────────────────────────────────

def get_db():
    con = sqlite3.connect(DB_FILE)
    con.row_factory = sqlite3.Row
    return con


def inicializar_bd():
    con = get_db()

    # RF-01/02: Tabla de usuarios con campo activo (RF-04: desactivar sin borrar)
    con.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT UNIQUE NOT NULL,
            email      TEXT UNIQUE NOT NULL,
            password   TEXT NOT NULL,
            es_admin   INTEGER DEFAULT 0,
            activo     INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')

    # RF-15: Tabla de bitácora / auditoría (RNF-03, RNF-07, RNF-15)
    con.execute('''
        CREATE TABLE IF NOT EXISTS bitacora (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario    TEXT NOT NULL,
            accion     TEXT NOT NULL,
            detalle    TEXT,
            fecha      TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')

    # RF-26: Tabla de mensajes de contacto / incidencias
    con.execute('''
        CREATE TABLE IF NOT EXISTS mensajes (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre     TEXT NOT NULL,
            email      TEXT NOT NULL,
            mensaje    TEXT NOT NULL,
            leido      INTEGER DEFAULT 0,
            fecha      TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')

    # Proceso 8/9: Almacenamiento y control/rotación del inventario digital de claves (keys)
    con.execute('''
        CREATE TABLE IF NOT EXISTS claves (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            juego_id         INTEGER NOT NULL,
            plataforma       TEXT NOT NULL,
            clave            TEXT UNIQUE NOT NULL,
            estado           TEXT DEFAULT 'disponible',
            pedido_item_id   INTEGER,
            fecha_asignacion TEXT
        )
    ''')

    # Proceso 14/15: Pedidos (carrito confirmado + cobro)
    con.execute('''
        CREATE TABLE IF NOT EXISTS pedidos (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario     TEXT NOT NULL,
            total       REAL NOT NULL,
            metodo_pago TEXT NOT NULL,
            estado      TEXT DEFAULT 'pagado',
            fecha       TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')

    # Proceso 16: Entrega digital de la key — detalle de cada juego comprado en un pedido
    con.execute('''
        CREATE TABLE IF NOT EXISTS pedido_items (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_id   INTEGER NOT NULL,
            juego_id    INTEGER NOT NULL,
            juego_nombre TEXT NOT NULL,
            plataforma  TEXT NOT NULL,
            precio      REAL NOT NULL,
            clave_id    INTEGER
        )
    ''')

    # Proceso 18: Gestión de reclamos, devoluciones y garantías
    con.execute('''
        CREATE TABLE IF NOT EXISTS reclamos (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_item_id  INTEGER NOT NULL,
            usuario         TEXT NOT NULL,
            motivo          TEXT NOT NULL,
            detalle         TEXT,
            estado          TEXT DEFAULT 'abierto',
            respuesta       TEXT,
            fecha           TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')

    # Reseñas y calificaciones de juegos (medio: "promover hábitos de compra digital seguros")
    con.execute('''
        CREATE TABLE IF NOT EXISTS resenas (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            juego_id     INTEGER NOT NULL,
            usuario      TEXT NOT NULL,
            calificacion INTEGER NOT NULL,
            comentario   TEXT,
            fecha        TEXT DEFAULT (datetime('now','localtime'))
        )
    ''')

    con.commit()

    # Migrar columnas si la BD ya existía antes de esta versión
    for col, definition in [
        ("activo", "INTEGER DEFAULT 1"),
        ("created_at", "TEXT DEFAULT (datetime('now','localtime'))")
    ]:
        try:
            con.execute(f"ALTER TABLE usuarios ADD COLUMN {col} {definition}")
            con.commit()
        except Exception:
            pass

    # Crear / actualizar admin con contraseña hasheada (RNF-02)
    hashed = generate_password_hash(ADMIN_PASS)
    existing = con.execute(
        "SELECT id FROM usuarios WHERE username = ?", (ADMIN_USER,)
    ).fetchone()
    if existing:
        con.execute(
            "UPDATE usuarios SET password=?, es_admin=1, activo=1 WHERE username=?",
            (hashed, ADMIN_USER)
        )
    else:
        con.execute(
            "INSERT INTO usuarios (username, email, password, es_admin, activo) VALUES (?,?,?,1,1)",
            (ADMIN_USER, "admin@xstore.pe", hashed)
        )
    con.commit()

    # Proceso 8: Sembrar inventario inicial de keys (5 por juego) si no existe aún
    for juego in JUEGOS:
        ya_tiene = con.execute(
            "SELECT COUNT(*) FROM claves WHERE juego_id=?", (juego["id"],)
        ).fetchone()[0]
        if ya_tiene == 0:
            for _ in range(5):
                con.execute(
                    "INSERT INTO claves (juego_id, plataforma, clave, estado) VALUES (?,?,?, 'disponible')",
                    (juego["id"], juego["plataforma"], _generar_clave(juego["plataforma"]))
                )
    con.commit()

    # Sembrar reseñas iniciales (solo si la tabla está vacía)
    total_resenas = con.execute("SELECT COUNT(*) FROM resenas").fetchone()[0]
    if total_resenas == 0:
        con.executemany(
            "INSERT INTO resenas (juego_id, usuario, calificacion, comentario) VALUES (?,?,?,?)",
            _RESENAS_SEED
        )
        con.commit()

    con.close()


# ── HELPERS ───────────────────────────────────────────────────

def registrar_bitacora(usuario, accion, detalle="", con=None):
    """RF-15 / RNF-07: Guarda cada evento con fecha, hora y usuario.
       Si se recibe una conexión (con) ya abierta con una transacción en curso,
       la reutiliza en vez de abrir una nueva (evita bloqueos de SQLite)."""
    propia = con is None
    if propia:
        con = get_db()
    con.execute(
        "INSERT INTO bitacora (usuario, accion, detalle) VALUES (?,?,?)",
        (usuario, accion, detalle)
    )
    if propia:
        con.commit()
        con.close()


def verificar_sesion():
    """RNF-24: Cierra sesión automáticamente si lleva más de 15 min inactiva."""
    if 'usuario' in session:
        ultimo = session.get('ultimo_acceso', 0)
        if time.time() - ultimo > SESSION_TIMEOUT:
            session.clear()
            return False
        session['ultimo_acceso'] = time.time()
        return True
    return False


def validar_email(email):
    """RF-17 / RNF-17: Valida formato de email."""
    return re.match(r'^[\w\.\+\-]+@[\w\-]+\.[a-zA-Z]{2,}$', email)


def _generar_clave(plataforma):
    """Genera una clave simulada con prefijo según la plataforma de canje."""
    prefijos = {"Steam": "STM", "Epic": "EPC", "Rockstar": "RSC", "EA": "EAP"}
    prefijo = prefijos.get(plataforma, "KEY")
    bloques = []
    for _ in range(3):
        bloques.append(''.join(random.choices(string.ascii_uppercase + string.digits, k=5)))
    return f"{prefijo}-{bloques[0]}-{bloques[1]}-{bloques[2]}"


def calcular_rating(con, juego_id):
    """Calcula el promedio y total de reseñas de un juego (Reseñas y calificaciones)."""
    fila = con.execute(
        "SELECT AVG(calificacion) AS prom, COUNT(*) AS total FROM resenas WHERE juego_id=?",
        (juego_id,)
    ).fetchone()
    promedio = round(fila["prom"], 1) if fila["prom"] else 0
    return promedio, fila["total"] or 0


def stock_disponible(con, juego_id):
    """Proceso 9: Monitoreo de niveles de stock de keys disponibles."""
    return con.execute(
        "SELECT COUNT(*) FROM claves WHERE juego_id=? AND estado='disponible'", (juego_id,)
    ).fetchone()[0]


def catalogo_enriquecido(con):
    """Devuelve una copia del catálogo con rating, nº de reseñas, stock y % de oferta
       calculados en tiempo real, sin mutar el catálogo maestro en memoria."""
    resultado = []
    for j in JUEGOS:
        prom, total_res = calcular_rating(con, j["id"])
        stock = stock_disponible(con, j["id"])
        oferta_pct = 0
        if j["precio_antes"]:
            oferta_pct = round((1 - j["precio"] / j["precio_antes"]) * 100)
        resultado.append({
            **j,
            "rating": prom,
            "num_resenas": total_res,
            "stock": stock,
            "stock_bajo": stock < STOCK_MINIMO,
            "oferta_pct": oferta_pct,
        })
    return resultado


def asignar_clave(con, juego_id, plataforma, usuario):
    """Proceso 16: Generación/asignación de la key al pedido.
       Busca una clave 'disponible' en el inventario; si el stock está agotado,
       repone automáticamente generando una nueva (Control y rotación de inventario)."""
    fila = con.execute(
        "SELECT id FROM claves WHERE juego_id=? AND estado='disponible' LIMIT 1",
        (juego_id,)
    ).fetchone()

    if fila:
        clave_id = fila["id"]
        con.execute(
            "UPDATE claves SET estado='asignada', fecha_asignacion=datetime('now','localtime') WHERE id=?",
            (clave_id,)
        )
    else:
        nueva_clave = _generar_clave(plataforma)
        cur = con.execute(
            "INSERT INTO claves (juego_id, plataforma, clave, estado, fecha_asignacion) "
            "VALUES (?,?,?, 'asignada', datetime('now','localtime'))",
            (juego_id, plataforma, nueva_clave)
        )
        clave_id = cur.lastrowid
        registrar_bitacora(usuario, "REABASTECIMIENTO_AUTOMATICO",
                            f"Stock agotado para juego_id={juego_id}; se generó una nueva key.", con=con)
    return clave_id


# ── AUTENTICACIÓN ─────────────────────────────────────────────

@app.route('/registro', methods=['GET', 'POST'])
def registro():
    if request.method == 'POST':
        usuario  = request.form.get('username', '').strip()
        correo   = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        # RF-17: Validar datos antes de guardar
        errores = []
        if not usuario or len(usuario) < 3:
            errores.append("El nombre de usuario debe tener al menos 3 caracteres.")
        if not validar_email(correo):
            errores.append("El formato del correo electrónico no es válido.")
        if len(password) < 6:
            errores.append("La contraseña debe tener al menos 6 caracteres.")
        if usuario.upper() == ADMIN_USER.upper():
            errores.append("Ese nombre de usuario no está disponible.")

        if errores:
            return render_template('registro.html', errores=errores,
                                   username=usuario, email=correo)

        try:
            hashed = generate_password_hash(password)  # RNF-02: cifrado
            con = get_db()
            con.execute(
                "INSERT INTO usuarios (username, email, password, es_admin, activo) VALUES (?,?,?,0,1)",
                (usuario, correo, hashed)
            )
            con.commit()
            con.close()
            registrar_bitacora(usuario, "REGISTRO", f"Nuevo usuario registrado: {correo}")
            return redirect('/login')
        except sqlite3.IntegrityError:
            return render_template('registro.html',
                                   errores=["El usuario o correo ya están registrados."],
                                   username=usuario, email=correo)

    return render_template('registro.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    siguiente = request.args.get('next', '/')
    if request.method == 'POST':
        usuario_o_email = request.form.get('username', '').strip()
        password        = request.form.get('password', '')
        siguiente       = request.form.get('next') or '/'

        # RF-17: Validar campos vacíos
        if not usuario_o_email or not password:
            return render_template('login.html', error="Completa todos los campos.", next=siguiente)

        con = get_db()
        row = con.execute(
            "SELECT username, password, es_admin, activo FROM usuarios WHERE (username=? OR email=?)",
            (usuario_o_email, usuario_o_email)
        ).fetchone()
        con.close()

        # RF-01: Autenticar con credenciales; RF-04: verificar que esté activo
        if row and row['activo'] and check_password_hash(row['password'], password):
            session['usuario']       = row['username']
            session['es_admin']      = bool(row['es_admin'])
            session['ultimo_acceso'] = time.time()  # RNF-24
            registrar_bitacora(row['username'], "LOGIN", "Inicio de sesión exitoso")
            return redirect(siguiente or '/')

        # Distinguir si la cuenta está desactivada
        if row and not row['activo']:
            return render_template('login.html', error="Esta cuenta está desactivada.", next=siguiente)

        registrar_bitacora(usuario_o_email, "LOGIN_FALLIDO", "Intento de acceso fallido")
        return render_template('login.html', error="Usuario o contraseña incorrectos.", next=siguiente)

    return render_template('login.html', next=siguiente)


@app.route('/logout')
def logout():
    """RF-25 / RNF-25: Cerrar sesión de forma segura."""
    usuario = session.get('usuario', 'desconocido')
    session.clear()  # Elimina todas las credenciales temporales
    registrar_bitacora(usuario, "LOGOUT", "Sesión cerrada")
    return redirect('/')


# ── DASHBOARD (solo admin) ────────────────────────────────────

@app.route('/dashboard')
def dashboard():
    verificar_sesion()
    if not session.get('es_admin'):
        return redirect('/login')

    con = get_db()
    usuarios        = con.execute(
        "SELECT id, username, email, es_admin, activo, created_at FROM usuarios ORDER BY id DESC"
    ).fetchall()
    total_usuarios  = con.execute("SELECT COUNT(*) FROM usuarios WHERE activo=1").fetchone()[0]
    total_mensajes  = con.execute("SELECT COUNT(*) FROM mensajes WHERE leido=0").fetchone()[0]
    # RF-15 / RF-20: Historial de bitácora reciente
    bitacora        = con.execute(
        "SELECT usuario, accion, detalle, fecha FROM bitacora ORDER BY id DESC LIMIT 50"
    ).fetchall()
    mensajes        = con.execute(
        "SELECT id, nombre, email, mensaje, leido, fecha FROM mensajes ORDER BY id DESC LIMIT 20"
    ).fetchall()

    # Proceso 15/19: Pedidos e ingresos (control financiero)
    pedidos = con.execute('''
        SELECT p.id, p.usuario, p.total, p.metodo_pago, p.estado, p.fecha,
               (SELECT COUNT(*) FROM pedido_items pi WHERE pi.pedido_id = p.id) AS items
        FROM pedidos p ORDER BY p.id DESC LIMIT 50
    ''').fetchall()
    total_pedidos   = con.execute("SELECT COUNT(*) FROM pedidos").fetchone()[0]
    ingresos_totales = con.execute("SELECT COALESCE(SUM(total),0) FROM pedidos").fetchone()[0]

    # Proceso 18: Reclamos, devoluciones y garantías
    reclamos = con.execute('''
        SELECT r.id, r.usuario, r.motivo, r.detalle, r.estado, r.respuesta, r.fecha,
               pi.juego_nombre, pi.plataforma, pi.id AS pedido_item_id
        FROM reclamos r
        JOIN pedido_items pi ON pi.id = r.pedido_item_id
        ORDER BY r.id DESC LIMIT 50
    ''').fetchall()
    reclamos_abiertos = con.execute("SELECT COUNT(*) FROM reclamos WHERE estado='abierto'").fetchone()[0]

    # Proceso 8/9: Inventario de keys por juego
    inventario = []
    for j in JUEGOS:
        disp = con.execute("SELECT COUNT(*) FROM claves WHERE juego_id=? AND estado='disponible'", (j["id"],)).fetchone()[0]
        asig = con.execute("SELECT COUNT(*) FROM claves WHERE juego_id=? AND estado='asignada'", (j["id"],)).fetchone()[0]
        inval = con.execute("SELECT COUNT(*) FROM claves WHERE juego_id=? AND estado='invalida'", (j["id"],)).fetchone()[0]
        inventario.append({
            "nombre": j["nombre"], "plataforma": j["plataforma"],
            "disponibles": disp, "asignadas": asig, "invalidas": inval,
            "stock_bajo": disp < STOCK_MINIMO,
        })

    con.close()

    total_carritos = 1 if session.get('carrito') else 0

    return render_template('dashboard.html', sesion=session,
                           usuarios=usuarios,
                           total_usuarios=total_usuarios,
                           total_carritos=total_carritos,
                           total_mensajes=total_mensajes,
                           bitacora=bitacora,
                           mensajes=mensajes,
                           pedidos=pedidos,
                           total_pedidos=total_pedidos,
                           ingresos_totales=ingresos_totales,
                           reclamos=reclamos,
                           reclamos_abiertos=reclamos_abiertos,
                           inventario=inventario,
                           motivos_reclamo=MOTIVOS_RECLAMO)


@app.route('/dashboard/desactivar/<int:uid>', methods=['POST'])
def desactivar_usuario(uid):
    """RF-04 / RNF-04: Desactiva usuario sin eliminar su información histórica."""
    verificar_sesion()
    if not session.get('es_admin'):
        return redirect('/login')

    con = get_db()
    row = con.execute("SELECT username FROM usuarios WHERE id=?", (uid,)).fetchone()
    if row and row['username'] == ADMIN_USER:
        con.close()
        return redirect('/dashboard')

    if row:
        con.execute("UPDATE usuarios SET activo=0 WHERE id=?", (uid,))
        con.commit()
        registrar_bitacora(
            session['usuario'], "DESACTIVAR_USUARIO",
            f"Usuario desactivado: {row['username']} (ID {uid})"
        )
    con.close()
    return redirect('/dashboard')


@app.route('/dashboard/activar/<int:uid>', methods=['POST'])
def activar_usuario(uid):
    """RF-03: Reactivar un usuario desactivado."""
    verificar_sesion()
    if not session.get('es_admin'):
        return redirect('/login')

    con = get_db()
    row = con.execute("SELECT username FROM usuarios WHERE id=?", (uid,)).fetchone()
    if row:
        con.execute("UPDATE usuarios SET activo=1 WHERE id=?", (uid,))
        con.commit()
        registrar_bitacora(
            session['usuario'], "ACTIVAR_USUARIO",
            f"Usuario reactivado: {row['username']} (ID {uid})"
        )
    con.close()
    return redirect('/dashboard')


@app.route('/dashboard/mensaje/leido/<int:mid>', methods=['POST'])
def marcar_leido(mid):
    """RF-27: Marcar mensaje/incidencia como leído."""
    verificar_sesion()
    if not session.get('es_admin'):
        return redirect('/login')
    con = get_db()
    con.execute("UPDATE mensajes SET leido=1 WHERE id=?", (mid,))
    con.commit()
    con.close()
    registrar_bitacora(session['usuario'], "LEER_MENSAJE", f"Mensaje #{mid} marcado como leído")
    return redirect('/dashboard#mensajes')


@app.route('/dashboard/reclamo/resolver/<int:rid>', methods=['POST'])
def resolver_reclamo(rid):
    """Proceso 18: Evaluación del caso y resolución del reclamo (con opción de
       reemplazar la key si era inválida o duplicada) + cierre y documentación."""
    verificar_sesion()
    if not session.get('es_admin'):
        return redirect('/login')

    respuesta  = request.form.get('respuesta', '').strip() or "Caso revisado y resuelto por soporte."
    reemplazar = request.form.get('reemplazar') == 'on'

    con = get_db()
    reclamo = con.execute("SELECT * FROM reclamos WHERE id=?", (rid,)).fetchone()
    if reclamo:
        if reemplazar:
            item = con.execute("SELECT * FROM pedido_items WHERE id=?", (reclamo['pedido_item_id'],)).fetchone()
            if item:
                if item['clave_id']:
                    con.execute("UPDATE claves SET estado='invalida' WHERE id=?", (item['clave_id'],))
                nueva_clave_id = asignar_clave(con, item['juego_id'], item['plataforma'], session['usuario'])
                con.execute("UPDATE pedido_items SET clave_id=? WHERE id=?", (nueva_clave_id, item['id']))
                registrar_bitacora(session['usuario'], "KEY_REEMPLAZADA",
                                    f"Reclamo #{rid}: nueva key asignada para pedido_item #{item['id']}", con=con)

        con.execute(
            "UPDATE reclamos SET estado='resuelto', respuesta=? WHERE id=?",
            (respuesta, rid)
        )
        registrar_bitacora(session['usuario'], "RECLAMO_RESUELTO", f"Reclamo #{rid} cerrado y documentado.", con=con)
        con.commit()
    con.close()
    return redirect('/dashboard#reclamos')


# ── PÁGINAS PRINCIPALES ───────────────────────────────────────

@app.route('/')
def inicio():
    verificar_sesion()
    con = get_db()
    catalogo = catalogo_enriquecido(con)
    con.close()

    destacados = sorted([j for j in catalogo if j["destacado"]], key=lambda j: -j["rating"])[:3]
    oferta = next((j for j in catalogo if j["oferta_pct"] > 0), None)

    return render_template('inicio.html', sesion=session, destacados=destacados, oferta=oferta)


@app.route('/catalogo')
def catalogo():
    verificar_sesion()
    con = get_db()
    juegos = catalogo_enriquecido(con)
    con.close()
    return render_template('tienda.html', sesion=session, juegos=juegos,
                           cache_version=int(time.time()))


@app.route('/api/resenas/<int:juego_id>')
def api_resenas(juego_id):
    """Devuelve en JSON las reseñas y el promedio de un juego (para el modal)."""
    con = get_db()
    filas = con.execute(
        "SELECT usuario, calificacion, comentario, fecha FROM resenas WHERE juego_id=? ORDER BY id DESC",
        (juego_id,)
    ).fetchall()
    promedio, total = calcular_rating(con, juego_id)
    con.close()
    juego = JUEGOS_POR_ID.get(juego_id)
    return jsonify({
        "juego": juego["nombre"] if juego else "",
        "promedio": promedio,
        "total": total,
        "resenas": [dict(f) for f in filas],
        "logueado": bool(session.get('usuario')),
    })


@app.route('/resena', methods=['POST'])
def agregar_resena():
    """Reseñas y calificaciones de juegos: solo usuarios con sesión activa pueden opinar."""
    verificar_sesion()
    if not session.get('usuario'):
        return jsonify({"ok": False, "error": "Debes iniciar sesión para calificar un juego."}), 401

    juego_id = request.form.get('juego_id', type=int)
    calificacion = request.form.get('calificacion', type=int)
    comentario = request.form.get('comentario', '').strip()

    if juego_id not in JUEGOS_POR_ID or not calificacion or not (1 <= calificacion <= 5):
        return jsonify({"ok": False, "error": "Datos de reseña inválidos."}), 400

    con = get_db()
    con.execute(
        "INSERT INTO resenas (juego_id, usuario, calificacion, comentario) VALUES (?,?,?,?)",
        (juego_id, session['usuario'], calificacion, comentario)
    )
    con.commit()
    con.close()
    registrar_bitacora(session['usuario'], "NUEVA_RESENA",
                        f"{JUEGOS_POR_ID[juego_id]['nombre']} — calificación {calificacion}/5")
    return jsonify({"ok": True})


@app.route('/contacto', methods=['GET', 'POST'])
def contacto():
    """RF-26 / RNF-26: Guardar mensajes de contacto como incidencias."""
    verificar_sesion()
    if request.method == 'POST':
        nombre  = request.form.get('nombre', '').strip()
        email   = request.form.get('email', '').strip()
        mensaje = request.form.get('mensaje', '').strip()

        # RF-17: Validar campos uno por uno, con mensajes específicos
        errores = []
        if not nombre:
            errores.append("Falta tu nombre.")
        if not mensaje:
            errores.append("Falta el mensaje.")
        if not validar_email(email):
            errores.append(f"El correo '{email}' no tiene un formato válido.")

        if errores:
            return render_template('contacto.html', sesion=session,
                                   error=" ".join(errores),
                                   nombre=nombre, email=email, mensaje=mensaje)

        try:
            con = get_db()
            con.execute(
                "INSERT INTO mensajes (nombre, email, mensaje) VALUES (?,?,?)",
                (nombre, email, mensaje)
            )
            con.commit()
            nuevo_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
            con.close()
            registrar_bitacora(nombre, "MENSAJE_CONTACTO", f"Mensaje de {email}")
            print(f"[CONTACTO] Mensaje #{nuevo_id} guardado correctamente: {nombre} / {email}")
            return render_template('contacto.html', sesion=session,
                                   ok="¡Mensaje enviado! Te responderemos pronto.")
        except Exception as e:
            print(f"[CONTACTO] ERROR al guardar mensaje: {e}")
            return render_template('contacto.html', sesion=session,
                                   error="Ocurrió un error al guardar tu mensaje. Intenta de nuevo.",
                                   nombre=nombre, email=email, mensaje=mensaje)

    return render_template('contacto.html', sesion=session)


@app.route('/guia-compra-segura')
def guia_compra_segura():
    """Medio: 'Guías de compra segura' — promueve hábitos de compra digital seguros."""
    verificar_sesion()
    return render_template('guia_compra_segura.html', sesion=session)


@app.route('/garantias')
def garantias():
    """Medio: 'Política de devoluciones clara' / soporte postventa."""
    verificar_sesion()
    return render_template('garantias.html', sesion=session)


# ── CARRITO ───────────────────────────────────────────────────

@app.route('/agregar_al_carrito', methods=['POST'])
def agregar_al_carrito():
    """Proceso 14: Recepción del pedido (carrito). El producto y su precio se
       leen SIEMPRE del catálogo del servidor, nunca de lo enviado por el cliente."""
    verificar_sesion()
    juego_id = request.form.get('id', type=int)
    juego = JUEGOS_POR_ID.get(juego_id)
    if not juego:
        return redirect('/catalogo')

    prod = {
        'id':         juego['id'],
        'nombre':     juego['nombre'],
        'precio':     juego['precio'],
        'img':        juego['img'],
        'plataforma': juego['plataforma'],
        'cantidad':   1,
    }
    carrito = session.get('carrito', [])
    for item in carrito:
        if item['id'] == prod['id']:
            item['cantidad'] += 1
            break
    else:
        carrito.append(prod)
    session['carrito'] = carrito
    return redirect('/catalogo')


@app.route('/carrito')
def ver_carrito():
    verificar_sesion()
    carrito = session.get('carrito', [])
    total   = sum(i['precio'] * i['cantidad'] for i in carrito)
    return render_template('carrito.html', carrito=carrito, total=total,
                           sesion=session, cache_version=int(time.time()))


@app.route('/carrito/incrementar/<int:id_prod>', methods=['POST'])
def incrementar_carrito(id_prod):
    """Proceso 14: Validación de productos seleccionados — ajustar cantidad."""
    carrito = session.get('carrito', [])
    for item in carrito:
        if item['id'] == id_prod:
            item['cantidad'] += 1
            break
    session['carrito'] = carrito
    return redirect('/carrito')


@app.route('/carrito/decrementar/<int:id_prod>', methods=['POST'])
def decrementar_carrito(id_prod):
    carrito = session.get('carrito', [])
    nuevo_carrito = []
    for item in carrito:
        if item['id'] == id_prod:
            item['cantidad'] -= 1
            if item['cantidad'] <= 0:
                continue
        nuevo_carrito.append(item)
    session['carrito'] = nuevo_carrito
    return redirect('/carrito')


@app.route('/eliminar_del_carrito/<int:id_prod>', methods=['POST'])
def eliminar_del_carrito(id_prod):
    if 'carrito' in session:
        session['carrito'] = [i for i in session['carrito'] if i['id'] != id_prod]
    return redirect('/carrito')


# ── PAGO Y ENTREGA DE KEYS ─────────────────────────────────────

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    """Proceso 15/16: Gestión de cobro y pagos + Entrega digital de la key.
       Cubre: selección del medio de pago (tarjeta, Yape, Plin), validación,
       registro del pago, generación/asignación de la key, verificación final,
       envío de la key al usuario y confirmación de entrega."""
    verificar_sesion()
    if not session.get('usuario'):
        return redirect(f"/login?next=/checkout")

    carrito = session.get('carrito', [])
    if not carrito:
        return redirect('/carrito')
    total = sum(i['precio'] * i['cantidad'] for i in carrito)

    if request.method == 'POST':
        metodo = request.form.get('metodo_pago', '')
        errores = []

        if metodo == 'tarjeta':
            numero = re.sub(r'\s+', '', request.form.get('numero_tarjeta', ''))
            venc   = request.form.get('vencimiento', '').strip()
            cvv    = request.form.get('cvv', '').strip()
            if not re.fullmatch(r'\d{16}', numero):
                errores.append("El número de tarjeta debe tener 16 dígitos.")
            if not re.fullmatch(r'(0[1-9]|1[0-2])\/\d{2}', venc):
                errores.append("La fecha de vencimiento debe tener el formato MM/AA.")
            if not re.fullmatch(r'\d{3,4}', cvv):
                errores.append("El CVV debe tener 3 o 4 dígitos.")
        elif metodo in ('yape', 'plin'):
            telefono = request.form.get('telefono', '').strip()
            if not re.fullmatch(r'9\d{8}', telefono):
                errores.append(f"Ingresa un número de celular peruano válido para confirmar en {metodo.capitalize()}.")
        else:
            errores.append("Selecciona un medio de pago.")

        if errores:
            return render_template('checkout.html', sesion=session, carrito=carrito,
                                   total=total, errores=errores, metodo=metodo)

        # 1. Selección del medio de pago + registro del pago (Proceso 15)
        con = get_db()
        cur = con.execute(
            "INSERT INTO pedidos (usuario, total, metodo_pago, estado) VALUES (?,?,?, 'pagado')",
            (session['usuario'], total, metodo)
        )
        pedido_id = cur.lastrowid
        registrar_bitacora(session['usuario'], "PAGO_APROBADO",
                            f"Pedido #{pedido_id} — S/. {total:.2f} vía {metodo}", con=con)

        # 2-4. Generación/asignación de la key, verificación final y envío (Proceso 16)
        for item in carrito:
            for _ in range(item['cantidad']):
                clave_id = asignar_clave(con, item['id'], item['plataforma'], session['usuario'])
                con.execute(
                    "INSERT INTO pedido_items (pedido_id, juego_id, juego_nombre, plataforma, precio, clave_id) "
                    "VALUES (?,?,?,?,?,?)",
                    (pedido_id, item['id'], item['nombre'], item['plataforma'], item['precio'], clave_id)
                )
        registrar_bitacora(session['usuario'], "KEY_VERIFICADA_Y_ENVIADA",
                            f"Pedido #{pedido_id}: keys verificadas y entregadas al usuario.", con=con)

        # 5. Confirmación de entrega (Proceso 16)
        con.execute("UPDATE pedidos SET estado='entregado' WHERE id=?", (pedido_id,))
        registrar_bitacora(session['usuario'], "PEDIDO_ENTREGADO",
                            f"Pedido #{pedido_id} confirmado y entregado.", con=con)
        con.commit()
        con.close()

        session['carrito'] = []
        return redirect(f"/pedido/{pedido_id}")

    return render_template('checkout.html', sesion=session, carrito=carrito, total=total, errores=[], metodo='')


@app.route('/pedido/<int:pedido_id>')
def ver_pedido(pedido_id):
    """Confirmación de entrega: muestra las keys asignadas a cada juego del pedido."""
    verificar_sesion()
    con = get_db()
    pedido = con.execute("SELECT * FROM pedidos WHERE id=?", (pedido_id,)).fetchone()
    if not pedido or (pedido['usuario'] != session.get('usuario') and not session.get('es_admin')):
        con.close()
        return redirect('/mis_pedidos')

    items = con.execute('''
        SELECT pi.id, pi.juego_nombre, pi.plataforma, pi.precio, c.clave,
               (SELECT COUNT(*) FROM reclamos WHERE pedido_item_id = pi.id) AS tiene_reclamo
        FROM pedido_items pi
        LEFT JOIN claves c ON c.id = pi.clave_id
        WHERE pi.pedido_id = ?
    ''', (pedido_id,)).fetchall()
    con.close()

    return render_template('pedido_confirmacion.html', sesion=session, pedido=pedido, items=items,
                           motivos_reclamo=MOTIVOS_RECLAMO)


@app.route('/mis_pedidos')
def mis_pedidos():
    """Proceso 17: Servicio postventa — historial de compras del usuario."""
    verificar_sesion()
    if not session.get('usuario'):
        return redirect('/login?next=/mis_pedidos')

    con = get_db()
    pedidos = con.execute('''
        SELECT p.id, p.total, p.metodo_pago, p.estado, p.fecha,
               (SELECT COUNT(*) FROM pedido_items pi WHERE pi.pedido_id = p.id) AS items
        FROM pedidos p WHERE p.usuario = ? ORDER BY p.id DESC
    ''', (session['usuario'],)).fetchall()
    con.close()
    return render_template('mis_pedidos.html', sesion=session, pedidos=pedidos)


@app.route('/reclamo', methods=['POST'])
def crear_reclamo():
    """Proceso 18: Registro del reclamo (key inválida, duplicada, no recibida, etc.)."""
    verificar_sesion()
    if not session.get('usuario'):
        return redirect('/login')

    pedido_item_id = request.form.get('pedido_item_id', type=int)
    motivo  = request.form.get('motivo', '')
    detalle = request.form.get('detalle', '').strip()

    con = get_db()
    item = con.execute(
        "SELECT pi.*, p.usuario AS pedido_usuario FROM pedido_items pi "
        "JOIN pedidos p ON p.id = pi.pedido_id WHERE pi.id=?",
        (pedido_item_id,)
    ).fetchone()

    if item and item['pedido_usuario'] == session['usuario'] and motivo in MOTIVOS_RECLAMO:
        con.execute(
            "INSERT INTO reclamos (pedido_item_id, usuario, motivo, detalle) VALUES (?,?,?,?)",
            (pedido_item_id, session['usuario'], motivo, detalle)
        )
        con.commit()
        registrar_bitacora(session['usuario'], "RECLAMO_REGISTRADO",
                            f"{motivo} — {item['juego_nombre']} (pedido_item #{pedido_item_id})")
    con.close()
    return redirect(f"/pedido/{item['pedido_id']}" if item else '/mis_pedidos')


# ── ARCHIVOS ESTÁTICOS ────────────────────────────────────────

@app.route("/css/<path:filename>")
def css_files(filename):
    return send_from_directory("css", filename)

@app.route("/js/<path:filename>")
def js_files(filename):
    return send_from_directory("js", filename)

@app.route("/img/<path:filename>")
def img_files(filename):
    return send_from_directory("img", filename)

@app.route("/vendor/<path:filename>")
def vendor_files(filename):
    return send_from_directory("vendor", filename)


inicializar_bd()


if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port, debug=False)
