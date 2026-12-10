"""
Configuración del servidor y límites de la API.

Responsable: INTEGRANTE 4 (controlador / servidor web).
"""
import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "urgencias-unl-dev")
    JSON_SORT_KEYS = False
    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", 5000))
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"

    # Límites para que una petición no bloquee el servidor
    MAX_DIAS_ANIMACION = 7
    MAX_DIAS_MONTECARLO = 365
    MAX_REPLICAS = 500
    MAX_ESCENARIOS = 40
    MAX_TAREAS_MC = 40_000              # escenarios x réplicas
    MAX_MUESTRAS_VALIDACION = 200_000

    # Procesos para Monte Carlo (None = núcleos - 1)
    WORKERS_MC = int(os.environ["WORKERS_MC"]) if os.environ.get("WORKERS_MC") else None


class ConfigPruebas(Config):
    TESTING = True
    WORKERS_MC = 1
