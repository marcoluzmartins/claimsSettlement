from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_BREAK
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import re

RED = RGBColor(0xEE, 0x3A, 0x43)
d = Document()
sec = d.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21.0)
for m in ("left_margin", "right_margin"): setattr(sec, m, Cm(2.5))
sec.top_margin, sec.bottom_margin = Cm(2.5), Cm(2.2)

st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
st.paragraph_format.space_after = Pt(8); st.paragraph_format.line_spacing = 1.3
for name, size in (("Heading 1", 15), ("Heading 2", 12.5)):
    h = d.styles[name]; h.font.name = "Calibri Light"; h.font.size = Pt(size)
    h.font.bold = False; h.font.color.rgb = RED
    h.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri Light")
    h.paragraph_format.space_before = Pt(14); h.paragraph_format.space_after = Pt(8)
    h.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT


def add_runs(par, text):
    """**negrito**, *itálico*, [[placeholder]] a amarelo."""
    for tok in re.split(r"(\[\[.*?\]\]|\*\*.*?\*\*|\*.*?\*)", text):
        if not tok: continue
        if tok.startswith("[["):
            r = par.add_run("[" + tok[2:-2] + "]"); r.font.highlight_color = WD_COLOR_INDEX.YELLOW
        elif tok.startswith("**"): par.add_run(tok[2:-2]).bold = True
        elif tok.startswith("*"): par.add_run(tok[1:-1]).italic = True
        else: par.add_run(tok)


def P(text, style=None):
    p = d.add_paragraph(style=style); add_runs(p, text); return p


def H1(t, brk=True):
    if brk: d.add_page_break()
    d.add_heading(t.upper(), 1)


def H2(t): d.add_heading(t, 2)


def caption(t):
    p = d.add_paragraph(); r = p.add_run(t); r.italic = True; r.font.size = Pt(9)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT


def table(header, rows, cap):
    t = d.add_table(rows=1, cols=len(header)); t.style = "Table Grid"
    for c, h in zip(t.rows[0].cells, header):
        c.text = ""; r = c.paragraphs[0].add_run(h.upper()); r.bold = True; r.font.size = Pt(8)
        r.font.color.rgb = RED
    for row in rows:
        cells = t.add_row().cells
        for c, v in zip(cells, row):
            c.text = ""; add_runs(c.paragraphs[0], v)
            for r in c.paragraphs[0].runs: r.font.size = Pt(9)
    for i, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr(); cs = OxmlElement("w:cantSplit"); trPr.append(cs)
        for c in row.cells:
            c.paragraphs[0].paragraph_format.keep_with_next = True
            c.paragraphs[0].paragraph_format.space_after = Pt(2)
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
    caption(cap)


def figure(path, cap, width=15.5):
    d.add_picture(path, width=Cm(width)); d.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(cap)


# header "| NLP" + page number
hp = sec.header.paragraphs[0]; r = hp.add_run("| NLP"); r.font.size = Pt(8); r.font.color.rgb = RED
fp = sec.footer.paragraphs[0]
for t, txt in (("begin", None), (None, "PAGE"), ("end", None)):
    run = fp.add_run()
    if t:
        e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), t); run._r.append(e)
    else:
        e = OxmlElement("w:instrText"); e.text = txt; run._r.append(e)

# ---------------- Capa
try:
    d.add_picture("/home/user/claimsSettlement/nlp_sentimento/logo_fep.png", width=Cm(6))
