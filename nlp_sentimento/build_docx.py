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
    for row in t.rows:
        for c in row.cells:
            c.paragraphs[0].paragraph_format.space_after = Pt(2)
            c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT
    caption(cap)


def figure(path_hint, cap):
    p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"[[Inserir figura: {path_hint}]]"); r.font.highlight_color = WD_COLOR_INDEX.YELLOW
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
    d.add_picture("/tmp/claude-0/s/202689938250/scratchpad/img/c-001.png", width=Cm(6))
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
P("[[No Word: clicar com o botão direito no índice e escolher «Atualizar campo» → «Atualizar tabela inteira».]]")

# ---------------- Resumo
H1("Resumo")
P("Este trabalho classificou o sentimento financeiro (*positive*, *neutral* ou *negative*) de [[N]] excertos de texto "
  "relacionados com finanças, da amostra «Financial_News_alterado» (NOSIBLE). Foi seguido o processo CRISP-DM, com toda a "
  "preparação do texto e a vetorização TF-IDF integradas numa *pipeline* ajustada apenas nos dados de treino de cada *fold*, "
  "o que evita *data leakage*. [[Resumir as decisões de preparação: duplicados removidos, n-gramas, stopwords.]] Foram comparados "
  "três classificadores, a regressão logística, a SVM linear e a *random forest*, com *nested cross-validation* estratificada "
  "(cinco *folds* externos e três internos). O melhor foi [[modelo]] (accuracy [[x.xxxx ± x.xxxx]]; F1-macro [[x.xxxx]]; "
  "recall da classe negativa [[x.xxxx]]). [[Uma frase sobre a aplicação à sinalização de risco e a principal limitação.]]")

# ---------------- Introdução
H1("Introdução", brk=False)
P("As notícias e os textos financeiros publicados online chegam em grande volume e com grande rapidez, e muitos têm impacto na "
  "perceção de risco e no valor das empresas. Ler tudo manualmente é impraticável. A classificação automática do sentimento "
  "permite triar esse fluxo, destacando os textos com maior probabilidade de implicar um impacto financeiro negativo.")
P("A tarefa é um problema de classificação supervisionada de texto com três classes: dado um excerto (*text*), prever o "
  "sentimento financeiro (*sentiment*), que reflete a probabilidade de os eventos descritos terem um impacto financeiro "
  "positivo, neutro ou negativo numa empresa. O conjunto de dados tem [[N]] registos, com o domínio de origem (*netloc*) e o "
  "URL do documento, que não são usados como variáveis preditoras.")
P("O estudo seguiu o processo CRISP-DM (Chapman et al., 2000) e assentou em três princípios. O primeiro consistiu em aprender "
  "todos os passos de preparação, incluindo o vocabulário e os pesos TF-IDF, apenas com os dados de treino, dentro de cada "
  "*fold* (evitando *data leakage*). O segundo consistiu em justificar cada opção de preparação do texto com evidência dos "
  "dados. O terceiro consistiu em escolher os hiperparâmetros numa validação cruzada interna, dentro de cada *fold* externo da "
  "*nested cross-validation* (Varma e Simon, 2006; Cawley e Talbot, 2010).")
P("Foram comparados três classificadores com métricas adequadas a um problema multiclasse: accuracy, precisão, recall e F1 "
  "(macro e por classe) e matriz de confusão. O relatório termina com uma análise crítica da utilização dos resultados no apoio "
  "à decisão financeira, nomeadamente na sinalização de situações de risco.")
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
  "O objetivo é classificar automaticamente cada excerto em positivo, neutro ou negativo, para apoiar a triagem de informação "
  "e a sinalização de situações de risco.")
P("O critério de sucesso não é apenas a accuracy. Os erros têm custos diferentes: **não detetar** um texto negativo (falso "
  "negativo da classe *negative*) pode deixar passar um sinal de risco, enquanto um falso alarme custa apenas tempo de análise. "
  "Por isso o critério principal de seleção é o **F1-macro**, que dá o mesmo peso às três classes, e o recall da classe "
  "*negative* é acompanhado com especial atenção.")
