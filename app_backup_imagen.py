from flask import Flask, request, redirect, session
from werkzeug.utils import secure_filename
from html import escape
import boto3
import os
import uuid
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "secret")

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
S3_BUCKET = os.getenv("S3_BUCKET", "lab06-usuarios-marcelo")
DYNAMODB_TABLE = os.getenv("DYNAMODB_TABLE", "UsuariosLab06")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")

dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
s3 = boto3.client("s3", region_name=AWS_REGION)
table = dynamodb.Table(DYNAMODB_TABLE)


def login_required():
    return session.get("admin_logged") is True


def generar_url_imagen(image_key):
    if not image_key:
        return ""
    try:
        return s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": S3_BUCKET, "Key": image_key},
            ExpiresIn=3600
        )
    except Exception:
        return ""


def subir_imagen_s3(file):
    if not file or file.filename == "":
        return ""

    filename = secure_filename(file.filename)
    extension = filename.split(".")[-1].lower()
    image_key = f"usuarios/{uuid.uuid4()}.{extension}"

    s3.upload_fileobj(
        file,
        S3_BUCKET,
        image_key,
        ExtraArgs={"ContentType": file.content_type}
    )

    return image_key


@app.route("/")
def home():
    if not login_required():
        return redirect("/login")
    return redirect("/usuarios")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""

    if request.method == "POST":
        usuario = request.form.get("usuario")
        password = request.form.get("password")

        if usuario == ADMIN_USER and password == ADMIN_PASSWORD:
            session["admin_logged"] = True
            return redirect("/usuarios")
        else:
            error = "Credenciales incorrectas"

    return f"""
    <html>
    <head>
        <title>Lab06 - Login Admin</title>
        <style>
            body {{
                font-family: Arial;
                background: #f4f6f8;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 100vh;
            }}
            .card {{
                background: white;
                padding: 35px;
                width: 360px;
                border-radius: 12px;
                box-shadow: 0 4px 12px rgba(0,0,0,0.12);
            }}
            h1 {{ color: #12355b; text-align:center; }}
            input {{
                width: 100%;
                padding: 11px;
                margin: 10px 0;
                border: 1px solid #ccc;
                border-radius: 6px;
            }}
            button {{
                width: 100%;
                background: #12355b;
                color: white;
                padding: 11px;
                border: none;
                border-radius: 6px;
                cursor: pointer;
            }}
            .error {{ color: red; text-align:center; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h1>Administrador</h1>
            <form method="POST">
                <input name="usuario" placeholder="Usuario" required>
                <input name="password" type="password" placeholder="Contraseña" required>
                <button type="submit">Ingresar</button>
            </form>
            <p class="error">{error}</p>
            <p><b>Usuario:</b> admin</p>
            <p><b>Contraseña:</b> admin123</p>
        </div>
    </body>
    </html>
    """


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


@app.route("/usuarios")
def listar_usuarios():
    if not login_required():
        return redirect("/login")

    response = table.scan()
    usuarios = response.get("Items", [])

    filas = ""

    for u in usuarios:
        user_id = escape(u.get("user_id", ""))
        nombre = escape(u.get("nombre", ""))
        correo = escape(u.get("correo", ""))
        rol = escape(u.get("rol", ""))
        estado = escape(u.get("estado", ""))
        image_key = u.get("image_key", "")
        imagen_url = generar_url_imagen(image_key)

        if imagen_url:
            img_html = f'<img src="{imagen_url}" width="65" height="65" style="object-fit:cover;border-radius:50%;">'
        else:
            img_html = "Sin imagen"

        filas += f"""
        <tr>
            <td>{img_html}</td>
            <td>{nombre}</td>
            <td>{correo}</td>
            <td>{rol}</td>
            <td>{estado}</td>
            <td>
                <a href="/usuarios/editar/{user_id}">Editar</a>
                <a class="danger" href="/usuarios/eliminar/{user_id}" onclick="return confirm('¿Eliminar usuario?')">Eliminar</a>
            </td>
        </tr>
        """

    return f"""
    <html>
    <head>
        <title>Lab06 - Usuarios</title>
        <style>
            body {{
                font-family: Arial;
                background: #f4f6f8;
                padding: 30px;
            }}
            h1 {{ color: #12355b; }}
            .top {{
                display:flex;
                justify-content:space-between;
                align-items:center;
                margin-bottom:20px;
            }}
            a, button {{
                background:#12355b;
                color:white;
                padding:8px 12px;
                text-decoration:none;
                border-radius:5px;
                border:none;
            }}
            .danger {{ background:#b91c1c; }}
            table {{
                width:100%;
                border-collapse:collapse;
                background:white;
            }}
            th, td {{
                border:1px solid #ddd;
                padding:10px;
                text-align:center;
            }}
            th {{
                background:#12355b;
                color:white;
            }}
            .box {{
                background:white;
                padding:20px;
                border-radius:10px;
                box-shadow:0 2px 8px rgba(0,0,0,0.08);
            }}
        </style>
    </head>
    <body>
        <div class="top">
            <h1>Administración de Usuarios</h1>
            <div>
                <a href="/usuarios/nuevo">Crear usuario</a>
                <a class="danger" href="/logout">Cerrar sesión</a>
            </div>
        </div>

        <div class="box">
            <p>CRUD de usuarios con datos almacenados en DynamoDB e imágenes almacenadas en Amazon S3.</p>
            <table>
                <tr>
                    <th>Imagen</th>
                    <th>Nombre</th>
                    <th>Correo</th>
                    <th>Rol</th>
                    <th>Estado</th>
                    <th>Acciones</th>
                </tr>
                {filas}
            </table>
        </div>
    </body>
    </html>
    """


