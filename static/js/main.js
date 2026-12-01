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
//   data-ordenavel          na <table>: clicar no título da coluna ordena as linhas
//   data-sem-ordenar        no <th>: aquela coluna não ordena
//   data-valor="..."        no <td>: valor usado na ordenação no lugar do texto
//   (sem atributo)          <section class="cartao"> com <h2>: abre/fecha pelo título (seção 7)
//   data-barra-massa        no <form> da edição em massa da T02 (seção 8)
//   data-selecionar-todas   no <input> do cabeçalho: marca as caixas só daquela tabela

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

// 6. Ordenar tabelas pelo cabeçalho -------------------------------------------
// Na <table data-ordenavel>, clicar no título da coluna ordena as linhas.
// 1º clique: crescente; 2º clique: decrescente. É só no navegador: não
// recarrega a página e não muda nada no banco.
//
// O valor de cada célula vem do atributo data-valor (se existir) ou do texto.
// O tipo de dado é descoberto pela coluna inteira:
//   - todas as células são data (dd/mm/aaaa ou dd/mm/aaaa hh:mm) → ordena como data;
//   - todas são número ou moeda ("R$ 1.234,56", "12")           → ordena como número;
//   - senão → texto em português, sem diferenciar maiúsculas e acentos, com
//     os números dentro do texto comparados como números ("FT4042" < "FT10000").
// Células vazias ou com "—" ficam sempre no fim, nas duas ordens.
// Colunas sem título, "Ações" ou com data-sem-ordenar no <th> não ordenam.

var REGEX_DATA = /^(\d{2})\/(\d{2})\/(\d{4})(?:\s+(\d{2}):(\d{2}))?/;
var REGEX_NUMERO = /^-?(R\$\s*)?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?$/;

// Texto da célula sem espaços repetidos (ou o data-valor, se a célula tiver)
function valorDaCelula(celula) {
    if (celula.dataset.valor !== undefined) {
        return celula.dataset.valor.trim();
    }
    return celula.textContent.replace(/\s+/g, " ").trim();
}

function estaVazio(texto) {
    return texto === "" || texto === "—";
}

// "27/11/2026 16:30" → número que cresce com a data (aaaammddhhmm)
function dataParaNumero(texto) {
    var p = REGEX_DATA.exec(texto);
    return Number(p[3] + p[2] + p[1] + (p[4] || "00") + (p[5] || "00"));
}

// "R$ 1.234,56" → 1234.56 (tira "R$" e o ponto do milhar; vírgula vira ponto)
function textoParaNumero(texto) {
    return Number(texto.replace("R$", "").trim().replace(/\./g, "").replace(",", "."));
}

// Olha a coluna toda e decide como comparar: "data", "numero" ou "texto"
function tipoDaColuna(valores) {
    var preenchidos = valores.filter(function (v) { return !estaVazio(v); });
    if (preenchidos.length === 0) {
        return "texto";
    }
    if (preenchidos.every(function (v) { return REGEX_DATA.test(v); })) {
        return "data";
    }
    if (preenchidos.every(function (v) { return REGEX_NUMERO.test(v); })) {
        return "numero";
    }
    return "texto";
}

function ordenarTabela(tabela, indice, crescente) {
    var corpo = tabela.tBodies[0];
    var linhas = Array.prototype.slice.call(corpo.rows);
    var valores = linhas.map(function (linha) {
        var celula = linha.cells[indice];
        return celula ? valorDaCelula(celula) : "";
    });
    var tipo = tipoDaColuna(valores);

    // Junta cada linha com o seu valor e a posição original (para empates)
    var itens = linhas.map(function (linha, i) {
        return { linha: linha, texto: valores[i], posicao: i };
    });

    itens.sort(function (a, b) {
        var vazioA = estaVazio(a.texto);
        var vazioB = estaVazio(b.texto);
        if (vazioA || vazioB) {
            // vazio sempre no fim, sem depender de crescente/decrescente
            return vazioA === vazioB ? a.posicao - b.posicao : (vazioA ? 1 : -1);
        }
        var resultado;
        if (tipo === "data") {
            resultado = dataParaNumero(a.texto) - dataParaNumero(b.texto);
        } else if (tipo === "numero") {
            resultado = textoParaNumero(a.texto) - textoParaNumero(b.texto);
        } else {
            // numeric: true faz a "ordem natural"; sensitivity "base" ignora maiúsculas e acentos
            resultado = a.texto.localeCompare(b.texto, "pt-BR", { numeric: true, sensitivity: "base" });
        }
        if (resultado === 0) {
            return a.posicao - b.posicao; // empate: mantém a ordem que veio do servidor
        }
        return crescente ? resultado : -resultado;
    });

    // Recoloca as linhas na nova ordem (appendChild move a linha que já existe)
    itens.forEach(function (item) { corpo.appendChild(item.linha); });
}

