
import json
import re

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from transformers import (
    T5Tokenizer,
    T5ForConditionalGeneration,
    AutoTokenizer,
    AutoModelForCausalLM
)


# ==========================================
# CONFIGURAÇÕES
# ==========================================

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TextoEntrada(BaseModel):
    texto: str


# ==========================================
# MODELOS DE IA
# ==========================================

token_name = "unicamp-dl/ptt5-base-portuguese-vocab"

# MODELO DE RESUMO
model_name = "recogna-nlp/ptt5-base-summ-cstnews"

# MODELO DO QUIZ
quiz_model_name = "Qwen/Qwen2.5-1.5B-Instruct"


print("Carregando modelo de resumo...")

tokenizer = T5Tokenizer.from_pretrained(token_name)
model = T5ForConditionalGeneration.from_pretrained(model_name)

print("Modelo de resumo carregado!")


print("Carregando modelo de quiz...")

quiz_tokenizer = AutoTokenizer.from_pretrained(quiz_model_name)
quiz_model = AutoModelForCausalLM.from_pretrained(quiz_model_name)

print("Modelo de quiz carregado!")


# ==========================================
# FUNÇÃO PARA EXTRAIR JSON
# ==========================================

def extrair_json(resposta):
    resposta = resposta.strip()

    resposta = re.sub(
        r"```json\s*",
        "",
        resposta,
        flags=re.IGNORECASE
    )

    resposta = resposta.replace("```", "").strip()

    inicio = resposta.find("{")

    if inicio == -1:
        raise ValueError("O modelo não retornou um JSON válido.")

    nivel = 0
    dentro_string = False
    escape = False

    for i in range(inicio, len(resposta)):
        caractere = resposta[i]

        if escape:
            escape = False
            continue

        if caractere == "\\" and dentro_string:
            escape = True
            continue

        if caractere == '"':
            dentro_string = not dentro_string
            continue

        if not dentro_string:
            if caractere == "{":
                nivel += 1

            elif caractere == "}":
                nivel -= 1

                if nivel == 0:
                    trecho = resposta[inicio:i + 1]
                    return json.loads(trecho)

    raise ValueError("O JSON retornado pelo modelo está incompleto.")


# ==========================================
# ROTA DE RESUMO
# ==========================================

@app.post("/resumir")
def resumir(dados: TextoEntrada):

    texto = dados.texto.strip()

    if not texto:
        return {"erro": "Digite um texto para resumir."}

    inputs = tokenizer(
        texto,
        max_length=512,
        truncation=True,
        return_tensors="pt"
    )

    summary_ids = model.generate(
        input_ids=inputs["input_ids"],
        attention_mask=inputs["attention_mask"],
        max_new_tokens=150,
        min_new_tokens=30,
        num_beams=4,
        length_penalty=1.0,
        no_repeat_ngram_size=3,
        early_stopping=True
    )

    resumo = tokenizer.decode(
        summary_ids[0],
        skip_special_tokens=True
    ).strip()

    return {"resumo": resumo}


# ==========================================
# ROTA DE QUIZ
# ==========================================

