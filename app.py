from flask import Flask, request, redirect, session, send_file, abort, url_for
from werkzeug.utils import secure_filename
from html import escape
from io import BytesIO
from datetime import datetime
import boto3
import os
import uuid

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "lab06-secret-key")

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
S3_BUCKET = os.getenv("S3_BUCKET", "lab06-usuarios-marcelo")
DYNAMODB_TABLE = os.getenv("DYNAMODB_TABLE", "UsuariosLab06")

ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")

dynamodb = boto3.resource("dynamodb", region_name=AWS_REGION)
s3 = boto3.client("s3", region_name=AWS_REGION)
table = dynamodb.Table(DYNAMODB_TABLE)


# ==============================
# FUNCIONES AUXILIARES
# ==============================

def is_logged():
    return session.get("admin_logged") is True


def safe(value):
    return escape(str(value or ""))


def subir_imagen_s3(file):
    """
    Sube imagen al bucket S3.
    Retorna el key del objeto guardado.
    """
    if not file or file.filename == "":
        return ""

    filename = secure_filename(file.filename)

    if "." in filename:
        extension = filename.rsplit(".", 1)[1].lower()
    else:
        extension = "jpg"

    image_key = f"usuarios/{uuid.uuid4()}.{extension}"

    s3.upload_fileobj(
        file,
        S3_BUCKET,
        image_key,
        ExtraArgs={
            "ContentType": file.content_type or "image/jpeg"
        }
    )

    return image_key


def generar_url_imagen(image_key):
    """
    La imagen no se muestra directo desde S3.
    Se muestra mediante una ruta Flask: /imagen/<key>
    """
    if not image_key:
        return ""
    return url_for("ver_imagen", image_key=image_key)


# ==============================
# LOGIN ADMINISTRADOR
# ==============================

@app.route("/")
def home():
    if not is_logged():
        return redirect("/login")
    return redirect("/usuarios")


@app.route("/login", methods=["GET", "POST"])
def login():
    error = ""

    if request.method == "POST":
        usuario = request.form.get("usuario", "")
        password = request.form.get("password", "")

        if usuario == ADMIN_USER and password == ADMIN_PASSWORD:
            session["admin_logged"] = True
            return redirect("/usuarios")
        else:
            error = "Credenciales incorrectas"

    return f"""
    <html>
    <head>
        <title>Lab06 - Login Administrador</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                background: #f4f6f8;
                display: flex;
                justify-content: center;
                align-items: center;
                min-height: 100vh;
                margin: 0;
            }}
            .card {{
                background: white;
                padding: 35px;
                width: 380px;
                border-radius: 14px;
                box-shadow: 0 4px 15px rgba(0,0,0,0.12);
            }}
            h1 {{
                color: #12355b;
                text-align: center;
                margin-bottom: 25px;
            }}
            label {{
                font-weight: bold;
                color: #333;
            }}
            input {{
                width: 100%;
                padding: 11px;
                margin: 8px 0 16px 0;
                border: 1px solid #ccc;
                border-radius: 6px;
                box-sizing: border-box;
            }}
            button {{
                width: 100%;
                background: #12355b;
                color: white;
                padding: 12px;
                border: none;
                border-radius: 6px;
                cursor: pointer;
                font-size: 16px;
            }}
            .error {{
                color: #b91c1c;
                text-align: center;
                margin-top: 15px;
            }}
            .datos {{
                background: #eef4ff;
                padding: 12px;
                border-radius: 8px;
                margin-top: 18px;
                font-size: 14px;
            }}
        </style>
    </head>
    <body>
        <div class="card">
            <h1>Administrador</h1>

            <form method="POST">
                <label>Usuario:</label>
                <input name="usuario" placeholder="Ingrese usuario" required>

                <label>Contraseña:</label>
                <input name="password" type="password" placeholder="Ingrese contraseña" required>

                <button type="submit">Ingresar</button>
            </form>

            <p class="error">{error}</p>

            <div class="datos">
                <b>Usuario:</b> admin<br>
                <b>Contraseña:</b> admin123
            </div>
        </div>
    </body>
    </html>
    """


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ==============================
# CRUD USUARIOS
# ==============================