document.querySelectorAll("table[data-ordenavel]").forEach(function (tabela) {
    if (!tabela.tHead || !tabela.tBodies[0]) {
        return;
    }
    var titulos = tabela.tHead.rows[0].cells;

    Array.prototype.forEach.call(titulos, function (th, indice) {
        var nome = th.textContent.trim();
        if (nome === "" || nome === "Ações" || th.hasAttribute("data-sem-ordenar")) {
            return; // coluna só de botões: não ordena
        }
        // O título vira um botão: funciona com o mouse e com o teclado (Tab + Enter)
        var botao = document.createElement("button");
        botao.type = "button";
        botao.className = "botao-ordenar";
        botao.textContent = nome;
        th.textContent = "";
        th.appendChild(botao);

        botao.addEventListener("click", function () {
            // Se já estava crescente, inverte; em qualquer outro caso, começa crescente
            var crescente = th.getAttribute("aria-sort") !== "ascending";
            Array.prototype.forEach.call(titulos, function (outro) {
                outro.removeAttribute("aria-sort"); // tira a seta das outras colunas
            });
            th.setAttribute("aria-sort", crescente ? "ascending" : "descending");
            ordenarTabela(tabela, indice, crescente);
        });
    });
});

// Contorno de foco só para o teclado nos títulos clicáveis --------------------
// O CSS já usa :focus-visible (o contorno não aparece no clique do mouse). Mas,
// se depois do clique a pessoa aperta uma tecla (seta para rolar a página, por
// exemplo), o navegador passa a tratar aquele foco como "de teclado" e o
// contorno aparece no título. Por isso, depois de um clique de MOUSE, o botão
// solta o foco. No teclado (Tab + Enter/Espaço) o navegador manda o clique com
// evento.detail = 0: aí o foco continua no botão e o contorno aparece, como deve
// (acessibilidade).
document.addEventListener("click", function (evento) {
    var botao = evento.target.closest(".botao-retratil, .botao-ordenar");
    if (botao && evento.detail > 0) {
        botao.blur();
    }
});

// 7. Cartões retráteis -------------------------------------------------------
// Todo <section class="cartao"> cujo primeiro elemento é um <h2> pode ser
// aberto e fechado clicando no título. Os cartões de login e de erro
// (cartao-estreito) usam <h1> e ficam de fora.
//
// Como funciona: o título vira um botão e a classe "cartao-fechado" no
// <section> esconde tudo, menos o título (ver style.css). Nada é apagado:
// o conteúdo só fica escondido, e os formulários continuam funcionando.
//
// - Todos começam ABERTOS. O que o usuário fechar fica guardado no navegador
//   dele (localStorage), por página e por título do cartão.
// - O cartão abre sozinho, sem olhar o que foi guardado, quando:
//     * tem erro de validação (campo vermelho ou mensagem de erro), para o
//       erro nunca ficar escondido;
//     * o endereço aponta para ele (ex.: /estoque#balcao depois de uma venda).

// localStorage pode não existir ou dar erro (janela anônima, bloqueio de
// cookies). Por isso tudo fica dentro de try/catch: sem ele, só não lembra.
function lerEstado(chave) {
    try { return window.localStorage.getItem(chave); } catch (erro) { return null; }
}
function gravarEstado(chave, valor) {
    try {
        if (valor === null) {
            window.localStorage.removeItem(chave);
        } else {
            window.localStorage.setItem(chave, valor);
        }
    } catch (erro) { /* sem localStorage: segue sem lembrar */ }
}