@app.route("/usuarios/nuevo", methods=["GET", "POST"])
def crear_usuario():
    if not login_required():
        return redirect("/login")

    if request.method == "POST":
        user_id = str(uuid.uuid4())
        nombre = request.form.get("nombre", "")
        correo = request.form.get("correo", "")
        rol = request.form.get("rol", "")
        estado = request.form.get("estado", "Activo")
        imagen = request.files.get("imagen")

        image_key = subir_imagen_s3(imagen)

        item = {
            "user_id": user_id,
            "nombre": nombre,
            "correo": correo,
            "rol": rol,
            "estado": estado,
            "image_key": image_key,
            "created_at": datetime.utcnow().isoformat()
        }

        table.put_item(Item=item)
        return redirect("/usuarios")

    return formulario_usuario("Crear usuario", "/usuarios/nuevo")


@app.route("/usuarios/editar/<user_id>", methods=["GET", "POST"])
def editar_usuario(user_id):
    if not login_required():
        return redirect("/login")

    response = table.get_item(Key={"user_id": user_id})
    usuario = response.get("Item")

    if not usuario:
        return "Usuario no encontrado", 404

    if request.method == "POST":
        nombre = request.form.get("nombre", "")
        correo = request.form.get("correo", "")
        rol = request.form.get("rol", "")
        estado = request.form.get("estado", "Activo")
        imagen = request.files.get("imagen")

        image_key = usuario.get("image_key", "")

        if imagen and imagen.filename != "":
            image_key = subir_imagen_s3(imagen)

        table.update_item(
            Key={"user_id": user_id},
            UpdateExpression="""
                SET nombre=:n,
                    correo=:c,
                    rol=:r,
                    estado=:e,
                    image_key=:i,
                    updated_at=:u
            """,
            ExpressionAttributeValues={
                ":n": nombre,
                ":c": correo,
                ":r": rol,
                ":e": estado,
                ":i": image_key,
                ":u": datetime.utcnow().isoformat()
            }
        )

        return redirect("/usuarios")

    return formulario_usuario("Editar usuario", f"/usuarios/editar/{user_id}", usuario)


@app.route("/usuarios/eliminar/<user_id>")
def eliminar_usuario(user_id):
    if not login_required():
        return redirect("/login")

    response = table.get_item(Key={"user_id": user_id})
    usuario = response.get("Item")

    if usuario:
        image_key = usuario.get("image_key", "")
        if image_key:
            try:
                s3.delete_object(Bucket=S3_BUCKET, Key=image_key)
            except Exception:
                pass

    table.delete_item(Key={"user_id": user_id})
    return redirect("/usuarios")


def formulario_usuario(titulo, action, usuario=None):
    usuario = usuario or {}
    nombre = escape(usuario.get("nombre", ""))
    correo = escape(usuario.get("correo", ""))
    rol = escape(usuario.get("rol", ""))
    estado = usuario.get("estado", "Activo")

    activo_selected = "selected" if estado == "Activo" else ""
    inactivo_selected = "selected" if estado == "Inactivo" else ""

    return f"""
    <html>
    <head>
        <title>{titulo}</title>
        <style>
            body {{
                font-family: Arial;
                background:#f4f6f8;
                padding:30px;
            }}
            .card {{
                background:white;
                padding:25px;
                width:500px;
                border-radius:10px;
                box-shadow:0 2px 8px rgba(0,0,0,0.08);
            }}
            h1 {{ color:#12355b; }}
            input, select {{
                width:100%;
                padding:10px;
                margin:8px 0 15px 0;
                border:1px solid #ccc;
                border-radius:5px;
            }}
            button, a {{
                background:#12355b;
                color:white;
                padding:9px 14px;
                text-decoration:none;
                border:none;
                border-radius:5px;
            }}
        </style>
    </head>
    <body>
        <div class="card">
            <h1>{titulo}</h1>
            <form method="POST" action="{action}" enctype="multipart/form-data">
                <label>Nombre:</label>
                <input name="nombre" value="{nombre}" required>

                <label>Correo:</label>
                <input name="correo" type="email" value="{correo}" required>

                <label>Rol:</label>
                <input name="rol" value="{rol}" placeholder="Ejemplo: Analista, Supervisor, Admin" required>

                <label>Estado:</label>
                <select name="estado">
                    <option value="Activo" {activo_selected}>Activo</option>
                    <option value="Inactivo" {inactivo_selected}>Inactivo</option>
                </select>

                <label>Imagen de perfil:</label>
                <input name="imagen" type="file" accept="image/*">

                <button type="submit">Guardar</button>
                <a href="/usuarios">Cancelar</a>
            </form>
        </div>
    </body>
    </html>
    """


@app.route("/health")
def health():
    return {"status": "ok", "service": "lab06"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001)
