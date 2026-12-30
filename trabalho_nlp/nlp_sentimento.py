"""Trabalho de NLP - classificação de sentimento em notícias financeiras.

Utilização:
    pip install -r requirements.txt
    python nlp_sentimento.py Financial_News_alterado.csv   (ou .xlsx)

Os resultados (tabelas, gráficos e relatórios) ficam na pasta "resultados".
"""
import re
import sys
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import nltk
import numpy as np
import pandas as pd
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from scipy.stats import binomtest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score,
                             classification_report, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import (GridSearchCV, GroupKFold,
                                     StratifiedKFold, cross_val_predict,
                                     cross_val_score, train_test_split)
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

SEMENTE = 42
# Preenchida em limpar() com as classes que existem de facto nos dados.
CLASSES = []
# Variantes de etiquetas aceites; o resto é reportado e removido.
ETIQUETAS = {
    "negative": "negative", "neg": "negative", "negativo": "negative",
    "neutral": "neutral", "neu": "neutral", "neutro": "neutral",
    "positive": "positive", "pos": "positive", "positivo": "positive",
}
NEGACOES = {"no", "not", "nor", "never", "against", "down", "up",
            "below", "above"}
SAIDA = Path("resultados")


def carregar(caminho):
    """Passo 1: lê CSV (deteta o separador) ou Excel."""
    if caminho.suffix.lower() in {".xlsx", ".xls"}:
        dados = pd.read_excel(caminho)
    else:
        try:
            dados = pd.read_csv(caminho, sep=None, engine="python",
                                encoding="utf-8-sig")
        except UnicodeDecodeError:
            dados = pd.read_csv(caminho, sep=None, engine="python",
                                encoding="latin-1")
    dados.columns = [str(c).strip().lower() for c in dados.columns]
    em_falta = {"text", "sentiment"} - set(dados.columns)
    if em_falta:
        sys.exit(f"Faltam colunas: {em_falta}. Existem: {list(dados.columns)}")
    return dados


def explorar(dados):
    """Passo 1: resumo dos dados originais."""
    palavras = dados["text"].dropna().astype(str).str.split().str.len()
    linhas = [
        f"Dimensão: {dados.shape[0]} linhas x {dados.shape[1]} colunas",
        f"\nTipos:\n{dados.dtypes.to_string()}",
        f"\nValores em falta:\n{dados.isna().sum().to_string()}",
        f"\nLinhas totalmente repetidas: {dados.duplicated().sum()}",
        f"Textos repetidos: {dados['text'].dropna().duplicated().sum()}",
        "\nEtiquetas tal como vêm no ficheiro:\n"
        + dados["sentiment"].value_counts(dropna=False).to_string(),
        f"\nPalavras por texto:\n{palavras.describe().round(1).to_string()}",
    ]
    if "netloc" in dados:
        linhas.append("\n10 domínios mais frequentes:\n"
                      + dados["netloc"].value_counts().head(10).to_string())
    if "url" in dados:
        linhas.append(f"\nURLs repetidos: {dados['url'].dropna().duplicated().sum()}")
    (SAIDA / "exploracao.txt").write_text("\n".join(linhas), encoding="utf-8")


def limpar(dados):
    """Passo 2: etiquetas uniformes, sem vazios nem textos repetidos."""
    registo = [f"Linhas iniciais: {len(dados)}"]
    dados = dados.dropna(subset=["text", "sentiment"]).copy()
    dados["text"] = dados["text"].astype(str).str.strip()
    dados = dados[dados["text"] != ""]
    registo.append(f"Após remover texto/etiqueta em falta: {len(dados)}")

    original = dados["sentiment"].astype(str).str.strip().str.lower()
    dados["sentiment"] = original.map(ETIQUETAS)
    desconhecidas = original[dados["sentiment"].isna()].value_counts()
    if not desconhecidas.empty:
        registo.append(f"Etiquetas não reconhecidas:\n{desconhecidas.to_string()}")
    dados = dados.dropna(subset=["sentiment"])
    registo.append(f"Após validar etiquetas: {len(dados)}")

    # O mesmo texto com etiquetas diferentes é ambíguo: sai por completo.
    chave = dados["text"].str.lower().str.split().str.join(" ")
    ambiguo = dados.groupby(chave)["sentiment"].transform("nunique") > 1
    registo.append(f"Linhas com etiquetas contraditórias: {ambiguo.sum()}")
    dados = dados[~ambiguo]
    dados = dados[~chave[~ambiguo].duplicated()]
    registo.append(f"Após remover repetidos: {len(dados)}")
    (SAIDA / "limpeza.txt").write_text("\n".join(registo), encoding="utf-8")

    CLASSES[:] = sorted(dados["sentiment"].unique())
    contagem = dados["sentiment"].value_counts().reindex(CLASSES)
    ax = contagem.plot.bar(rot=0, title="Distribuição das classes (após limpeza)")
    ax.bar_label(ax.containers[0])
    plt.tight_layout()
    plt.savefig(SAIDA / "distribuicao_classes.png", dpi=150)
    plt.close()
    return dados.reset_index(drop=True)


