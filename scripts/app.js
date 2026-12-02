
const modeLinks = document.querySelectorAll("[data-mode]");
const form = document.getElementById("form");
const textInput = document.getElementById("itext");
const submitButton = document.getElementById("ibutton");
const result = document.getElementById("result");

let currentMode = "resumo";

const modes = {
    resumo: {
        placeholder: "Cole aqui o conteúdo que deseja resumir...",
        button: "Criar resumo"
    },
    quiz: {
        placeholder: "Cole aqui o conteúdo para gerar perguntas...",
        button: "Gerar quiz"
    }
};

let perguntasQuiz = [];
let perguntaAtual = 0;
let pontuacao = 0;
let respondida = false;

const letras = ["A", "B", "C", "D"];

// Configuração inicial
const resumoLink = document.querySelector('[data-mode="resumo"]');

if (resumoLink) {
    resumoLink.classList.add("active");
    resumoLink.setAttribute("aria-current", "page");
}

// Troca entre resumo e quiz
modeLinks.forEach((link) => {
    link.addEventListener("click", (event) => {
        event.preventDefault();

        currentMode = link.dataset.mode;

        textInput.placeholder = modes[currentMode].placeholder;
        submitButton.textContent = modes[currentMode].button;

        modeLinks.forEach((item) => {
            item.classList.remove("active");
            item.removeAttribute("aria-current");
        });

        link.classList.add("active");
        link.setAttribute("aria-current", "page");

        result.replaceChildren();
        textInput.focus();
    });
});

// Renderiza uma pergunta por vez
function mostrarPergunta() {
    result.replaceChildren();

    const pergunta = perguntasQuiz[perguntaAtual];

    const container = document.createElement("div");
    container.className = "quiz-container";

    const progresso = document.createElement("p");
    progresso.className = "quiz-progress";
    progresso.textContent =
        `Pergunta ${perguntaAtual + 1} de ${perguntasQuiz.length}`;

    const titulo = document.createElement("h3");
    titulo.className = "quiz-question";
    titulo.textContent = pergunta.pergunta;

    const alternativasContainer = document.createElement("div");
    alternativasContainer.className = "quiz-options";

    const feedback = document.createElement("div");
    feedback.className = "quiz-feedback";

    const botaoProximo = document.createElement("button");
    botaoProximo.className = "quiz-next";
    botaoProximo.textContent =
        perguntaAtual === perguntasQuiz.length - 1
            ? "Ver resultado"
            : "Próxima pergunta";

    botaoProximo.hidden = true;

    // Converte a letra da resposta correta em índice
    const indiceCorreto = letras.indexOf(
        String(pergunta.resposta_correta).trim().toUpperCase()
    );

    pergunta.alternativas.forEach((alternativa, indice) => {
        const botao = document.createElement("button");
        botao.className = "quiz-option";

        // Adiciona a letra automaticamente
        botao.textContent = `${letras[indice]}) ${alternativa}`;

        botao.addEventListener("click", () => {
            if (respondida) return;

            respondida = true;

            const acertou = indice === indiceCorreto;

            if (acertou) {
                pontuacao++;

                feedback.textContent = "Muito bem! Você acertou!";
                feedback.className = "quiz-feedback correct";
            } else {
                feedback.textContent =
                    `Você errou! A resposta correta é: ${letras[indiceCorreto]}) ${pergunta.alternativas[indiceCorreto]}`;

                feedback.className = "quiz-feedback incorrect";
            }

            // Desativa e destaca as alternativas
            alternativasContainer.querySelectorAll("button").forEach((item, index) => {
                item.disabled = true;

                if (index === indiceCorreto) {
                    item.classList.add("correct-option");
                } else if (index === indice) {
                    item.classList.add("incorrect-option");
                }
            });

            botaoProximo.hidden = false;
        });

        alternativasContainer.appendChild(botao);
    });

    botaoProximo.addEventListener("click", () => {
        perguntaAtual++;

        if (perguntaAtual < perguntasQuiz.length) {
            respondida = false;
            mostrarPergunta();
        } else {
            mostrarResultado();
        }
    });

    container.append(
        progresso,
        titulo,
        alternativasContainer,
        feedback,
        botaoProximo
    );

    result.appendChild(container);
}

// Resultado final
function mostrarResultado() {
    result.replaceChildren();

    const container = document.createElement("div");
    container.className = "quiz-final";

    const titulo = document.createElement("h2");
    titulo.textContent = "Quiz concluído!";

    const resultado = document.createElement("p");
    resultado.textContent =
        `Você acertou ${pontuacao} de ${perguntasQuiz.length} perguntas.`;

    const reiniciar = document.createElement("button");
    reiniciar.textContent = "Fazer novamente";
    reiniciar.className = "quiz-next";

    reiniciar.addEventListener("click", () => {
        perguntaAtual = 0;
        pontuacao = 0;
        respondida = false;
        mostrarPergunta();
    });

    container.append(titulo, resultado, reiniciar);
    result.appendChild(container);
}

// Envio do formulário
form.addEventListener("submit", async (event) => {
    event.preventDefault();

    const texto = textInput.value.trim();

    if (!texto) {
        result.textContent = "Insira o conteúdo da sua matéria.";
        textInput.focus();
        return;
    }

    submitButton.disabled = true;

    try {
        if (currentMode === "resumo") {
            result.textContent = "Gerando resumo...";

            const response = await fetch("http://127.0.0.1:8000/resumir", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ texto })
            });

            const data = await response.json();

            if (!response.ok || data.erro) {
                throw new Error(data.detail || data.erro || "Erro ao gerar resumo.");
            }

            result.textContent = data.resumo;

        } else {
            result.textContent = "Gerando quiz...";

            const response = await fetch("http://127.0.0.1:8000/quiz", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ texto })
            });

            const data = await response.json();

            if (!response.ok || data.erro) {
                throw new Error(data.detail || data.erro || "Erro ao gerar quiz.");
            }

            if (!Array.isArray(data.perguntas) || data.perguntas.length !== 3) {
                throw new Error("O quiz precisa conter exatamente 3 perguntas.");
            }

            data.perguntas.forEach((pergunta) => {
                if (
                    !pergunta.pergunta ||
                    !Array.isArray(pergunta.alternativas) ||
                    pergunta.alternativas.length !== 4 ||
                    !letras.includes(
                        String(pergunta.resposta_correta).trim().toUpperCase()
                    )
                ) {
                    throw new Error("O quiz possui perguntas ou alternativas inválidas.");
                }
            });

            perguntasQuiz = data.perguntas;
            perguntaAtual = 0;
            pontuacao = 0;
            respondida = false;

            mostrarPergunta();
        }

    } catch (error) {
        result.textContent = `Erro: ${error.message}`;
    } finally {
        submitButton.disabled = false;
    }
});