document.querySelectorAll("section.cartao:not(.cartao-estreito)").forEach(function (cartao) {
    var titulo = cartao.firstElementChild;
    if (!titulo || titulo.tagName !== "H2") {
        return;
    }
    // Chave = página + título sem o número entre parênteses do fim, para
    // "A definir (3)" e "A definir (5)" serem o mesmo cartão
    var nome = titulo.textContent.trim().replace(/\s*\(\d+\)$/, "");
    var chave = "hibrix-cartao:" + window.location.pathname + ":" + nome;

    // O texto do título vai para dentro de um botão (mouse e teclado)
    var botao = document.createElement("button");
    botao.type = "button";
    botao.className = "botao-retratil";
    botao.textContent = titulo.textContent.trim();
    titulo.textContent = "";
    titulo.appendChild(botao);

    function mostrar(aberto) {
        cartao.classList.toggle("cartao-fechado", !aberto);
        botao.setAttribute("aria-expanded", aberto ? "true" : "false");
    }

    var temErro = cartao.querySelector(".campo-com-erro, .alerta-erro") !== null;
    var apontado = cartao.id !== "" && window.location.hash === "#" + cartao.id;

    if (temErro || apontado) {
        mostrar(true);
    } else {
        mostrar(lerEstado(chave) !== "fechado");
    }

    botao.addEventListener("click", function () {
        var abrir = cartao.classList.contains("cartao-fechado");
        mostrar(abrir);
        // Só guarda quem está fechado; aberto é o padrão
        gravarEstado(chave, abrir ? null : "fechado");
    });
});

// 8. Edição em massa na T02 (envios.html) -------------------------------------
// Só ajuda na tela: conta as caixas marcadas, liga "selecionar todas" de cada
// tabela e avisa quando um pacote foi marcado pela metade. Quem decide o que
// avança é o backend (rota /envios/avancar-em-massa), que confere tudo de novo.
var barraMassa = document.querySelector("[data-barra-massa]");
if (barraMassa) {
    var caixasVenda = document.querySelectorAll('input[name="vendas"][form="form-massa"]');

    function atualizarBarra() {
        var marcadas = Array.prototype.filter.call(caixasVenda, function (c) { return c.checked; });

        // Contador, botão e a pergunta de confirmação com o número certo
        var texto = marcadas.length === 0 ? "Nenhuma venda selecionada"
            : marcadas.length + (marcadas.length === 1 ? " venda selecionada" : " vendas selecionadas");
        barraMassa.querySelector("[data-contador]").textContent = texto;
        barraMassa.querySelector("[data-botao-massa]").disabled = marcadas.length === 0;
        barraMassa.dataset.confirmar = "Avançar " + texto.replace(" selecionadas", "").replace(" selecionada", "")
            + " para a próxima etapa?";

        // "Selecionar todas" de cada tabela: marcada, desmarcada ou "pela metade"
        document.querySelectorAll("[data-selecionar-todas]").forEach(function (todas) {
            var daTabela = todas.closest("table").querySelectorAll('input[name="vendas"]');
            var quantas = Array.prototype.filter.call(daTabela, function (c) { return c.checked; }).length;
            todas.checked = daTabela.length > 0 && quantas === daTabela.length;
            todas.indeterminate = quantas > 0 && quantas < daTabela.length;
        });

        // Aviso (não bloqueia): pacote com só parte das vendas marcada. Vendas do
        // mesmo pacote (pack_id) saem na mesma caixa, então costumam avançar juntas.
        var porPacote = {};
        caixasVenda.forEach(function (c) {
            if (!c.dataset.pacote) { return; }
            var p = porPacote[c.dataset.pacote] || (porPacote[c.dataset.pacote] = {total: 0, marcadas: 0});
            p.total += 1;
            if (c.checked) { p.marcadas += 1; }
        });
        var pela_metade = Object.keys(porPacote).filter(function (pacote) {
            var p = porPacote[pacote];
            return p.marcadas > 0 && p.marcadas < p.total;
        });
        var aviso = barraMassa.querySelector("[data-aviso-pacote]");
        aviso.hidden = pela_metade.length === 0;
        aviso.textContent = pela_metade.length === 0 ? ""
            : "Atenção: só parte das vendas do pacote " + pela_metade.join(", ")
              + " está selecionada. Vendas do mesmo pacote saem na mesma caixa.";
    }

    // "Selecionar todas" marca/desmarca só as caixas da SUA tabela
    document.querySelectorAll("[data-selecionar-todas]").forEach(function (todas) {
        todas.addEventListener("change", function () {
            todas.closest("table").querySelectorAll('input[name="vendas"]').forEach(function (c) {
                c.checked = todas.checked;
            });
            atualizarBarra();
        });
    });
    caixasVenda.forEach(function (c) { c.addEventListener("change", atualizarBarra); });
    atualizarBarra();
}
