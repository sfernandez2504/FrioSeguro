# 🧊 FríoSeguro

**Monitoreo inteligente de la cadena de frío de vacunas en centros de salud.**

Las vacunas deben conservarse entre **2 °C y 8 °C**. Hoy el control suele hacerse a mano, anotando la
temperatura en papel dos veces al día: si una refrigeradora falla entre una revisión y otra, nadie se
entera a tiempo y se pueden perder lotes completos. FríoSeguro monitorea las refrigeradoras de forma
continua, alerta al instante, genera el registro diario automáticamente y redacta los informes de
incidentes con IA.

## Ejes temáticos integrados

| Eje | Implementación | Archivos |
|---|---|---|
| **Recepción y visualización de datos IoT** | Sensores simulados envían lecturas por HTTP a una API; panel con gráficos en tiempo real | `simulador/sensores.py`, `app/api.py`, `panel/dashboard.py` |
| **Automatización de procesos** | Detección automática de incidentes, alertas por Telegram y bot que genera el registro diario en Excel (reemplaza la hoja en papel) | `app/monitor.py`, `app/notificador.py`, `bot/reporte_diario.py` |
| **IA generativa y prompt engineering (OpenAI)** | Informes técnicos de incidentes y chat en lenguaje natural sobre los datos | `app/ia.py` |
| **Pipeline CI/CD con contenedores** | GitHub Actions: pruebas → construcción de imagen → publicación en GitHub Container Registry → prueba del contenedor → despliegue opcional | `.github/workflows/ci-cd.yml`, `Dockerfile` |

## Arquitectura

```
┌────────────────────┐  HTTP POST /lecturas  ┌─────────────────────────┐      ┌──────────────────┐
│ Sensores IoT       │ ────────────────────▶ │ API FastAPI             │ ◀──▶ │ SQLite           │
│ (simulados, 3 ref.)│                       │ · detecta incidentes    │      │ lecturas,        │
└────────────────────┘                       │ · alertas Telegram      │      │ incidentes       │
                                             │ · informes con OpenAI   │      └──────────────────┘
┌────────────────────┐  HTTP GET / POST      │ · chat con OpenAI       │
│ Panel Streamlit    │ ◀───────────────────▶ └─────────────────────────┘
└────────────────────┘                                   ▲
┌────────────────────┐                                   │
│ Bot reporte diario │ ─── Excel + Telegram ─────────────┘ (lee la base de datos)
└────────────────────┘

git push ──▶ GitHub Actions: pytest ──▶ build imagen ──▶ ghcr.io ──▶ prueba del contenedor (──▶ Render)
```

## Instalación (Windows)

Requisitos: Python 3.12 y Git.

```powershell
cd FrioSeguro
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

> Si PowerShell bloquea la activación del entorno, ejecuta una vez:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

Luego edita `.env`:
- `OPENAI_API_KEY`: tu clave de https://platform.openai.com/api-keys. Sin ella, el sistema funciona igual,
  pero usa un informe de plantilla y el chat queda desactivado.
- `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`: opcionales (ver más abajo). Sin ellos, las alertas se muestran en la consola.

## Ejecución

Abre **3 terminales** (con el entorno activado en cada una):

```powershell
# Terminal 1: API (documentación interactiva en http://127.0.0.1:8000/docs)
uvicorn app.api:app --reload

# Terminal 2: sensores simulados
python -m simulador.sensores

# Terminal 3: panel web (se abre en http://localhost:8501)
streamlit run panel/dashboard.py
```

Bot de reporte diario (opcional, en una cuarta terminal):

```powershell
python -m bot.reporte_diario --ahora     # genera el reporte de hoy en la carpeta reportes/
python -m bot.reporte_diario             # queda programado todos los días a las 23:55
```

## Guion para la demo en vivo

1. Muestra el panel con las 3 refrigeradoras en verde (rango normal).
2. En la terminal del simulador escribe `a2` y presiona Enter: la refrigeradora 2 empieza a calentarse
   (simula una puerta abierta o un corte de luz).
3. En unos 10 segundos supera los 8 °C: el panel la marca en rojo y **llega la alerta a Telegram**.
4. Escribe `n2`: la refrigeradora se recupera, el incidente se cierra y **la IA redacta el informe**
   (pestaña *Incidentes*).
5. En la pestaña *Asistente IA* pregunta: *"¿Qué pasó con la refrigeradora 2 y cuánto duró?"*.
6. En la pestaña *Reportes* genera y descarga el registro diario en Excel.
7. En GitHub, abre la pestaña **Actions** y muestra el pipeline: pruebas → imagen → publicación.

Otros comandos del simulador: `b3` (la refrigeradora 3 se enfría demasiado), `n` (todas vuelven a la normalidad), `q` (salir).

## Pruebas

```powershell
pytest -v
```

Las pruebas usan una base de datos temporal y no llaman a OpenAI ni a Telegram, por lo que corren igual
en GitHub Actions.

## Alertas por Telegram (opcional)

1. En Telegram, habla con **@BotFather**, envía `/newbot` y copia el token en `TELEGRAM_BOT_TOKEN`.
2. Escribe cualquier mensaje a tu nuevo bot.
3. Abre en el navegador `https://api.telegram.org/bot<TU_TOKEN>/getUpdates` y copia el número de
   `"chat":{"id": ...}` en `TELEGRAM_CHAT_ID`.

## Subir a GitHub y activar el CI/CD

```powershell
git init
git add .
git commit -m "FríoSeguro: prototipo inicial"
gh repo create FrioSeguro --public --source . --push
```

Cada `git push` a la rama `main` ejecuta el pipeline. La imagen queda publicada en
`ghcr.io/<tu-usuario>/frioseguro` (la ves en la sección **Packages** de tu perfil). No necesitas Docker
en tu PC: el contenedor se construye y se prueba en los servidores de GitHub.

### Despliegue en Render (opcional)

1. En https://render.com crea un **Web Service** desde tu repositorio, con runtime **Docker**
   y el plan gratuito. Agrega tus variables de `.env` en *Environment*.
2. En *Settings → Deploy Hook* copia la URL.
3. En GitHub, en *Settings → Secrets and variables → Actions*, crea el secreto `RENDER_DEPLOY_HOOK`
   con esa URL. Desde entonces, cada push que pase las pruebas se despliega solo.

## Prompt engineering aplicado

Los prompts de `app/ia.py` usan estas técnicas:
- **Rol:** "especialista en cadena de frío de un centro de salud del Perú".
- **Contexto estructurado:** los datos del incidente se envían en JSON, no en texto libre.
- **Formato de salida fijo:** secciones obligatorias en Markdown.
- **Restricciones:** no inventar cifras, máximo de palabras, la decisión final la toma una persona.
- **Control de costos:** solo se envían las últimas 40 lecturas del incidente.

## Estructura del proyecto

```
FrioSeguro/
├── app/
│   ├── api.py            # API REST (FastAPI)
│   ├── config.py         # variables de entorno
│   ├── db.py             # base de datos SQLite
│   ├── ia.py             # OpenAI: informes y chat
│   ├── monitor.py        # lógica de incidentes (con histéresis)
│   └── notificador.py    # Telegram
├── bot/reporte_diario.py # automatización: registro diario en Excel
├── simulador/sensores.py # sensores IoT simulados
├── panel/dashboard.py    # panel web (Streamlit)
├── tests/                # pruebas automáticas (pytest)
├── .github/workflows/ci-cd.yml
├── Dockerfile
└── requirements.txt
```
