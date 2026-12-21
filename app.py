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
    
    entidades_config = os.environ.get("NOME_ENTIDADE", "Imovel")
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

    host_base44 = "app." + "base44.com"
    base_url = f"https://{host_base44}/api/apps/{app_id}/entities"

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

def gerar_audio_clara(texto: str) -> str:
    """Converte o texto em áudio MP3 (Base64) usando a voz clonada da Clara na ElevenLabs."""
    eleven_key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice_id = os.environ.get("CLARA_VOICE_ID", "").strip()

    if not eleven_key or not voice_id:
        print("AVISO: ELEVENLABS_API_KEY ou CLARA_VOICE_ID vazios no Render.")
        return ""

    if not texto:
        return ""

    host_eleven = "api." + "elevenlabs.io"
    url = f"https://{host_eleven}/v1/text-to-speech/{voice_id}"
    headers = {
        "Accept": "audio/mpeg",
        "Content-Type": "application/json",
        "xi-api-key": eleven_key
    }
    payload = {
        "text": texto,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75
        }
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=25)
        if response.status_code == 200:
            print("SUCESSO: Áudio da Clara gerado pela ElevenLabs!")
            return base64.b64encode(response.content).decode("utf-8")
        else:
            print(f"ERRO ElevenLabs ({response.status_code}): {response.text}")
            return ""
    except Exception as e:
        print(f"EXCEÇÃO ElevenLabs: {str(e)}")
        return ""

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
        Evite usar símbolos como asteriscos ou markdown na resposta, pois seu texto será lido em voz alta.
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
        
        texto_final = resposta_ia.text or ""
        audio_b64 = gerar_audio_clara(texto_final)
        
        return {
            "texto": texto_final,
            "audio_base64": audio_b64
        }
    except Exception as e:
        return {"texto": f"Desculpe, ocorreu um detalhe técnico: {str(e)}", "audio_base64": ""}
