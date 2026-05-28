# app.py
from flask import Flask, request, jsonify, send_from_directory
from models import db, Usuario, Curso, Tarea, Entrega
# Importaciones de JWT
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
# NUEVO: Importación de CORS
from flask_cors import CORS
import os
from werkzeug.utils import secure_filename
import uuid
from datetime import datetime
import json

app = Flask(__name__)

# NUEVO: Activamos CORS para permitir peticiones desde Flutter web
CORS(app)

# Configuración de BD y JWT
# Render nos dará una variable de entorno llamada DATABASE_URL. Si no existe, usa SQLite local.
database_url = os.environ.get('DATABASE_URL', 'sqlite:///aula_virtual.db')
if database_url.startswith('postgres://'):
    database_url = database_url.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Configuración de carpeta para subidas
UPLOAD_FOLDER = os.path.join(os.getcwd(), 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'zip', 'png', 'jpg', 'jpeg'}

VALID_ROLES = ['estudiante', 'profesor', 'administrador', 'coordinador']

# Configuración de la llave secreta para los tokens (¡Cámbiala en producción!)
app.config['JWT_SECRET_KEY'] = 'super-secreta-llave-aula-ubuntu'
jwt = JWTManager(app)

db.init_app(app)

with app.app_context():
    # IMPORTANTE: He comentado drop_all() para que NO borre al profesor que ya creaste.
    # db.drop_all() 
    db.create_all()
    print("Base de datos del Aula Virtual inicializada con seguridad.")


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --- RUTAS DE AUTENTICACIÓN ---

@app.route('/api/registro', methods=['POST'])
def registrar_usuario():
    datos = request.get_json()
    
    # Verificamos que el email no exista ya
    if Usuario.query.filter_by(email=datos.get('email')).first():
        return jsonify({"error": "El correo ya está registrado"}), 400

    rol = datos.get('rol', 'estudiante')
    if rol not in VALID_ROLES:
        rol = 'estudiante'

    nuevo_usuario = Usuario(
        nombre=datos.get('nombre'),
        email=datos.get('email'),
        rol=rol
    )
    # Guardamos la contraseña de forma segura
    nuevo_usuario.set_password(datos.get('password'))
    
    db.session.add(nuevo_usuario)
    db.session.commit()
    return jsonify({"mensaje": "Usuario registrado exitosamente"}), 201

@app.route('/api/login', methods=['POST'])
def login():
    datos = request.get_json()
    email = datos.get('email')
    password = datos.get('password')
    
    # Buscamos al usuario por correo
    usuario = Usuario.query.filter_by(email=email).first()
    
    # Si el usuario no existe o la contraseña es incorrecta
    if not usuario or not usuario.check_password(password):
        return jsonify({"error": "Credenciales inválidas"}), 401
        
    # Generamos el Token de Acceso con los datos vitales del usuario
    import json
    identidad = json.dumps({'id': usuario.id, 'rol': usuario.rol})
    token_acceso = create_access_token(identity=identidad)
    
    return jsonify({"token": token_acceso, "usuario": usuario.to_dict()}), 200

# --- RUTAS PROTEGIDAS ---

@app.route('/api/cursos', methods=['POST'])
@jwt_required() # Requiere un token válido en el encabezado
def crear_curso():
    import json
    usuario_actual = json.loads(get_jwt_identity())
    datos = request.get_json()
    
    # Validamos que profesores, administradores y coordinadores puedan crear cursos
    if usuario_actual['rol'] not in ['profesor', 'administrador', 'coordinador']:
        return jsonify({"error": "Acceso denegado. Solo los profesores, administradores o coordinadores pueden crear cursos."}), 403

    # Si es administrador o coordinador, requiere que se envíe el profesor_id
    if usuario_actual['rol'] in ['administrador', 'coordinador']:
        profesor_id = datos.get('profesor_id')
        if not profesor_id:
            return jsonify({"error": "El administrador o coordinador debe asignar un profesor (profesor_id) al curso."}), 400
        # Validamos que el usuario asignado sea realmente un profesor
        profesor = Usuario.query.get(profesor_id)
        if not profesor or profesor.rol != 'profesor':
            return jsonify({"error": "El usuario asignado no existe o no es profesor."}), 400
    else:
        # Si es profesor, se asigna a sí mismo
        profesor_id = usuario_actual['id']

    nuevo_curso = Curso(
        titulo=datos.get('titulo'),
        descripcion=datos.get('descripcion'),
        profesor_id=profesor_id 
    )
    db.session.add(nuevo_curso)
    db.session.commit()
    return jsonify({"mensaje": "Curso creado", "curso": nuevo_curso.to_dict()}), 201

