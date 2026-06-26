# Lab 06 - Aplicación con servicios en la nube

Aplicación web desarrollada con Flask para la administración de usuarios mediante perfil administrador.

## Funcionalidades

- Login de administrador
- Crear usuarios
- Listar usuarios
- Editar usuarios
- Eliminar usuarios
- Subir imágenes de perfil a Amazon S3
- Guardar datos de usuarios en Amazon DynamoDB
- Despliegue en Amazon EC2 usando Docker

## Tecnologías utilizadas

- Python
- Flask
- Docker
- Amazon EC2
- Amazon DynamoDB
- Amazon S3
- IAM Role

## Acceso administrador

Usuario: admin  
Contraseña: admin123

## Ejecución con Docker

```bash
docker compose up --build -d