def criar_preprocessador():
    """Passo 3: devolve a função que normaliza um texto em inglês."""
    for recurso in ("stopwords", "wordnet", "omw-1.4"):
        try:
            nltk.data.find(f"corpora/{recurso}.zip")
        except LookupError:
            nltk.download(recurso, quiet=True)
    vazias = set(stopwords.words("english")) - NEGACOES
    lematizador = WordNetLemmatizer()

    def preprocessar(texto):
        t = texto.lower()
        t = re.sub(r"https?://\S+|www\.\S+|<[^>]+>", " ", t)
        t = t.replace("’", "'")
        t = re.sub(r"\bcan't\b", "can not", t)
        t = re.sub(r"\bwon't\b", "will not", t)
        t = re.sub(r"n't\b", " not", t)
        t = t.replace("%", " percent ")
        t = re.sub(r"[$€£]", " currency ", t)
        t = re.sub(r"\d+([.,]\d+)*", " numtoken ", t)
        t = re.sub(r"[^a-z\s]", " ", t)
        return " ".join(lematizador.lemmatize(p) for p in t.split()
                        if p not in vazias and len(p) > 1)

    return preprocessar


def termos_frequentes(dados, n=10):
    """Exploração: % de textos de cada classe que contêm cada termo."""
    marcadores = {"numtoken", "percent", "currency"}
    tabelas = []
    fig, eixos = plt.subplots(1, len(CLASSES), figsize=(10, 4.5))
    for eixo, classe in zip(eixos, CLASSES):
        textos = dados.loc[dados["sentiment"] == classe, "texto_limpo"]
        conta = Counter()
        for texto in textos:
            conta.update(set(texto.split()) - marcadores)
        topo = pd.DataFrame(conta.most_common(n), columns=["termo", "textos"])
        topo["pct"] = (100 * topo["textos"] / len(textos)).round(1)
        tabelas.append(topo.assign(classe=classe))
        eixo.barh(topo["termo"][::-1], topo["pct"][::-1])
        eixo.set_title(f"{classe}: % de textos com o termo")
    plt.tight_layout()
    plt.savefig(SAIDA / "termos_frequentes.png", dpi=150)
    plt.close()
    pd.concat(tabelas).to_csv(SAIDA / "termos_frequentes.csv", index=False)


def definir_modelos():
    """Passos 5 e 6: TF-IDF + três classificadores e respetivas grelhas."""
    def cadeia(classificador):
        return Pipeline([
            ("tfidf", TfidfVectorizer(sublinear_tf=True, min_df=2)),
            ("clf", classificador),
        ])

    ngramas = {"tfidf__ngram_range": [(1, 1), (1, 2)]}
    pesos = [None, "balanced"]
    return {
        "Naive Bayes": (cadeia(MultinomialNB()),
                        {**ngramas, "clf__alpha": [0.1, 0.5, 1.0, 2.0, 5.0]}),
        "Regressão Logística": (
            cadeia(LogisticRegression(max_iter=3000)),
            {**ngramas, "clf__C": [0.5, 1, 5, 10], "clf__class_weight": pesos}),
        "SVM Linear": (
            cadeia(LinearSVC()),
            {**ngramas, "clf__C": [0.1, 0.5, 1, 2], "clf__class_weight": pesos}),
    }