P("Pressupostos: as etiquetas são tomadas como verdadeiras, embora tenham sido atribuídas por um processo automático da "
  "NOSIBLE e possam conter ruído; e os textos futuros seguem uma distribuição semelhante à da amostra.")

H2("Compreensão dos dados")
P("O ficheiro tem [[N]] registos e quatro colunas: *text* (excerto), *sentiment* (alvo), *netloc* (domínio) e *url*. "
  "[[Valores em falta: ...]]. [[Duplicados: n textos repetidos (x%)]].")
P("Distribuição do alvo: [[n positivos (x%), n neutros (x%), n negativos (x%)]]. [[Comentar se está equilibrado; o rácio entre "
  "a maior e a menor classe e o baseline de prever sempre a classe maioritária (accuracy = x%).]]")
table(["Classe", "Registos", "Proporção"], [["positive", "[[ ]]", "[[ ]]"], ["neutral", "[[ ]]", "[[ ]]"],
      ["negative", "[[ ]]", "[[ ]]"]], "Tabela 1. Distribuição do alvo.")
figure("resultados/01_exploracao.png", "Figura 1. Distribuição do alvo e do número de palavras por texto.")
P("Comprimento dos textos: mediana de [[x]] palavras, [[comentar diferenças entre classes]]. Termos mais frequentes por "
  "classe: [[colar do log_resultados.txt]]. Domínios: [[n domínios distintos; os 3 mais frequentes e a sua proporção]]. "
  "[[Comentar se algum domínio se concentra numa classe, o que poderia induzir viés.]]")

H2("Preparação dos dados")
P("Todos os passos de limpeza são determinísticos e aplicados a cada texto; a vetorização aprende o vocabulário apenas no "
  "treino de cada *fold*. As opções tomadas e a sua justificação foram as seguintes (Tabela 2).")
table(["Decisão", "Opção", "Justificação"], [
    ["Valores em falta", "Remover registos sem *text* ou *sentiment*", "Sem texto ou alvo o registo não é utilizável."],
    ["Duplicados", "Remover textos idênticos [[confirmar com experiência]]", "Evita que o mesmo texto esteja em treino e validação."],
    ["Normalização", "Minúsculas; remoção de URLs e pontuação", "Reduz a dimensão do vocabulário sem perder sentido."],
    ["Números", "Percentagens → «pct»; valores monetários → «money»; outros → «num»", "Preserva a informação de que há um valor, sem multiplicar *tokens* raros."],
    ["Stopwords", "Lista inglesa, mantendo *not*, *no*, *against*, *up*, *down*, *over*, *under*", "Negações e palavras de direção alteram o sentido financeiro."],
    ["Vetorização", "TF-IDF com *sublinear tf*, *min_df* = 2, unigramas ou bigramas", "Dá mais peso a termos distintivos; os bigramas captam expressões como «profit warning»."],
    ["Desequilíbrio", "*class_weight* = balanced [[confirmar se necessário]]", "Evita que a classe maioritária domine o treino."],
    ["Lematização", "Não aplicada [[ou justificar se testada]]", "Reduz dependências; o TF-IDF com bigramas compensa parte da variação morfológica."],
], "Tabela 2. Resumo das decisões de preparação dos dados.")
P("[[Se forem feitas experiências para justificar alguma opção (por exemplo, com e sem bigramas ou com e sem *class_weight*), "
  "apresentar aqui a tabela com a accuracy e o F1-macro médios, como no relatório AATD.]]")

H2("Modelação")
P("Foram comparados três classificadores lineares e de *ensemble* adequados a texto de alta dimensão e esparso:")
P("**Regressão logística** multinomial: modelo probabilístico simples e interpretável, cujos coeficientes mostram os termos "
  "mais associados a cada classe. Hiperparâmetros: C e intervalo de n-gramas.", style="List Bullet")
P("**SVM linear** (*LinearSVC*): classificador de margem máxima, tipicamente muito competitivo em texto (Joachims, 1998). "
  "Hiperparâmetros: C e intervalo de n-gramas.", style="List Bullet")
P("**Random forest**: *ensemble* de árvores, que capta interações entre termos, mas é menos eficiente em espaços muito "
  "esparsos. Hiperparâmetros: número de árvores, tamanho mínimo da folha e intervalo de n-gramas.", style="List Bullet")
