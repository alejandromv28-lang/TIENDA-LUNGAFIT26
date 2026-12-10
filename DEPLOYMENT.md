# Guía de Despliegue en Render

## Ejecución local en Windows

Gunicorn está pensado para Linux y no funciona en Windows porque depende de `fcntl`. Para ejecutar la aplicación localmente usa el intérprete del entorno virtual:

```powershell
.\.venv\Scripts\Activate.ps1
python app.py
```

Después abre `http://127.0.0.1:5000`. El `Procfile` continúa usando Gunicorn únicamente para Render.

## Requisitos previos
- Cuenta en [Render.com](https://render.com)
- Repositorio Git (GitHub, GitLab, o Gitea) con el código

## Pasos para desplegar

### 1. Preparar el repositorio Git

```bash
git init
git add .
git commit -m "Preparar para despliegue en Render"
git remote add origin <tu-repositorio-url>
git push -u origin main
```

### 2. Crear servicio web en Render

1. Ve a https://dashboard.render.com/
2. Haz clic en **New +** → **Web Service**
3. Conecta tu repositorio de Git
4. Llena los datos:
   - **Name**: `lungafit-store` (o el nombre que prefieras)
   - **Root Directory**: `.` (raíz del proyecto)
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app`

### 3. Configurar variables de entorno

En el dashboard de Render:

1. Ve a tu servicio web
2. Haz clic en **Environment**
3. Agrega estas variables:

| Variable | Valor |
|----------|-------|
| `FLASK_ENV` | `production` |
| `FLASK_SECRET` | Genera una clave segura (ej: `openssl rand -base64 32`) |
| `ADMIN_USERNAME` | Usuario administrador (obligatorio para producción) |
| `ADMIN_PASSWORD` | Contraseña administrativa segura (obligatoria para producción) |

**Importante**: Cambia la contraseña del admin antes de desplegar:
- Usuario: `aminav`
- Contraseña actual: `mina0829*` (en `app.py` línea admin_login)

### 4. Monitorear el despliegue

- El despliegue comienza automáticamente después de hacer push
- Ve a **Logs** para ver el progreso
- Tu app estará disponible en: `https://<nombre-del-servicio>.onrender.com`

## Notas importantes

- ✅ `Procfile` especifica cómo ejecutar la app
- ✅ `gunicorn` ya está en `requirements.txt`
- ✅ `runtime.txt` especifica Python 3.11.9
- ✅ `.gitignore` excluye archivos sensibles
- ✅ Variables de entorno controladas desde Render (nunca en el código)
- ✅ `debug=False` en producción

## Cambios realizados

1. **Procfile**: Agregado para que Render sepa cómo ejecutar
2. **requirements.txt**: Agregados `gunicorn` y `python-dotenv`
3. **runtime.txt**: Especifica Python 3.11.9
4. **.gitignore**: Excluye `.env`, `*.db`, `__pycache__`, etc.
5. **app.py**: Actualizado para usar `FLASK_ENV` y desactivar debug en producción

## Troubleshooting

**Si falla el despliegue:**
- Revisa los **Logs** en el dashboard de Render
- Asegúrate de que `Procfile` está en la raíz del proyecto
- Verifica que `requirements.txt` tiene todas las dependencias

**Si tienes errores de base de datos:**
- SQLite funciona, pero usa archivos locales
- Considera migrar a PostgreSQL en Render para mejor escalabilidad

## Variables de entorno adicionales (opcionales)

```
ADMIN_CODE=<código-secreto-para-admin>
DATABASE_URL=<si-usas-postgresql>
```

---

¿Preguntas? Revisa la documentación oficial: https://docs.render.com/