def avaliar(nome, y_teste, previsto):
    """Passo 7: métricas no conjunto de teste e matriz de confusão."""
    relatorio = classification_report(y_teste, previsto, labels=CLASSES,
                                      digits=3, zero_division=0)
    ficheiro = nome.lower().replace(" ", "_")
    (SAIDA / f"relatorio_{ficheiro}.txt").write_text(relatorio, encoding="utf-8")
    ConfusionMatrixDisplay.from_predictions(y_teste, previsto, labels=CLASSES,
                                            cmap="Blues", colorbar=False)
    plt.title(nome)
    plt.tight_layout()
    plt.savefig(SAIDA / f"matriz_{ficheiro}.png", dpi=150)
    plt.close()
    opcoes = {"labels": CLASSES, "average": "macro", "zero_division": 0}
    return {
        "accuracy": accuracy_score(y_teste, previsto),
        "precisao_macro": precision_score(y_teste, previsto, **opcoes),
        "recall_macro": recall_score(y_teste, previsto, **opcoes),
        "f1_macro": f1_score(y_teste, previsto, **opcoes),
        "recall_negative": recall_score(y_teste, previsto, labels=["negative"],
                                        average="macro", zero_division=0),
    }


def sinalizar_risco(modelo, cv, x_treino, y_treino, x_teste, teste):
    """Passo 8: probabilidade de notícia negativa e escolha do limiar."""
    calibrado = CalibratedClassifierCV(modelo, cv=cv)

    # O limiar é estudado só no treino, para não "espreitar" o teste.
    prob = cross_val_predict(calibrado, x_treino, y_treino, cv=cv,
                             method="predict_proba")[:, 0]
    real = (y_treino == "negative").to_numpy()
    linhas = []
    for limiar in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7):
        alerta = prob >= limiar
        certos = (alerta & real).sum()
        linhas.append({
            "limiar": limiar,
            "alertas_pct": 100 * alerta.mean(),
            "precisao": certos / alerta.sum() if alerta.any() else np.nan,
            "recall": certos / real.sum(),
        })
    pd.DataFrame(linhas).round(3).to_csv(SAIDA / "limiares_risco.csv", index=False)

    calibrado.fit(x_treino, y_treino)
    colunas = [c for c in ("text", "netloc", "url", "sentiment") if c in teste]
    lista = teste[colunas].copy()
    lista["prob_negativa"] = calibrado.predict_proba(x_teste)[:, 0].round(3)
    lista.sort_values("prob_negativa", ascending=False).to_csv(
        SAIDA / "sinais_de_risco.csv", index=False, encoding="utf-8-sig")


def comparar_opcoes(dados, treino, cv):
    """Efeito de cada opção de preparação (validação cruzada no treino)."""
    preprocessar = criar_preprocessador()
    lematizador = WordNetLemmatizer()
    vazias = set(stopwords.words("english"))

    def simples(texto):
        return " ".join(re.findall(r"[a-z]{2,}", texto.lower()))

    variantes = {
        "Só minúsculas e letras": simples,
        "+ remoção de todas as stopwords": lambda t: " ".join(
            p for p in simples(t).split() if p not in vazias),
        "+ stopwords mantendo negações": lambda t: " ".join(
            p for p in simples(t).split() if p not in vazias - NEGACOES),
        "+ lematização": lambda t: " ".join(
            lematizador.lemmatize(p) for p in simples(t).split()
            if p not in vazias - NEGACOES),
        "Pipeline final": preprocessar,
    }
    linhas = []
    for nome, funcao in variantes.items():
        x = dados.loc[treino.index, "text"].map(funcao)
        for ngramas in ((1, 1), (1, 2)):
            modelo = Pipeline([
                ("tfidf", TfidfVectorizer(sublinear_tf=True, min_df=2,
                                          ngram_range=ngramas)),
                ("clf", LogisticRegression(C=5, max_iter=3000))])
            notas = cross_val_score(modelo, x, treino["sentiment"], cv=cv,
                                    scoring="f1_macro")
            linhas.append({"preparacao": nome, "ngramas": str(ngramas),
                           "cv_f1_macro": notas.mean(), "desvio": notas.std()})
    pd.DataFrame(linhas).round(4).to_csv(SAIDA / "comparacao_opcoes.csv",
                                         index=False, encoding="utf-8-sig")


def robustez_fontes(modelo, treino):
    """F1 quando os domínios avaliados não aparecem no treino."""
    if "netloc" not in treino or treino["netloc"].nunique() < 5:
        return
    notas = cross_val_score(modelo, treino["texto_limpo"], treino["sentiment"],
                            groups=treino["netloc"], cv=GroupKFold(5),
                            scoring="f1_macro")
    (SAIDA / "robustez_fontes.txt").write_text(
        f"F1 macro em domínios não vistos: {notas.mean():.4f} "
        f"(desvio {notas.std():.4f})\n", encoding="utf-8")