@app.route("/usuarios")
def listar_usuarios():
    if not is_logged():
        return redirect("/login")

    try:
        response = table.scan()
        usuarios = response.get("Items", [])
    except Exception as e:
        return f"""
        <h2>Error conectando con DynamoDB</h2>
        <p>{safe(e)}</p>
        <p>Verifica que exista la tabla <b>{safe(DYNAMODB_TABLE)}</b> y que la instancia EC2 tenga permisos IAM.</p>
        """

    filas = ""

    for u in usuarios:
        user_id = safe(u.get("user_id"))
        nombre = safe(u.get("nombre"))
        correo = safe(u.get("correo"))
        rol = safe(u.get("rol"))
        estado = safe(u.get("estado"))
        image_key = u.get("image_key", "")

        imagen_url = generar_url_imagen(image_key)

        if imagen_url:
            img_html = f"""
            <img src="{imagen_url}" 
                 width="70" 
                 height="70" 
                 style="object-fit:cover;border-radius:50%;border:1px solid #ddd;">
            """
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
                <a class="danger" href="/usuarios/eliminar/{user_id}" onclick="return confirm('¿Deseas eliminar este usuario?')">Eliminar</a>
            </td>
        </tr>
        """

    if filas == "":
        filas = """
        <tr>
            <td colspan="6">No hay usuarios registrados.</td>
        </tr>
        """

    return f"""
    <html>
    <head>
        <title>Lab06 - Administración de Usuarios</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                background: #f4f6f8;
                padding: 30px;
                margin: 0;
            }}
            h1 {{
                color: #12355b;
            }}
            .top {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 25px;
            }}
            .box {{
                background: white;
                padding: 25px;
                border-radius: 12px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.08);
            }}
            a, button {{
                background: #12355b;
                color: white;
                padding: 9px 14px;
                text-decoration: none;
                border-radius: 6px;
                border: none;
                cursor: pointer;
                margin: 3px;
                display: inline-block;
            }}
            .danger {{
                background: #b91c1c;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                background: white;
                margin-top: 15px;
            }}
            th, td {{
                border: 1px solid #ddd;
                padding: 12px;
                text-align: center;
                vertical-align: middle;
            }}
            th {{
                background: #12355b;
                color: white;
            }}
            .note {{
                background: #eef4ff;
                border-left: 4px solid #12355b;
                padding: 12px;
                margin-bottom: 18px;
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
            <div class="note">
                CRUD de usuarios con datos almacenados en <b>DynamoDB</b> e imágenes almacenadas en <b>Amazon S3</b>.
            </div>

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
    if not is_logged():
        return redirect("/login")

    if request.method == "POST":
        user_id = str(uuid.uuid4())
        nombre = request.form.get("nombre", "")
        correo = request.form.get("correo", "")
        rol = request.form.get("rol", "")
        estado = request.form.get("estado", "Activo")
        imagen = request.files.get("imagen")

        try:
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

        except Exception as e:
            return f"""
            <h2>Error creando usuario</h2>
            <p>{safe(e)}</p>
            <p>Verifica permisos de S3, DynamoDB y el nombre del bucket.</p>
            <a href="/usuarios">Volver</a>
            """

        return redirect("/usuarios")

    return formulario_usuario("Crear usuario", "/usuarios/nuevo")


@app.route("/usuarios/editar/<user_id>", methods=["GET", "POST"])
def editar_usuario(user_id):
    if not is_logged():
        return redirect("/login")

    try:
        response = table.get_item(Key={"user_id": user_id})
        usuario = response.get("Item")
    except Exception as e:
        return f"""
        <h2>Error consultando usuario</h2>
        <p>{safe(e)}</p>
        <a href="/usuarios">Volver</a>
        """

    if not usuario:
        return "Usuario no encontrado", 404

    if request.method == "POST":
        nombre = request.form.get("nombre", "")
        correo = request.form.get("correo", "")
        rol = request.form.get("rol", "")
        estado = request.form.get("estado", "Activo")
        imagen = request.files.get("imagen")

        image_key = usuario.get("image_key", "")

        try:
            if imagen and imagen.filename != "":
                image_key = subir_imagen_s3(imagen)

            table.update_item(
                Key={"user_id": user_id},
                UpdateExpression="""
                    SET #nombre = :n,
                        correo = :c,
                        rol = :r,
                        estado = :e,
                        image_key = :i,
                        updated_at = :u
                """,
                ExpressionAttributeNames={
                    "#nombre": "nombre"
                },
                ExpressionAttributeValues={
                    ":n": nombre,
                    ":c": correo,
                    ":r": rol,
                    ":e": estado,
                    ":i": image_key,
                    ":u": datetime.utcnow().isoformat()
                }
            )

        except Exception as e:
            return f"""
            <h2>Error actualizando usuario</h2>
            <p>{safe(e)}</p>
            <a href="/usuarios">Volver</a>
            """

        return redirect("/usuarios")

    return formulario_usuario("Editar usuario", f"/usuarios/editar/{user_id}", usuario)


@app.route("/usuarios/eliminar/<user_id>")
def eliminar_usuario(user_id):
    if not is_logged():
        return redirect("/login")

    try:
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

    except Exception as e:
        return f"""
        <h2>Error eliminando usuario</h2>
        <p>{safe(e)}</p>
        <a href="/usuarios">Volver</a>
        """

    return redirect("/usuarios")


# ==============================
# IMÁGENES DESDE S3
# ==============================

@app.route("/imagen/<path:image_key>")
def ver_imagen(image_key):
    """
    La imagen se obtiene desde S3 usando boto3.
    No se necesita hacer público el bucket.
    """
    if not is_logged():
        return redirect("/login")

    try:
        obj = s3.get_object(Bucket=S3_BUCKET, Key=image_key)
        data = obj["Body"].read()
        content_type = obj.get("ContentType", "image/jpeg")

        return send_file(
            BytesIO(data),
            mimetype=content_type
        )

    except Exception as e:
        print("Error obteniendo imagen desde S3:", e)
        abort(404)


# ==============================
# FORMULARIO
# ==============================

def formulario_usuario(titulo, action, usuario=None):
    usuario = usuario or {}

    nombre = safe(usuario.get("nombre"))
    correo = safe(usuario.get("correo"))
    rol = safe(usuario.get("rol"))
    estado = usuario.get("estado", "Activo")

    activo_selected = "selected" if estado == "Activo" else ""
    inactivo_selected = "selected" if estado == "Inactivo" else ""

    imagen_actual = ""
    image_key = usuario.get("image_key", "")

    if image_key:
        imagen_actual = f"""
        <p><b>Imagen actual:</b></p>
        <img src="{generar_url_imagen(image_key)}" 
             width="100" 
             height="100" 
             style="object-fit:cover;border-radius:50%;border:1px solid #ddd;">
        """

    return f"""
    <html>
    <head>
        <title>{safe(titulo)}</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                background: #f4f6f8;
                padding: 30px;
                margin: 0;
            }}
            .card {{
                background: white;
                padding: 28px;
                width: 520px;
                border-radius: 12px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.08);
            }}
            h1 {{
                color: #12355b;
            }}
            label {{
                font-weight: bold;
                color: #333;
            }}
            input, select {{
                width: 100%;
                padding: 10px;
                margin: 8px 0 16px 0;
                border: 1px solid #ccc;
                border-radius: 6px;
                box-sizing: border-box;
            }}
            button, a {{
                background: #12355b;
                color: white;
                padding: 9px 14px;
                text-decoration: none;
                border: none;
                border-radius: 6px;
                cursor: pointer;
                margin-right: 5px;
            }}
        </style>
    </head>
    <body>
        <div class="card">
            <h1>{safe(titulo)}</h1>

            {imagen_actual}

            <form method="POST" action="{action}" enctype="multipart/form-data">
                <label>Nombre:</label>
                <input name="nombre" value="{nombre}" required>

                <label>Correo:</label>
                <input name="correo" type="email" value="{correo}" required>

                <label>Rol:</label>
                <input name="rol" value="{rol}" placeholder="Ejemplo: Analista, Supervisor, Administrador" required>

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


# ==============================
# HEALTH CHECK
# ==============================

@app.route("/health")
def health():
    return {
        "status": "ok",
        "service": "lab06",
        "database": DYNAMODB_TABLE,
        "bucket": S3_BUCKET
    }


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001)