# --- RUTAS DE ADMINISTRACIÓN ---

@app.route('/api/admin/matricular', methods=['POST'])
@jwt_required()
def admin_matricular_estudiante():
    import json
    usuario_actual = json.loads(get_jwt_identity())
    
    if usuario_actual['rol'] not in ['administrador', 'coordinador']:
        return jsonify({"error": "Acceso denegado. Solo administradores o coordinadores pueden matricular estudiantes manualmente."}), 403

    datos = request.get_json()
    curso_id = datos.get('curso_id')
    estudiante_id = datos.get('estudiante_id')

    if not curso_id or not estudiante_id:
        return jsonify({"error": "Debe proporcionar curso_id y estudiante_id"}), 400

    curso = Curso.query.get(curso_id)
    estudiante = Usuario.query.get(estudiante_id)

    if not curso:
        return jsonify({"error": "Curso no encontrado"}), 404
    if not estudiante or estudiante.rol != 'estudiante':
        return jsonify({"error": "Estudiante no encontrado o el usuario no es un estudiante"}), 404

    if estudiante in curso.estudiantes:
        return jsonify({'mensaje': 'El estudiante ya está matriculado en este curso'}), 200

    curso.estudiantes.append(estudiante)
    db.session.commit()
    return jsonify({'mensaje': 'Estudiante matriculado correctamente por el administrador'}), 200

@app.route('/api/usuarios', methods=['GET'])
@jwt_required()
def listar_usuarios():
    import json
    usuario_actual = json.loads(get_jwt_identity())
    if usuario_actual['rol'] not in ['administrador', 'coordinador']:
        return jsonify({"error": "Acceso denegado. Solo administradores o coordinadores pueden ver la lista de usuarios."}), 403

    # Permite filtrar por rol (ej: /api/usuarios?rol=profesor)
    rol_filtro = request.args.get('rol')
    if rol_filtro:
        usuarios = Usuario.query.filter_by(rol=rol_filtro).all()
    else:
        usuarios = Usuario.query.all()

    return jsonify([u.to_dict() for u in usuarios]), 200

@app.route('/api/cursos', methods=['GET'])
def listar_cursos():
    # Esta ruta es pública, cualquiera puede ver los cursos
    cursos = Curso.query.all()
    return jsonify([curso.to_dict() for curso in cursos]), 200


@app.route('/api/cursos/<int:curso_id>/matricular', methods=['POST'])
@jwt_required()
def matricular_curso(curso_id):
    identidad = json.loads(get_jwt_identity())
    usuario = Usuario.query.get(identidad['id'])
    curso = Curso.query.get_or_404(curso_id)

    # Solo estudiantes se matriculan (profesor no tiene sentido)
    if usuario.rol != 'estudiante':
        return jsonify({'error': 'Solo estudiantes pueden matricularse'}), 403

    if usuario in curso.estudiantes:
        return jsonify({'mensaje': 'Ya matriculado'}), 200

    curso.estudiantes.append(usuario)
    db.session.commit()
    return jsonify({'mensaje': 'Matriculado correctamente'}), 200