@app.post("/quiz")
def gerar_quiz(dados: TextoEntrada):

    texto = dados.texto.strip()

    if not texto:
        return {"erro": "Digite um texto para gerar um quiz."}

    mensagens = [
        {
            "role": "system",
            "content": """
Você é um professor especialista em criar questões educacionais.

Crie EXATAMENTE 3 perguntas de múltipla escolha usando SOMENTE o texto enviado.

REGRAS:

1. Crie exatamente 3 perguntas.
2. Cada pergunta deve abordar uma informação diferente do texto.
3. Não invente informações.
4. Cada pergunta deve ter exatamente 4 alternativas.
5. As alternativas devem começar com A), B), C) e D).
6. Somente uma alternativa pode estar correta.
7. As alternativas incorretas devem ser plausíveis.
8. A resposta_correta deve conter somente A, B, C ou D.
9. Não repita perguntas.
10. Não inclua informações externas ao texto.

RETORNE SOMENTE JSON VÁLIDO.

Não escreva explicações, introduções ou Markdown.

Use exatamente esta estrutura:

{
    "perguntas": [
        {
            "pergunta": "Pergunta aqui",
            "alternativas": [
                "A) Alternativa A",
                "B) Alternativa B",
                "C) Alternativa C",
                "D) Alternativa D"
            ],
            "resposta_correta": "A"
        },
        {
            "pergunta": "Pergunta aqui",
            "alternativas": [
                "A) Alternativa A",
                "B) Alternativa B",
                "C) Alternativa C",
                "D) Alternativa D"
            ],
            "resposta_correta": "B"
        },
        {
            "pergunta": "Pergunta aqui",
            "alternativas": [
                "A) Alternativa A",
                "B) Alternativa B",
                "C) Alternativa C",
                "D) Alternativa D"
            ],
            "resposta_correta": "C"
        }
    ]
}
"""
        },
        {
            "role": "user",
            "content": (
                "Crie exatamente 3 perguntas com 4 alternativas cada, "
                "usando exclusivamente o texto abaixo. "
                "Retorne somente o JSON solicitado.\n\n"
                f"TEXTO:\n{texto}"
            )
        }
    ]

    prompt = quiz_tokenizer.apply_chat_template(
        mensagens,
        tokenize=False,
        add_generation_prompt=True
    )

    entradas = quiz_tokenizer(
        prompt,
        return_tensors="pt"
    )

    saida = quiz_model.generate(
        **entradas,
        max_new_tokens=1000,
        do_sample=False,
        pad_token_id=quiz_tokenizer.eos_token_id,
        eos_token_id=quiz_tokenizer.eos_token_id
    )

    novos_tokens = saida[0][
        entradas["input_ids"].shape[1]:
    ]

    resposta_bruta = quiz_tokenizer.decode(
        novos_tokens,
        skip_special_tokens=True
    ).strip()

    print("\n========== RESPOSTA BRUTA DO QUIZ ==========")
    print(resposta_bruta)
    print("============================================\n")

    try:

        quiz = extrair_json(resposta_bruta)

        if not isinstance(quiz, dict):
            raise ValueError("O resultado não é um objeto JSON.")

        perguntas = quiz.get("perguntas")

        if not isinstance(perguntas, list):
            raise ValueError("O JSON não contém uma lista de perguntas.")

        perguntas = perguntas[:3]

        if len(perguntas) != 3:
            raise ValueError(
                f"O modelo gerou apenas {len(perguntas)} perguntas. "
                "São necessárias 3."
            )

        perguntas_validas = []

        for indice, pergunta in enumerate(perguntas):

            if not isinstance(pergunta, dict):
                raise ValueError(
                    f"A pergunta {indice + 1} está em formato inválido."
                )

            texto_pergunta = pergunta.get("pergunta")
            alternativas = pergunta.get("alternativas")
            resposta_correta = pergunta.get("resposta_correta")

            if (
                not isinstance(texto_pergunta, str)
                or not texto_pergunta.strip()
            ):
                raise ValueError(
                    f"A pergunta {indice + 1} não possui um enunciado válido."
                )

            if not isinstance(alternativas, list) or len(alternativas) != 4:
                raise ValueError(
                    f"A pergunta {indice + 1} precisa ter exatamente 4 alternativas."
                )

            if not all(
                isinstance(alternativa, str) and alternativa.strip()
                for alternativa in alternativas
            ):
                raise ValueError(
                    f"A pergunta {indice + 1} possui alternativas inválidas."
                )

            resposta_correta = str(resposta_correta).strip()

            letras = ["A", "B", "C", "D"]

            if resposta_correta.upper() in letras:
                resposta_correta = resposta_correta.upper()

            else:
                alternativas_normalizadas = [
                    str(alt).strip().casefold()
                    for alt in alternativas
                ]

                resposta_normalizada = resposta_correta.casefold()

                if resposta_normalizada in alternativas_normalizadas:
                    indice_resposta = alternativas_normalizadas.index(
                        resposta_normalizada
                    )

                    resposta_correta = letras[indice_resposta]

                else:
                    raise ValueError(
                        f"Resposta inválida na pergunta {indice + 1}: "
                        f"{resposta_correta}"
                    )

            perguntas_validas.append({
                "pergunta": texto_pergunta.strip(),
                "alternativas": [
                    alternativa.strip()
                    for alternativa in alternativas
                ],
                "resposta_correta": resposta_correta
            })

        print("Quiz validado com sucesso!")
        print("Quantidade de perguntas:", len(perguntas_validas))

        return {
            "perguntas": perguntas_validas
        }

    except (json.JSONDecodeError, ValueError, TypeError) as erro:

        print("ERRO AO GERAR QUIZ:", str(erro))

        return {
            "erro": str(erro),
            "resposta_modelo": resposta_bruta
        }
