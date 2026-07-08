import os
import yaml
from dotenv import dotenv_values
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# CORS: allow the grader's page to call this from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

DEFAULTS = {
    "port": "8000",
    "workers": "1",
    "debug": "false",
    "log_level": "info",
    "api_key": "default-secret-000",
}

INT_KEYS = {"port", "workers"}
BOOL_KEYS = {"debug"}
BOOL_TRUE = {"true", "1", "yes", "on"}


def coerce(key: str, value):
    if key in INT_KEYS:
        return int(value)
    if key in BOOL_KEYS:
        return str(value).strip().lower() in BOOL_TRUE
    return str(value)


def load_yaml_layer():
    path = os.path.join(os.path.dirname(__file__), "config", "config.development.yaml")
    if not os.path.exists(path):
        return {}
    with open(path, "r") as f:
        data = yaml.safe_load(f) or {}
    return {k: v for k, v in data.items()}


def load_dotenv_layer():
    """Parse .env file WITHOUT polluting real OS environ, so it stays a distinct layer."""
    path = os.path.join(os.path.dirname(__file__), ".env")
    raw = dotenv_values(path) if os.path.exists(path) else {}
    layer = {}
    for k, v in raw.items():
        if v is None:
            continue
        if k == "NUM_WORKERS":
            layer["workers"] = v
        elif k.startswith("APP_"):
            layer[k[len("APP_"):].lower()] = v
    return layer


def load_osenv_layer():
    layer = {}
    for k, v in os.environ.items():
        if k.startswith("APP_"):
            layer[k[len("APP_"):].lower()] = v
    return layer


def load_cli_layer(request: Request):
    layer = {}
    for k, v in request.query_params.multi_items():
        if k == "set":
            if "=" not in v:
                continue
            key, val = v.split("=", 1)
            layer[key.strip()] = val.strip()
    return layer


@app.get("/effective-config")
def effective_config(request: Request):
    merged = dict(DEFAULTS)
    for layer in (load_yaml_layer(), load_dotenv_layer(), load_osenv_layer(), load_cli_layer(request)):
        merged.update(layer)

    result = {k: coerce(k, v) for k, v in merged.items()}
    result["api_key"] = "****"

    # Ensure all 5 required keys exist even if a layer omitted them
    for k in ("port", "workers", "debug", "log_level", "api_key"):
        if k not in result:
            result[k] = coerce(k, DEFAULTS[k]) if k != "api_key" else "****"

    return result