import os
import base64
import requests
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types
from gradio_client import Client, handle_file

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class PerguntaUsuario(BaseModel):
    mensagem: str

def consultar_sistema_paroquial(termo: str = "", categoria: str = "") -> dict:
    """Consulta bens patrimoniais, imóveis, veículos, paróquias e demais registros no Base44."""
    app_id = os.environ.get("BASE44_APP_ID", "6ab3d4fb6fe2c3889b541002").strip()
    token = os.environ.get("BASE44_TOKEN", "").strip()
    
    entidades_config = os.environ.get("NOME_ENTIDADE", "Patrimonio")
    lista_entidades = [e.strip() for e in entidades_config.split(",") if e.strip()]

    if categoria:
        filtradas = [e for e in lista_entidades if categoria.lower() in e.lower()]
        if filtradas:
            lista_entidades = filtradas

    headers = {
        "Authorization": f"Bearer {token}",
        "api_key": token,
        "Content-Type": "application/json"
    }
    resultados_gerais = {}
    erros_conexao = []

    dominio = "https://base44.com"
    caminho = f"/api/apps/{app_id}/entities"

    for entidade in lista_entidades:
        url = f"https://{dominio}{caminho}/{entidade}"
        try:
            res = requests.get(url, headers=headers, timeout=10)
            if res.status_code == 200:
                dados = res.json()
                if isinstance(dados, dict) and "items" in dados:
                    dados = dados["items"]
                if termo:
                    dados = [d for d in dados if termo.lower() in str(d).lower()]
                if dados:
                    resultados_gerais[entidade] = dados[:15]
            else:
                erros_conexao.append(f"{entidade}: HTTP {res.status_code}")
        except Exception as e:
            erros_conexao.append(f"{entidade}: {str(e)}")

    if not resultados_gerais:
        return {
            "mensagem": "Nenhum registro encontrado.",
            "diagnostico_tecnico": erros_conexao[:3]
        }

    return {"resultados_por_categoria": resultados_gerais}