@app.route('/api/cursos/<int:curso_id>/tareas', methods=['POST'])
@jwt_required()
def crear_tarea(curso_id):
    identidad = json.loads(get_jwt_identity())
    if identidad['rol'] != 'profesor':
        return jsonify({'error': 'Acceso denegado. Solo profesores.'}), 403

    curso = Curso.query.get_or_404(curso_id)
    datos = request.get_json()
    fecha = None
    if datos.get('fecha_entrega'):
        try:
            fecha = datetime.fromisoformat(datos.get('fecha_entrega'))
        except Exception:
            fecha = None

    nueva = Tarea(
        titulo=datos.get('titulo'),
        descripcion=datos.get('descripcion'),
        fecha_entrega=fecha,
        curso_id=curso.id,
        creador_id=identidad['id']
    )
    db.session.add(nueva)
    db.session.commit()
    return jsonify({'mensaje': 'Tarea creada', 'tarea': nueva.to_dict()}), 201


@app.route('/api/cursos/<int:curso_id>/tareas', methods=['GET'])
def listar_tareas_curso(curso_id):
    curso = Curso.query.get_or_404(curso_id)
    tareas = Tarea.query.filter_by(curso_id=curso.id).all()
    return jsonify([t.to_dict() for t in tareas]), 200


@app.route('/api/tareas/<int:tarea_id>/entregar', methods=['POST'])
@jwt_required()
def entregar_tarea(tarea_id):
    identidad = json.loads(get_jwt_identity())
    usuario = Usuario.query.get(identidad['id'])
    if usuario.rol != 'estudiante':
        return jsonify({'error': 'Solo estudiantes pueden entregar tareas'}), 403

    tarea = Tarea.query.get_or_404(tarea_id)

    # Verificar archivo en multipart
    if 'file' not in request.files:
        return jsonify({'error': 'No se encontró archivo en la petición'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'Nombre de archivo vacío'}), 400

    if file and allowed_file(file.filename):
        original = secure_filename(file.filename)
        unique_name = f"{uuid.uuid4().hex}_{original}"
        destino = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
        file.save(destino)

        entrega = Entrega(
            tarea_id=tarea.id,
            estudiante_id=usuario.id,
            filename=unique_name,
            original_filename=original
        )
        db.session.add(entrega)
        db.session.commit()
        return jsonify({'mensaje': 'Entrega realizada', 'entrega': entrega.to_dict()}), 201
    else:
        return jsonify({'error': 'Tipo de archivo no permitido'}), 400


@app.route('/api/tareas/<int:tarea_id>/entregas', methods=['GET'])
@jwt_required()
def listar_entregas(tarea_id):
    identidad = json.loads(get_jwt_identity())
    tarea = Tarea.query.get_or_404(tarea_id)

    # Solo el profesor creador puede ver las entregas
    if identidad['rol'] != 'profesor' or identidad['id'] != tarea.creador_id:
        return jsonify({'error': 'Acceso denegado'}), 403

    entregas = Entrega.query.filter_by(tarea_id=tarea.id).all()
    return jsonify([e.to_dict() for e in entregas]), 200


@app.route('/api/descargar/<path:filename>', methods=['GET'])
def descargar_archivo(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)


# Ruta raíz: si existe la build web del frontend, se sirve; si no, devolvemos lista de endpoints
# Buscamos la carpeta Frontend suiendo un nivel hacia arriba desde Backend
FRONTEND_BUILD = os.path.join(os.path.dirname(os.getcwd()), 'Frontend', 'aula_virtual_frontend', 'build', 'web')

if os.path.isdir(FRONTEND_BUILD):
    @app.route('/', defaults={'path': ''})
    @app.route('/<path:path>')
    def serve_frontend(path):
        # Si el archivo solicitado existe en la build, servirlo; si no, servir index.html
        target = os.path.join(FRONTEND_BUILD, path)
        if path and os.path.exists(target) and os.path.isfile(target):
            return send_from_directory(FRONTEND_BUILD, path)
        return send_from_directory(FRONTEND_BUILD, 'index.html')
else:
    @app.route('/')
    def index():
        # Mostrar endpoints disponibles para facilitar pruebas desde el navegador
        rutas = [rule.rule for rule in app.url_map.iter_rules() if not rule.rule.startswith('/static')]
        return jsonify({'mensaje': 'API Aula Virtual', 'endpoints': sorted(rutas)})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)