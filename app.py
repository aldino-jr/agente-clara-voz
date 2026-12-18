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

# Chaves e configurações lidas com segurança das variáveis do Render
os.environ["GEMINI_API_KEY"] = os.environ.get("GEMINI_API_KEY", "")
BASE44_APP_ID = os.environ.get("BASE44_APP_ID", "6ab3d4fb6fe2c3889b541002")
BASE44_TOKEN = os.environ.get("BASE44_TOKEN", "")
NOME_ENTIDADE = os.environ.get("NOME_ENTIDADE", "Patrimonio")

gemini_client = genai.Client()

# Conecta ao motor gratuito de clonagem de voz no Hugging Face (F5-TTS)
tts_client = Client("mrfakename/E2-F5-TTS")

class PerguntaUsuario(BaseModel):
    mensagem: str

def consultar_sistema_paroquial(termo: str = "") -> dict:
    """Consulta bens patrimoniais e dados da transição paroquial no Base44."""
    url = f"https://base44.com{BASE44_APP_ID}/entities/{NOME_ENTIDADE}"
    headers = {"Authorization": f"Bearer {BASE44_TOKEN}"}
    res = requests.get(url, headers=headers)
    if res.status_code != 200:
        return {"erro": f"Não foi possível consultar os registros (código {res.status_code})."}
    
    dados = res.json()
    if termo:
        dados = [d for d in dados if termo.lower() in str(d).lower()]
    return {"registros": dados[:15]}

def gerar_voz_clara_gratis(texto_resposta: str) -> str:
    """Gera o áudio falado com o timbre da Clara usando o arquivo voz_clara.wav."""
    try:
        resultado_audio = tts_client.predict(
            ref_audio_input=handle_file("voz_clara.wav"),
            ref_text_input="Olá! Eu sou a Clara, agente virtual da Cúria Metropolitana de Goiânia.",
            gen_text_input=texto_resposta,
            remove_silence=True,
            api_name="/basic_tts"
        )
        caminho_wav = resultado_audio[0] if isinstance(resultado_audio, (list, tuple)) else resultado_audio
        with open(caminho_wav, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    except Exception as e:
        print(f"Aviso na geração de voz: {e}")
        return ""

@app.get("/")
def verificar_status():
    return {"status": "Clara online e pronta!"}

@app.post("/conversar-clara")
def conversar_clara(dados: PerguntaUsuario):
    instrucoes = """
    Você é a Clara, agente virtual oficial da Cúria Metropolitana de Goiânia.
    Você auxilia padres, secretários e equipes no sistema de Transição Paroquial e controle patrimonial.
    Seja acolhedora, educada, clara e objetiva.
    Como sua resposta será lida em voz alta, escreva frases curtas e naturais. Nunca use asteriscos, tabelas ou símbolos.
    Sempre consulte 'consultar_sistema_paroquial' antes de responder sobre bens ou paróquias.
    """
    
    resposta_ia = gemini_client.models.generate_content(
        model="gemini-2.5-flash",
        contents=dados.mensagem,
        config=types.GenerateContentConfig(
            system_instruction=instrucoes,
            tools=[consultar_sistema_paroquial],
            temperature=0.2
        )
    )
    
    texto_final = resposta_ia.text
    audio_base64 = gerar_voz_clara_gratis(texto_final)
    
    return {
        "texto": texto_final,
        "audio_base64": audio_base64
    }
