# Aula Virtual - Backend

Este backend es una API mínima para un aula virtual con roles, tareas y entregas de archivos.

Requisitos:

- Python 3.8+
- Crear un entorno virtual

Instalación rápida:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Ejecutar la API:

```bash
export FLASK_APP=app.py
export FLASK_ENV=development
flask run --host=0.0.0.0 --port=5000
```

Rutas importantes:

- `POST /api/registro` : registrar usuario (JSON: nombre, email, password, rol)
- `POST /api/login` : obtener token JWT (JSON: email, password)
- `POST /api/cursos` : crear curso (profesor, protegido por JWT)
- `GET /api/cursos` : listar cursos
- `POST /api/cursos/<id>/matricular` : matricularse en curso (estudiante, JWT)
- `POST /api/cursos/<id>/tareas` : crear tarea (profesor, JWT)
- `GET /api/cursos/<id>/tareas` : listar tareas del curso
- `POST /api/tareas/<id>/entregar` : entregar tarea (multipart/form-data con campo `file`, estudiante, JWT)
- `GET /api/tareas/<id>/entregas` : listar entregas de una tarea (profesor, JWT)
- `GET /api/descargar/<filename>` : descargar archivo subido

Archivos subidos:

Se guardan en la carpeta `uploads/` en la raíz del proyecto.

Notas de seguridad:

- Cambia `JWT_SECRET_KEY` en `app.py` antes de producción.
- Revisa `ALLOWED_EXTENSIONS` para permitir solo los tipos necesarios.
