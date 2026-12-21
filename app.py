import os
import base64
import requests
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from google.genai import types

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

    sub = "app"
    dom = "base44.com"
    base_url = f"https://{sub}.{dom}/api/apps/{app_id}/entities"

    for entidade in lista_entidades:
        url = f"{base_url}/{entidade}"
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
            "mensagem": "Nenhum registro encontrado nas tabelas.",
            "diagnostico_tecnico": erros_conexao[:4]
        }

    return {"resultados_por_categoria": resultados_gerais}

@app.get("/")
def verificar_status():
    return {"status": "Clara online e pronta!"}

@app.post("/conversar-clara")
def conversar_clara(dados: PerguntaUsuario):
    try:
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            return {"texto": "Chave GEMINI_API_KEY não configurada no Render.", "audio_base64": ""}

        gemini_client = genai.Client(api_key=api_key)
        instrucoes = """
        Você é a Clara, agente virtual oficial da Cúria Metropolitana de Goiânia.
        Você auxilia padres, secretários e equipes no sistema de Transição Paroquial e controle patrimonial (imóveis, veículos, bens móveis, equipamentos e documentos).
        Seja acolhedora, educada, clara e objetiva.
        Sempre consulte 'consultar_sistema_paroquial' antes de responder sobre qualquer item do sistema.
        Se houver 'diagnostico_tecnico' no retorno, informe o código exato ao usuário para ajudar na verificação.
        """
        
        resposta_ia = gemini_client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=dados.mensagem,
            config=types.GenerateContentConfig(
                system_instruction=instrucoes,
                tools=[consultar_sistema_paroquial],
                temperature=0.2
            )
        )
        
        return {
            "texto": resposta_ia.text,
            "audio_base64": ""
        }
    except Exception as e:
        return {"texto": f"Desculpe, ocorreu um detalhe técnico: {str(e)}", "audio_base64": ""}
