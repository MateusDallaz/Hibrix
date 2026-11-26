// Scripts gerais do Hibrix (carregados em todas as páginas pelo base.html).
//
// As validações daqui só dão retorno rápido ao usuário:
// a validação que vale é sempre a do backend (regra 4 do CLAUDE.md).
//
// Os comportamentos são ligados por atributos "data-" no HTML. Assim o
// HTML diz O QUE quer e este arquivo diz COMO funciona, sem JavaScript
// espalhado pelas páginas:
//
//   data-alternar-menu      botão que abre/fecha o menu no celular
//   data-fechar-alerta      botão "×" que fecha uma mensagem
//   data-confirmar="texto"  no <form>: pede confirmação antes de enviar
//   data-codigo             no <input>: normaliza o código ao sair do campo (RN02)
//   data-sugerir-encomenda  no <form> de produto: avisa código terminado em X (RN39)

// 1. Menu lateral no celular ------------------------------------------------
document.querySelectorAll("[data-alternar-menu]").forEach(function (botao) {
    botao.addEventListener("click", function () {
        var menu = document.getElementById(botao.getAttribute("aria-controls"));
        var aberto = menu.classList.toggle("aberto");
        botao.setAttribute("aria-expanded", aberto ? "true" : "false");
    });
});

// 2. Fechar mensagens ---------------------------------------------------------
document.addEventListener("click", function (evento) {
    var botao = evento.target.closest("[data-fechar-alerta]");
    if (botao) {
        botao.closest(".alerta").remove();
    }
});

// 3. Formulários: confirmação e bloqueio de envio duplo ---------------------
// O bloqueio evita, por exemplo, importar a mesma planilha duas vezes por
// causa de um clique duplo. (O backend também barra pedido repetido, RN06.)
document.querySelectorAll("form").forEach(function (formulario) {
    formulario.addEventListener("submit", function (evento) {
        var pergunta = formulario.dataset.confirmar;
        if (pergunta && !window.confirm(pergunta)) {
            evento.preventDefault();
            return;
        }
        if (formulario.dataset.enviando) {
            evento.preventDefault(); // já está enviando
            return;
        }
        formulario.dataset.enviando = "sim";
        formulario.querySelectorAll("button[type=submit]").forEach(function (b) {
            b.disabled = true;
        });
    });
});

// Ao voltar para a página pelo botão "Voltar" do navegador, ela pode vir do
// cache com os botões ainda desativados. Aqui eles são liberados de novo.
window.addEventListener("pageshow", function () {
    document.querySelectorAll("form[data-enviando]").forEach(function (formulario) {
        delete formulario.dataset.enviando;
        formulario.querySelectorAll("button[type=submit]").forEach(function (b) {
            b.disabled = false;
        });
    });
});

// 4. Normalizar códigos (RN02) ----------------------------------------------
// "ft - 4042" vira "FT4042": maiúsculas, sem espaços e sem hífen.
// Os zeros à esquerda são mantidos. Só mostra ao usuário como o código vai
// ficar; o backend normaliza de novo antes de gravar (normalizar_codigo em
// app/validations/cadastros.py, que também remove os traços "–" e "—").
function normalizarCodigo(texto) {
    return texto.toUpperCase().replace(/[\s\-–—]/g, "");
}

document.querySelectorAll("input[data-codigo]").forEach(function (campo) {
    campo.addEventListener("change", function () {
        campo.value = normalizarCodigo(campo.value);
    });
});

// 5. Sugestão de produto sob encomenda (RN39) --------------------------------
// Código terminado em X costuma ser engate de inox sob encomenda. O aviso
// aparece enquanto a caixa "sob encomenda" estiver desmarcada. É só uma
// sugestão: o usuário decide.
document.querySelectorAll("form[data-sugerir-encomenda]").forEach(function (formulario) {
    var aviso = formulario.querySelector("[data-aviso-encomenda]");
    var caixa = formulario.querySelector("input[name=sob_encomenda]");
    var codigos = formulario.querySelectorAll("input[data-codigo]");

    function conferir() {
        var terminaEmX = Array.prototype.some.call(codigos, function (campo) {
            return normalizarCodigo(campo.value).slice(-1) === "X";
        });
        aviso.hidden = !(terminaEmX && !caixa.checked);
    }

    codigos.forEach(function (campo) { campo.addEventListener("input", conferir); });
    caixa.addEventListener("change", conferir);
    conferir();
});
