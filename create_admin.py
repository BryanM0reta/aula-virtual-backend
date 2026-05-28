from app import app, db
from models import Usuario

with app.app_context():
    admin_email = "admin@admin.com"
    admin = Usuario.query.filter_by(email=admin_email).first()
    
    if not admin:
        print("Creando usuario administrador por defecto...")
        nuevo_admin = Usuario(
            nombre="Administrador Principal",
            email=admin_email,
            rol="administrador"
        )
        nuevo_admin.set_password("admin123")
        db.session.add(nuevo_admin)
        db.session.commit()
        print(f"Administrador creado exitosamente:\nEmail: {admin_email}\nContraseña: admin123")
    else:
        print("El usuario administrador ya existe.")