P("Os hiperparâmetros pesquisados constam da Tabela 3. [[Acrescentar um baseline (classe maioritária) para referência.]]")
table(["Modelo", "Hiperparâmetros pesquisados"], [
    ["Regressão logística", "C ∈ {0.5, 1, 5, 10}; n-gramas ∈ {(1,1), (1,2)}"],
    ["SVM linear", "C ∈ {0.1, 0.5, 1, 2}; n-gramas ∈ {(1,1), (1,2)}"],
    ["Random forest", "árvores ∈ {200, 400}; folha mínima ∈ {1, 2}; n-gramas ∈ {(1,1), (1,2)}"],
], "Tabela 3. Valores de hiperparâmetros pesquisados em cada modelo.")

H2("Avaliação")
P("O desempenho foi medido com *nested cross-validation* estratificada: cinco *folds* externos, usados apenas para medir; "
  "dentro do treino de cada um, uma pesquisa em grelha com três *folds* internos escolheu os hiperparâmetros pelo F1-macro. "
  "O modelo escolhido foi reajustado a todo o treino externo e previu o *fold* de validação. As métricas foram resumidas pela "
  "média e pelo desvio-padrão dos cinco *folds* externos.")
P("As métricas foram: **accuracy**; **precisão**, **recall** e **F1**, por classe e em média macro (média simples das três "
  "classes, adequada porque trata cada classe por igual mesmo que sejam desiguais em tamanho); e a **matriz de confusão**, "
  "obtida com as previsões *out-of-fold* de todos os registos, que mostra que classes se confundem.")

# ---------------- Resultados
H1("Resultados")
P("A Tabela 4 resume o desempenho dos três modelos (média ± desvio-padrão nos cinco *folds* externos).")
table(["Modelo", "Accuracy", "Precisão macro", "Recall macro", "F1-macro", "Recall negative"],
      [["Regressão logística"] + ["[[ ]]"] * 5, ["SVM linear"] + ["[[ ]]"] * 5, ["Random forest"] + ["[[ ]]"] * 5,
       ["Baseline (maioritária)"] + ["[[ ]]"] * 5], "Tabela 4. Desempenho dos modelos (nested cross-validation).")
P("[[Comentar: qual o melhor; se a diferença é maior do que o desvio-padrão (ou seja, se é distinguível); como se comparam "
  "com o baseline.]]")
figure("resultados/03_matrizes_confusao_nested.png", "Figura 2. Matrizes de confusão (previsões out-of-fold).")
P("[[Comentar os erros mais frequentes, por exemplo se o neutro se confunde com o positivo ou o negativo, e porquê.]]")
P("**Escolha do melhor classificador.** [[Indicar o modelo e justificar com F1-macro, recall da classe negativa e estabilidade "
  "entre *folds*, e não apenas com a accuracy; referir também o custo computacional e a interpretabilidade.]]")
P("**Termos mais influentes.** A Tabela 5 mostra os termos com maiores coeficientes por classe na regressão logística. "
  "[[Comentar se fazem sentido do ponto de vista financeiro e se há termos espúrios, como nomes de fontes.]]")
table(["Classe", "Termos mais associados"], [["positive", "[[ ]]"], ["neutral", "[[ ]]"], ["negative", "[[ ]]"]],
      "Tabela 5. Termos mais associados a cada classe.")

H2("Hiperparâmetros escolhidos")
P("[[Resumir os hiperparâmetros escolhidos em cada fold (anexo A1) e comentar a estabilidade.]]")

H2("Apoio à decisão financeira e sinalização de risco")
P("O modelo final devolve, para cada texto, a probabilidade de pertencer à classe *negative*. Um alerta de risco é emitido "
  "quando essa probabilidade ultrapassa um limiar. A escolha do limiar é uma decisão de negócio, que equilibra duas "
  "preocupações: a deteção do maior número possível de textos negativos (recall) e o número de falsos alarmes (precisão).")
table(["Limiar", "Alertas", "Recall negative", "Precisão negative"],
      [[f"{l}", "[[ ]]", "[[ ]]", "[[ ]]"] for l in ("0.3", "0.4", "0.5", "0.6", "0.7")],
      "Tabela 6. Efeito do limiar de alerta no conjunto de teste.")