def mcnemar(y_teste, ajustados):
    """Compara os erros dos dois melhores modelos no mesmo conjunto de teste."""
    a, b = sorted(ajustados, key=lambda n: ajustados[n][0], reverse=True)[:2]
    certo_a = ajustados[a][1] == y_teste
    certo_b = ajustados[b][1] == y_teste
    so_a, so_b = (certo_a & ~certo_b).sum(), (~certo_a & certo_b).sum()
    p = binomtest(int(so_a), int(so_a + so_b)).pvalue if so_a + so_b else 1.0
    (SAIDA / "mcnemar.txt").write_text(
        f"Só {a} acerta: {so_a}\nSó {b} acerta: {so_b}\np-value: {p:.4f}\n",
        encoding="utf-8")


def termos_importantes(modelo_lr, x_treino, y_treino):
    """Termos que mais puxam para cada classe (interpretabilidade)."""
    modelo_lr.fit(x_treino, y_treino)
    termos = modelo_lr.named_steps["tfidf"].get_feature_names_out()
    clf = modelo_lr.named_steps["clf"]
    # Com duas classes há um só vetor: positivo puxa para classes_[1].
    coefs = clf.coef_ if len(clf.classes_) > 2 else [-clf.coef_[0], clf.coef_[0]]
    tabela = {classe: termos[np.argsort(pesos)[::-1][:20]]
              for classe, pesos in zip(clf.classes_, coefs)}
    pd.DataFrame(tabela).to_csv(SAIDA / "termos_por_classe.csv", index=False)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    SAIDA.mkdir(exist_ok=True)

    brutos = carregar(Path(sys.argv[1]))
    explorar(brutos)
    dados = limpar(brutos)
    dados["texto_limpo"] = dados["text"].map(criar_preprocessador())
    termos_frequentes(dados)

    # Passo 4: divisão 80/20 estratificada.
    treino, teste = train_test_split(dados, test_size=0.2, random_state=SEMENTE,
                                     stratify=dados["sentiment"])
    x_treino, y_treino = treino["texto_limpo"], treino["sentiment"]
    x_teste, y_teste = teste["texto_limpo"], teste["sentiment"]
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEMENTE)

    # Referência: prever sempre a classe mais frequente.
    referencia = DummyClassifier(strategy="most_frequent").fit(x_treino, y_treino)
    resumo = [{"modelo": "Referência (maioritária)",
               **avaliar("Referência", y_teste, referencia.predict(x_teste))}]

    ajustados = {}
    for nome, (cadeia, grelha) in definir_modelos().items():
        busca = GridSearchCV(cadeia, grelha, scoring="f1_macro", cv=cv, n_jobs=-1)
        busca.fit(x_treino, y_treino)
        ajustados[nome] = busca
        i = busca.best_index_
        auc = np.nan
        if len(CLASSES) == 2:
            notas = (busca.predict_proba(x_teste)[:, 1]
                     if hasattr(busca.best_estimator_, "predict_proba")
                     else busca.decision_function(x_teste))
            auc = roc_auc_score(y_teste, notas)
        resumo.append({
            "modelo": nome,
            "cv_f1_macro": busca.best_score_,
            "cv_desvio": busca.cv_results_["std_test_score"][i],
            **avaliar(nome, y_teste, busca.predict(x_teste)),
            "roc_auc": auc,
            "parametros": str(busca.best_params_),
        })

    tabela = pd.DataFrame(resumo).round(3)
    tabela.to_csv(SAIDA / "comparacao_modelos.csv", index=False,
                  encoding="utf-8-sig")
    print(tabela.to_string(index=False))

    # A escolha é feita pela validação cruzada; o teste serve para confirmar.
    melhor = max(ajustados, key=lambda n: ajustados[n].best_score_)
    print(f"\nMelhor modelo (F1 macro em validação cruzada): {melhor}")
    sinalizar_risco(ajustados[melhor].best_estimator_, cv, x_treino, y_treino,
                    x_teste, teste)
    termos_importantes(ajustados["Regressão Logística"].best_estimator_,
                       x_treino, y_treino)
    robustez_fontes(ajustados[melhor].best_estimator_, treino)
    mcnemar(y_teste, {n: (b.best_score_, b.predict(x_teste))
                      for n, b in ajustados.items()})
    comparar_opcoes(dados, treino, cv)

    erros = teste.assign(previsto=ajustados[melhor].predict(x_teste))
    erros = erros[erros["previsto"] != erros["sentiment"]]
    erros.to_csv(SAIDA / "erros_melhor_modelo.csv", index=False,
                 encoding="utf-8-sig")


if __name__ == "__main__":
    main()