except Exception: pass
for _ in range(6): d.add_paragraph()
p = d.add_paragraph(); r = p.add_run("Modelos Generativos e Linguagem Natural"); r.bold = True; r.font.size = Pt(24)
p.alignment = WD_ALIGN_PARAGRAPH.LEFT
p = d.add_paragraph(); r = p.add_run("Classificação automática do sentimento financeiro de notícias"); r.font.size = Pt(14)
p.alignment = WD_ALIGN_PARAGRAPH.LEFT
P("14/12/2026 | Marco Luz Martins").alignment = WD_ALIGN_PARAGRAPH.LEFT
for _ in range(5): d.add_paragraph()
bt = d.add_table(rows=1, cols=1); bc = bt.rows[0].cells[0]
sh = OxmlElement("w:shd"); sh.set(qn("w:val"), "clear"); sh.set(qn("w:fill"), "EE3A43"); bc._tc.get_or_add_tcPr().append(sh)
bt.rows[0].height = Cm(7)

# ---------------- Índice
d.add_page_break(); d.add_heading("ÍNDICE", 1)
p = d.add_paragraph()
for t, txt in (("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None), ("end", None)):
    run = p.add_run()
    if t:
        e = OxmlElement("w:fldChar"); e.set(qn("w:fldCharType"), t); run._r.append(e)
    else:
        e = OxmlElement("w:instrText"); e.set(qn("xml:space"), "preserve"); e.text = txt; run._r.append(e)
st_el = OxmlElement("w:updateFields"); st_el.set(qn("w:val"), "true"); d.settings.element.append(st_el)

# ---------------- Resumo
H1("Resumo")
P("Este trabalho classificou o sentimento financeiro (*positive* ou *negative*) de 6000 excertos de texto relacionados com "
  "finanças, da amostra «Financial_News_alterado» (NOSIBLE). A amostra está perfeitamente equilibrada (3000 textos por classe) "
  "e não tem valores em falta nem textos duplicados. Foi seguido o processo CRISP-DM, com a limpeza do texto e a vetorização "
  "TF-IDF integradas numa *pipeline* ajustada apenas nos dados de treino de cada *fold*, o que evita *data leakage*. Foram "
  "comparados três classificadores, a regressão logística, a SVM linear e a *random forest*, com *nested cross-validation* "
  "estratificada (cinco *folds* externos e três internos). A regressão logística (accuracy 0.8657 ± 0.0091; F1-macro 0.8656) e "
  "a SVM linear (0.8643 ± 0.0048) tiveram desempenho equivalente, e ambas foram claramente superiores à *random forest* "
  "(0.8387 ± 0.0071) e ao *baseline* (0.50). Foi escolhida a regressão logística, por ter o F1-macro mais alto, devolver "
  "probabilidades diretamente e ser interpretável. Usada para sinalizar risco, com a probabilidade de a classe negativa ser "
  "superior a 0.4, deteta cerca de 95% dos textos negativos, e cerca de 77% dos alertas são corretos.")

# ---------------- Introdução
H1("Introdução", brk=False)
P("As notícias e os textos financeiros publicados online chegam em grande volume e com grande rapidez, e muitos têm impacto na "
  "perceção de risco e no valor das empresas. Ler tudo manualmente é impraticável. A classificação automática do sentimento "
  "permite triar esse fluxo, destacando os textos com maior probabilidade de implicar um impacto financeiro negativo.")
P("A tarefa é um problema de classificação supervisionada de texto: dado um excerto (*text*), prever o sentimento financeiro "
  "(*sentiment*), que reflete a probabilidade de os eventos descritos terem um impacto financeiro positivo ou negativo numa "
  "empresa. A descrição do conjunto de dados refere também a classe neutra, mas a amostra fornecida contém apenas as classes "
  "*positive* e *negative*, pelo que o problema estudado é binário. O conjunto de dados tem 6000 registos, com o domínio de "
  "origem (*netloc*) e o URL do documento, que não são usados como variáveis preditoras.")
P("O estudo seguiu o processo CRISP-DM (Chapman et al., 2000) e assentou em três princípios. O primeiro consistiu em aprender "
  "todos os passos de preparação, incluindo o vocabulário e os pesos TF-IDF, apenas com os dados de treino, dentro de cada "
  "*fold* (evitando *data leakage*). O segundo consistiu em justificar cada opção de preparação do texto com evidência dos "
  "dados. O terceiro consistiu em escolher os hiperparâmetros numa validação cruzada interna, dentro de cada *fold* externo da "
  "*nested cross-validation* (Varma e Simon, 2006; Cawley e Talbot, 2010).")
P("Foram comparados três classificadores com a accuracy, a precisão, o recall e o F1 (por classe e em média macro) e a matriz de "
  "confusão. O relatório termina com uma análise crítica da utilização dos resultados no apoio à decisão financeira, "
  "nomeadamente na sinalização de situações de risco.")
P("A secção Metodologia apresenta as cinco fases do CRISP-DM. A secção Resultados compara os modelos e analisa a sinalização "
  "de risco. A secção Conclusões resume os resultados, discute as limitações e sugere trabalho futuro.")

# ---------------- Metodologia
H1("Metodologia")
P("O estudo segue as cinco primeiras fases do CRISP-DM (Chapman et al., 2000): compreensão do negócio, compreensão dos dados, "
  "preparação dos dados, modelação e avaliação. Todo o trabalho foi realizado em Python, com pandas, numpy, scikit-learn "
  "(Pedregosa et al., 2011) e matplotlib. Foi fixada a semente aleatória (42) para tornar as experiências reproduzíveis, e "
  "todos os modelos foram avaliados nos mesmos *folds*, pelo que são diretamente comparáveis.")

H2("Compreensão do negócio")
P("No contexto financeiro, o sentimento de um texto sobre uma empresa é um sinal precoce de alterações de risco e de valor. "
  "O objetivo é classificar automaticamente cada excerto em positivo ou negativo, para apoiar a triagem de informação "
  "e a sinalização de situações de risco.")
P("O critério de sucesso não é apenas a accuracy. Os erros têm custos diferentes: **não detetar** um texto negativo (falso "
  "negativo da classe *negative*) pode deixar passar um sinal de risco, enquanto um falso alarme custa apenas tempo de análise. "
  "Por isso o critério principal de seleção é o **F1-macro**, que dá o mesmo peso às duas classes, e o recall da classe "
  "*negative* é acompanhado com especial atenção.")
P("Pressupostos: as etiquetas são tomadas como verdadeiras, embora tenham sido atribuídas por um processo automático da "
  "NOSIBLE e possam conter ruído; e os textos futuros seguem uma distribuição semelhante à da amostra.")

H2("Compreensão dos dados")
P("O ficheiro tem 6000 registos e quatro colunas: *text* (excerto), *sentiment* (alvo), *netloc* (domínio) e *url*. Não há "
  "valores em falta em nenhuma coluna e não existem textos duplicados.")
P("A amostra está perfeitamente equilibrada: 3000 textos positivos e 3000 negativos (Tabela 1 e Figura 1). Não há, por isso, "
  "desequilíbrio de classes a tratar, e um modelo que preveja sempre a mesma classe acerta em 50% dos casos; este é o valor de "
  "referência (*baseline*) que qualquer modelo tem de superar. Não existem textos da classe neutra.")
table(["Classe", "Registos", "Proporção"], [["positive", "3000", "50.0 %"], ["negative", "3000", "50.0 %"]],
      "Tabela 1. Distribuição do alvo.")
figure("/home/user/claimsSettlement/nlp_sentimento/resultados/01_exploracao.png", "Figura 1. Distribuição do alvo e do número de palavras por texto.")
P("Os textos têm em média 94.3 palavras nos negativos e 95.6 nos positivos (mediana 88 e 93; mínimo 5 e máximo 222). O "
  "comprimento é, assim, quase igual nas duas classes, pelo que não distingue o sentimento. As palavras mais frequentes são "
  "semelhantes nas duas classes (*company*, *year*, *said*, *market*), e distinguem-se sobretudo pelo uso de *not* e *over* "
  "nos negativos e de *new*, *growth* e *business* nos positivos.")
P("Os textos provêm de 1974 domínios distintos. O mais frequente, finance.yahoo.com, tem 177 textos (3%), pelo que não há uma "
  "fonte dominante. Há, no entanto, domínios com tendência para uma classe (Tabela 2): por exemplo, 78% dos textos de "
  "www.prnewswire.com e 79% dos de www.zacks.com são positivos, e 64% dos de www.thestreet.com são negativos. Como teste, um "
  "modelo que prevê o sentimento **só** a partir do domínio obtém uma accuracy de 0.609 ± 0.008, acima de 0.50. O domínio "
  "contém alguma informação sobre o sentimento, mas muito menos do que o texto (0.866), e por isso não é usado como "
  "variável, para o modelo aprender o conteúdo e não a fonte.")
table(["Domínio", "Negativos", "Positivos", "Total"], [
    ["finance.yahoo.com", "81", "96", "177"], ["www.fool.com", "53", "81", "134"], ["www.zacks.com", "23", "85", "108"],
    ["www.benzinga.com", "44", "53", "97"], ["www.insidermonkey.com", "49", "46", "95"],
    ["www.thestreet.com", "59", "33", "92"], ["www.prnewswire.com", "19", "68", "87"],
    ["www.stocktitan.net", "18", "52", "70"], ["www.nasdaq.com", "24", "42", "66"], ["www.cnbc.com", "42", "24", "66"],
], "Tabela 2. Os dez domínios mais frequentes e a sua distribuição por classe.")

H2("Preparação dos dados")
P("Todos os passos de limpeza são determinísticos e aplicados a cada texto; a vetorização aprende o vocabulário apenas no "
  "treino de cada *fold*. As opções tomadas e a sua justificação foram as seguintes (Tabela 3).")
table(["Decisão", "Opção", "Justificação"], [
    ["Valores em falta", "Remover registos sem *text* ou *sentiment* (nenhum removido)", "Sem texto ou alvo o registo não é utilizável."],
    ["Duplicados", "Verificados (nenhum)", "Evitaria que o mesmo texto estivesse em treino e validação."],
    ["Normalização", "Minúsculas; remoção de URLs e pontuação", "Reduz a dimensão do vocabulário sem perder sentido."],
    ["Números", "Percentagens → «pct»; valores monetários → «money»; outros → «num»", "Preserva a informação de que há um valor, sem multiplicar *tokens* raros."],
    ["Stopwords", "Lista inglesa, mantendo *not*, *no*, *against*, *up*, *down*, *over*, *under*", "Negações e palavras de direção alteram o sentido financeiro."],
    ["Vetorização", "TF-IDF com *sublinear tf*, *min_df* = 2, unigramas ou bigramas (escolhidos na validação interna)", "Dá mais peso a termos distintivos; os bigramas testam expressões como «profit warning»."],
    ["Desequilíbrio", "Nenhum tratamento", "As classes são exatamente iguais."],
    ["Lematização", "Não aplicada", "Reduz dependências; o TF-IDF com bigramas compensa parte da variação morfológica."],
    ["Variáveis *netloc* e *url*", "Não usadas como preditoras", "O domínio dá alguma informação sobre a fonte, mas não sobre o conteúdo (Compreensão dos dados)."],
], "Tabela 3. Resumo das decisões de preparação dos dados.")
P("Exemplo: «Under this partnership, Covestro's key role is to offer more sustainable plastic solutions…» passa a «under "
  "partnership covestro key role offer sustainable plastic solutions carbon footprint data alibaba cloud energy expert…».")

H2("Modelação")
P("Foram comparados três classificadores adequados a texto de alta dimensão e esparso:")
P("**Regressão logística**: modelo probabilístico simples e interpretável, cujos coeficientes mostram os termos "
  "mais associados a cada classe. Hiperparâmetros: C e intervalo de n-gramas.", style="List Bullet")
P("**SVM linear** (*LinearSVC*): classificador de margem máxima, tipicamente muito competitivo em texto (Joachims, 1998). "
  "Hiperparâmetros: C e intervalo de n-gramas.", style="List Bullet")
P("**Random forest**: *ensemble* de árvores, que capta interações entre termos, mas é menos eficiente em espaços muito "
  "esparsos. Hiperparâmetros: número de árvores, tamanho mínimo da folha e intervalo de n-gramas.", style="List Bullet")
P("Os hiperparâmetros pesquisados constam da Tabela 4. O *baseline* prevê sempre a mesma classe e tem accuracy de 0.50.")
table(["Modelo", "Hiperparâmetros pesquisados"], [
    ["Regressão logística", "C ∈ {0.5, 1, 5, 10}; n-gramas ∈ {(1,1), (1,2)}"],
    ["SVM linear", "C ∈ {0.1, 0.5, 1, 2}; n-gramas ∈ {(1,1), (1,2)}"],
    ["Random forest", "árvores ∈ {200, 400}; folha mínima ∈ {1, 2}; n-gramas ∈ {(1,1), (1,2)}"],
], "Tabela 4. Valores de hiperparâmetros pesquisados em cada modelo.")

H2("Avaliação")
P("O desempenho foi medido com *nested cross-validation* estratificada: cinco *folds* externos, usados apenas para medir; "
  "dentro do treino de cada um, uma pesquisa em grelha com três *folds* internos escolheu os hiperparâmetros pelo F1-macro. "
  "O modelo escolhido foi reajustado a todo o treino externo e previu o *fold* de validação. As métricas foram resumidas pela "
  "média e pelo desvio-padrão dos cinco *folds* externos.")
P("As métricas foram: **accuracy**; **precisão**, **recall** e **F1**, por classe e em média macro; e a **matriz de confusão**, "
  "obtida com as previsões *out-of-fold* de todos os registos, que mostra os tipos de erro. Como as classes são iguais, a "
  "accuracy e o F1-macro quase coincidem; o recall da classe *negative* é analisado em separado porque corresponde aos riscos "
  "não detetados. Para a análise de risco, foi ainda reservado um conjunto de teste de 20% (1200 textos, estratificado), "
  "onde se avaliou o efeito do limiar de alerta.")

# ---------------- Resultados
H1("Resultados")
P("A Tabela 5 resume o desempenho dos três modelos (média ± desvio-padrão nos cinco *folds* externos).")
table(["Modelo", "Accuracy", "Precisão macro", "Recall macro", "F1-macro", "Recall negative"], [
    ["Regressão logística", "0.8657 ± 0.0091", "0.8659 ± 0.0091", "0.8657 ± 0.0091", "**0.8656 ± 0.0091**", "0.8740 ± 0.0111"],
    ["SVM linear", "0.8643 ± 0.0048", "0.8646 ± 0.0048", "0.8643 ± 0.0048", "0.8643 ± 0.0048", "0.8760 ± 0.0079"],
    ["Random forest", "0.8387 ± 0.0071", "0.8388 ± 0.0071", "0.8387 ± 0.0071", "0.8387 ± 0.0071", "0.8313 ± 0.0090"],
    ["Baseline (mesma classe)", "0.5000", "–", "0.5000", "–", "–"],
], "Tabela 5. Desempenho dos modelos (nested cross-validation).")
P("A regressão logística e a SVM linear têm desempenho equivalente: a diferença de F1-macro (0.0013) é muito inferior ao "
  "desvio-padrão entre *folds* (0.005 a 0.009), pelo que não são distinguíveis. A *random forest* é inferior aos dois em cerca "
  "de 0.027 de accuracy, uma diferença bastante maior do que o desvio-padrão. Todos superam largamente o *baseline* "
  "(0.50). Uma explicação plausível para a *random forest* ser pior é que, com milhares de termos esparsos, as árvores dividem a "
  "informação por muitas variáveis fracas, enquanto os modelos lineares combinam todas.")
figure("/home/user/claimsSettlement/nlp_sentimento/resultados/03_matrizes_confusao_nested.png", "Figura 2. Matrizes de confusão (previsões out-of-fold).")
P("Na regressão logística, dos 3000 textos negativos 2622 foram bem classificados e 378 foram previstos como positivos; dos "
  "3000 positivos, 2572 foram bem classificados e 428 foram previstos como negativos. Os dois tipos de erro têm frequência "
  "semelhante (precisão e recall de 0.860 e 0.874 na classe negativa, 0.872 e 0.857 na positiva), o que é coerente com "
  "classes equilibradas. A *random forest* erra mais nas duas classes (506 negativos e 462 positivos mal classificados).")
P("**Escolha do melhor classificador.** Foi escolhida a **regressão logística**, por três razões. Primeiro, tem o F1-macro "
  "médio mais alto (0.8656), embora empatado com a SVM linear dentro do ruído. Segundo, devolve probabilidades diretamente, o que "
  "permite definir limiares de alerta sem calibração adicional; a SVM exigiria calibrar as saídas. Terceiro, é "
  "interpretável (Tabela 6), o que permite auditar o que o modelo aprendeu. A SVM linear é uma alternativa igualmente válida, "
  "com ligeira vantagem de estabilidade (menor desvio-padrão) e de recall da classe negativa (0.8760 contra 0.8740, "
  "diferença não significativa).")
P("**Termos mais influentes.** A Tabela 6 mostra os termos com maiores coeficientes por classe na regressão logística. Os "
  "negativos fazem sentido financeiramente (queda, corte, perda, ações judiciais e investigações); os positivos refletem "
  "crescimento e expansão. Aparecem alguns termos mais fracos, como *energy* e *technology*, que provavelmente refletem temas "
  "e não o sentimento em si, e indicam um possível viés temático.")
table(["Classe", "Termos mais associados"], [
    ["negative", "down, not, fell, decline, cut, against, lost, negative, lawsuit, investigation"],
    ["positive", "growth, strong, solutions, new, strategic, positive, energy, technology, expansion, buy"],
], "Tabela 6. Termos mais associados a cada classe (regressão logística).")

H2("Hiperparâmetros escolhidos")
P("A Tabela 7 mostra os hiperparâmetros escolhidos em cada *fold* externo. Os valores variam pouco: a regressão logística "
  "escolheu C = 1 em dois *folds* e C = 5 em três; a SVM linear escolheu C = 0.1 em três e C = 0.5 em dois; a *random forest* "
  "escolheu 200 ou 400 árvores e folha mínima de 1 ou 2. Os bigramas foram escolhidos em dois dos cinco *folds* na "
  "regressão logística e em dois na SVM, o que indica que não trazem um ganho consistente sobre os unigramas.")
table(["Fold", "Regressão logística", "SVM linear", "Random forest"], [
    ["1", "C = 1; (1,1)", "C = 0.1; (1,1)", "folha 2; 400 árvores; (1,1)"],
    ["2", "C = 5; (1,2)", "C = 0.1; (1,1)", "folha 1; 400 árvores; (1,1)"],
    ["3", "C = 5; (1,1)", "C = 0.5; (1,2)", "folha 2; 400 árvores; (1,2)"],
    ["4", "C = 5; (1,2)", "C = 0.5; (1,2)", "folha 2; 200 árvores; (1,2)"],
    ["5", "C = 1; (1,1)", "C = 0.1; (1,1)", "folha 2; 200 árvores; (1,2)"],
], "Tabela 7. Hiperparâmetros escolhidos em cada fold externo.")

H2("Apoio à decisão financeira e sinalização de risco")
P("O modelo final devolve, para cada texto, a probabilidade de pertencer à classe *negative*. Um alerta de risco é emitido "
  "quando essa probabilidade ultrapassa um limiar. A escolha do limiar é uma decisão de negócio, que equilibra duas "
  "preocupações: a deteção do maior número possível de textos negativos (recall) e o número de falsos alarmes (precisão). A "
  "Tabela 8 mostra o efeito do limiar no conjunto de teste (1200 textos, dos quais 600 negativos).")
table(["Limiar", "Alertas", "Recall negative", "Precisão negative", "Negativos não detetados"], [
    ["0.3", "863", "0.987", "0.686", "cerca de 8"],
    ["0.4", "737", "0.950", "0.773", "cerca de 30"],
    ["0.5", "614", "0.877", "0.857", "cerca de 74"],
    ["0.6", "480", "0.732", "0.915", "cerca de 161"],
    ["0.7", "334", "0.525", "0.943", "cerca de 285"],
], "Tabela 8. Efeito do limiar de alerta no conjunto de teste (regressão logística).")
P("O compromisso é claro: com um limiar baixo (0.3), quase todos os textos negativos são detetados (98.7%), mas cerca de "
  "31% dos alertas são falsos; com um limiar alto (0.7), os alertas são fiáveis (94.3%), mas quase metade dos textos negativos "
  "passa despercebida. Como os falsos negativos deixam passar risco real, sugere-se um **limiar de 0.4** para a triagem: "
  "deteta cerca de 95% dos textos negativos e cerca de 77% dos alertas são corretos. O limiar de 0.7 pode ser usado para "
  "alertas prioritários, em que os analistas só querem os casos mais seguros. O custo de cada tipo de erro, que a empresa "
  "conhece e nós não, deve fixar o limiar definitivo.")
P("**Utilização prática.** Os resultados podem apoiar: (i) a triagem de grande volume de notícias, priorizando para análise "
  "humana os textos sinalizados e ordenando-os pela probabilidade de serem negativos; (ii) a monitorização de empresas ou "
  "carteiras, acompanhando a evolução da proporção de textos negativos ao longo do tempo; (iii) a deteção de concentração de "
  "alertas em certos domínios ou temas (na amostra de teste, www.telegraph.co.uk, www.foxbusiness.com ou www.businessinsider.com "
  "têm taxas de alerta de 83% a 100%, mas com poucos textos, o que exige cautela); e (iv) como um indicador complementar, e "
  "não único, em modelos de risco de crédito, de mercado ou reputacional.")
P("**Limitações e cuidados.** (i) Os erros não são simétricos: os falsos negativos deixam passar risco real e os falsos "
  "positivos geram custo de análise. (ii) Cerca de 13% dos textos são mal classificados, pelo que o modelo não deve decidir "
  "sozinho. (iii) As etiquetas são automáticas e podem conter ruído. (iv) O modelo é *bag-of-words* e não capta ironia, "
  "negação complexa nem contexto, nem distingue a quem se refere o sentimento. (v) Há viés possível por fonte e por tema: o "
  "domínio sozinho prevê o sentimento com 61% de accuracy, e termos como *energy* e *technology* aparecem associados à classe "
  "positiva. (vi) A amostra só tem textos positivos e negativos, enquanto a realidade tem muitos textos neutros, que o modelo "
  "classificaria forçosamente numa das duas classes, o que gera falsos alarmes. (vii) O desempenho pode degradar-se com a "
  "deriva da linguagem e do mercado, pelo que exige reavaliação periódica. (viii) O sentimento do texto não equivale a "
  "impacto financeiro efetivo. Por isso o modelo deve apoiar, e não substituir, o julgamento humano, com revisão dos alertas e "
  "monitorização contínua.")

# ---------------- Conclusões
H1("Conclusões")
P("Foram comparados três classificadores para prever o sentimento financeiro (positivo ou negativo) de 6000 excertos de "
  "texto. A regressão logística e a SVM linear, com TF-IDF, tiveram desempenho equivalente (accuracy de 0.866 e 0.864) e "
  "superior ao da *random forest* (0.839) e ao do *baseline* (0.50). Foi escolhida a regressão logística, por ter o F1-macro "
  "mais alto, devolver probabilidades e ser interpretável. A preparação do texto foi simples (minúsculas, normalização de "
  "números, remoção de *stopwords* preservando negações), e os bigramas não trouxeram ganho consistente.")
P("Na sinalização de risco, um limiar de 0.4 para a probabilidade de a classe ser negativa deteta cerca de 95% dos textos "
  "negativos, com cerca de 77% de alertas corretos, o que torna o modelo útil como instrumento de triagem.")
P("**Limitações do estudo.** A amostra tem 6000 registos, só duas classes e etiquetas automáticas; o TF-IDF não capta "
  "contexto; não foi feita validação temporal, e o domínio de origem contém algum sinal sobre a classe. Não foram feitas "
  "experiências formais para cada opção de limpeza (por exemplo, com e sem lematização), pelo que essas escolhas não foram "
  "validadas com números.")
P("**Trabalho futuro.** Comparar com representações contextuais, como *embeddings* de modelos de linguagem pré-treinados "
  "(por exemplo FinBERT) ou *fine-tuning* de um *transformer*; recorrer a modelos generativos (LLM) em modo *zero-shot* ou "
  "*few-shot* como comparação; incluir a classe neutra; validar com divisão temporal; e definir os limiares de alerta com "
  "custos explícitos dos erros.")

# ---------------- Referências
H1("Referências")
for r in [
    "Cawley, G. C., e Talbot, N. L. C. (2010). On over-fitting in model selection and subsequent selection bias in performance evaluation. *Journal of Machine Learning Research*, 11, 2079–2107.",
    "Chapman, P., Clinton, J., Kerber, R., Khabaza, T., Reinartz, T., Shearer, C., e Wirth, R. (2000). *CRISP-DM 1.0: Step-by-step data mining guide*. SPSS Inc.",
    "Joachims, T. (1998). Text categorization with support vector machines: Learning with many relevant features. In *European Conference on Machine Learning* (pp. 137–142). Springer.",
    "Pedregosa, F. et al. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research*, 12, 2825–2830.",
    "Salton, G., e Buckley, C. (1988). Term-weighting approaches in automatic text retrieval. *Information Processing & Management*, 24(5), 513–523.",
    "Varma, S., e Simon, R. (2006). Bias in error estimation when using cross-validation for model selection. *BMC Bioinformatics*, 7, 91.",
]:
    P(r)

# ---------------- Anexos
H1("Anexos")
H2("Tabelas complementares")
P("A Tabela A1 mostra o desempenho dos mesmos modelos num único conjunto de teste (20% dos dados, 1200 textos), usado na análise do limiar de risco. As conclusões são as mesmas da *nested cross-validation*.")
table(["Modelo", "Accuracy", "F1-macro"], [
    ["SVM linear", "0.8675", "0.8675"], ["Regressão logística", "0.8650", "0.8650"], ["Random forest", "0.8542", "0.8542"]],
    "Tabela A1. Desempenho no conjunto de teste (20%).")
table(["Modelo", "Classe", "Precisão", "Recall", "F1"], [
    ["Regressão logística", "negative", "0.860", "0.874", "0.867"], ["Regressão logística", "positive", "0.872", "0.857", "0.865"],
    ["SVM linear", "negative", "0.856", "0.876", "0.866"], ["SVM linear", "positive", "0.873", "0.853", "0.863"],
    ["Random forest", "negative", "0.844", "0.831", "0.837"], ["Random forest", "positive", "0.834", "0.846", "0.840"]],
    "Tabela A2. Métricas por classe (previsões out-of-fold da nested cross-validation).")

d.save("/home/user/claimsSettlement/nlp_sentimento/Relatorio_NLP.docx")