P("[[Comentar a tabela e propor um limiar justificado, por exemplo um limiar baixo para triagem (privilegia o recall) e um mais "
  "alto para alertas urgentes (privilegia a precisão).]]")
P("**Utilização prática.** Os resultados podem apoiar: (i) a triagem de grande volume de notícias, priorizando os textos "
  "sinalizados para análise humana; (ii) a monitorização de empresas ou carteiras, acompanhando a evolução da proporção de "
  "textos negativos ao longo do tempo; (iii) a deteção de concentração de alertas em certos domínios ou temas "
  "[[Tabela de domínios com mais alertas]]; e (iv) como um indicador complementar, e não único, em modelos de risco de crédito, "
  "de mercado ou reputacional.")
P("**Limitações e cuidados.** (i) Os erros não são simétricos: os falsos negativos deixam passar risco real e os falsos "
  "positivos geram custo de análise. (ii) As etiquetas são automáticas e podem conter ruído. (iii) O modelo é *bag-of-words* e "
  "não capta ironia, negação complexa nem contexto, nem distingue a quem se refere o sentimento. (iv) Pode haver viés por "
  "fonte ou por tema. (v) O desempenho pode degradar-se com a deriva da linguagem e do mercado, pelo que exige reavaliação "
  "periódica. (vi) O sentimento do texto não equivale a impacto financeiro efetivo. Por isso o modelo deve apoiar, e não "
  "substituir, o julgamento humano, com revisão dos alertas e monitorização contínua.")

# ---------------- Conclusões
H1("Conclusões")
P("[[Resumir: melhor modelo e desempenho; principais decisões de preparação; resultados da sinalização de risco.]]")
P("**Limitações do estudo.** [[Por exemplo: amostra de 6000 registos; etiquetas automáticas; TF-IDF sem contexto; sem "
  "validação temporal.]]")
P("**Trabalho futuro.** Comparar com representações contextuais, como *embeddings* de modelos de linguagem pré-treinados "
  "(por exemplo FinBERT) ou *fine-tuning* de um *transformer*; recorrer a modelos generativos (LLM) em modo *zero-shot* ou "
  "*few-shot* como comparação; validar com divisão temporal; e calibrar as probabilidades para definir limiares com custos "
  "explícitos.")

# ---------------- Referências
H1("Referências")
for r in [
    "Cawley, G. C., e Talbot, N. L. C. (2010). On over-fitting in model selection and subsequent selection bias in performance evaluation. *Journal of Machine Learning Research*, 11, 2079–2107.",
    "Chapman, P., Clinton, J., Kerber, R., Khabaza, T., Reinartz, T., Shearer, C., e Wirth, R. (2000). *CRISP-DM 1.0: Step-by-step data mining guide*. SPSS Inc.",
    "Joachims, T. (1998). Text categorization with support vector machines: Learning with many relevant features. In *European Conference on Machine Learning* (pp. 137–142). Springer.",
    "Malo, P., Sinha, A., Korhonen, P., Wallenius, J., e Takala, P. (2014). Good debt or bad debt: Detecting semantic orientations in economic texts. *Journal of the Association for Information Science and Technology*, 65(4), 782–796.",
    "Pedregosa, F. et al. (2011). Scikit-learn: Machine learning in Python. *Journal of Machine Learning Research*, 12, 2825–2830.",
    "Salton, G., e Buckley, C. (1988). Term-weighting approaches in automatic text retrieval. *Information Processing & Management*, 24(5), 513–523.",
    "Varma, S., e Simon, R. (2006). Bias in error estimation when using cross-validation for model selection. *BMC Bioinformatics*, 7, 91.",
]:
    P(r)

# ---------------- Anexos
H1("Anexos")
H2("Tabelas complementares")
table(["Modelo", "Fold", "Hiperparâmetros escolhidos"], [["[[ ]]", "[[ ]]", "[[ ]]"]],
      "Tabela A1. Hiperparâmetros escolhidos pela pesquisa em grelha em cada fold externo (ficheiros resultados/hiperparametros_*.csv).")

d.save("/home/user/claimsSettlement/nlp_sentimento/Relatorio_NLP_molde.docx")
