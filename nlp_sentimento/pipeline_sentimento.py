"""Trabalho NLP - classificação do sentimento financeiro (Financial_News_alterado).

Uso:
    python pipeline_sentimento.py CAMINHO_DO_FICHEIRO [pasta_saida]

Aceita .csv ou .xlsx com as colunas: text, sentiment, netloc, url.
Gera na pasta de saída: figuras (.png), resultados (.csv/.txt) e a lista de
textos sinalizados como risco (alertas_risco.csv).
"""
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, classification_report,
                             f1_score, precision_score, recall_score)
from sklearn.model_selection import (GridSearchCV, StratifiedKFold, cross_val_predict,
                                     train_test_split)
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

SEED = 42
ENTRADA = Path(sys.argv[1])
SAIDA = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("resultados")
SAIDA.mkdir(parents=True, exist_ok=True)
log = open(SAIDA / "log_resultados.txt", "w", encoding="utf-8")


def p(*args):
    print(*args)
    print(*args, file=log)


# ---------------------------------------------------------------- 1. Carregar
df = pd.read_excel(ENTRADA) if ENTRADA.suffix.lower() in (".xlsx", ".xls") else pd.read_csv(ENTRADA, sep=None, engine="python")
p("== 1. EXPLORAÇÃO ==")
p("Dimensão:", df.shape)
p("Tipos:\n", df.dtypes)
p("Nulos por coluna:\n", df.isna().sum())
p("Duplicados (text):", df.duplicated("text").sum())

# --------------------------------------------------------------- 2. Qualidade
n0 = len(df)
df = df.dropna(subset=["text", "sentiment"]).drop_duplicates("text").reset_index(drop=True)
df["sentiment"] = df["sentiment"].astype(str).str.strip().str.lower()
p(f"Registos removidos (nulos/duplicados): {n0 - len(df)} -> {len(df)} restantes")

p("\nDistribuição da classe sentiment:\n", df["sentiment"].value_counts())
p(df["sentiment"].value_counts(normalize=True).round(3))
df["n_palavras"] = df["text"].str.split().str.len()
p("\nNº de palavras por classe:\n", df.groupby("sentiment")["n_palavras"].describe().round(1))
if "netloc" in df:
    p("\nTop 10 domínios:\n", df["netloc"].value_counts().head(10))

fig, ax = plt.subplots(1, 2, figsize=(11, 4))
df["sentiment"].value_counts().plot.bar(ax=ax[0], color="#4c72b0", title="Distribuição de sentiment")
for c, g in df.groupby("sentiment"):
    ax[1].hist(g["n_palavras"].clip(upper=df["n_palavras"].quantile(.99)), bins=30, alpha=.5, label=c)
ax[1].set_title("Nº de palavras por texto"); ax[1].legend()
plt.tight_layout(); plt.savefig(SAIDA / "01_exploracao.png", dpi=150); plt.close()

# Domínio como possível fonte de enviesamento: os domínios predizem a classe?
if "netloc" in df:
    from sklearn.dummy import DummyClassifier
    p("\nBaseline (classe maioritária): accuracy =", round(df["sentiment"].value_counts(normalize=True).max(), 4))
    tab = pd.crosstab(df["netloc"], df["sentiment"])
    tab["n"] = tab.sum(axis=1)
    top = tab.sort_values("n", ascending=False).head(10)
    p("Top domínios e distribuição por classe:\n", top)
    dom_only = Pipeline([("t", TfidfVectorizer(token_pattern=r"\S+")), ("c", LogisticRegression(max_iter=1000))])
    from sklearn.model_selection import cross_val_score
    acc_dom = cross_val_score(dom_only, df["netloc"], df["sentiment"],
                              cv=StratifiedKFold(5, shuffle=True, random_state=SEED), scoring="accuracy")
    p(f"Accuracy a prever o sentimento SÓ com o domínio (5-fold): {acc_dom.mean():.4f} ± {acc_dom.std(ddof=1):.4f}")

# ------------------------------------------------------------ 3. Pré-processar
STOP = set(ENGLISH_STOP_WORDS) - {"not", "no", "nor", "against", "down", "up", "over", "under"}


def limpar(t):
    t = t.lower()
    t = re.sub(r"https?://\S+|www\.\S+", " ", t)      # URLs
    t = re.sub(r"\d+([.,]\d+)?\s?%", " pct ", t)       # percentagens
    t = re.sub(r"[$€£]\s?\d[\d.,]*|\d[\d.,]*\s?(usd|eur|million|billion|bn|m)\b", " money ", t)
    t = re.sub(r"\d+", " num ", t)
    t = re.sub(r"[^a-z\s]", " ", t)
    return " ".join(w for w in t.split() if w not in STOP and len(w) > 1)


df["texto_limpo"] = df["text"].map(limpar)
p("\n== 2. PRÉ-PROCESSAMENTO == (minúsculas, remoção de URLs, normalização de %, valores e números,\n"
  "   remoção de pontuação e stopwords mantendo negações/direção: not, no, down, up...)")
p("Exemplo:\n  antes :", df["text"].iloc[0][:200], "\n  depois:", df["texto_limpo"].iloc[0][:200])

# Palavras mais características por classe (frequência simples)
from collections import Counter
for c, g in df.groupby("sentiment"):
    top = Counter(" ".join(g["texto_limpo"]).split()).most_common(12)
    p(f"Top termos [{c}]:", ", ".join(f"{w}({n})" for w, n in top))

# ------------------------------------------------------------------ 4. Split
X_tr, X_te, y_tr, y_te, i_tr, i_te = train_test_split(
    df["texto_limpo"], df["sentiment"], df.index, test_size=0.2,
    stratify=df["sentiment"], random_state=SEED)
p(f"\nTreino: {len(X_tr)}  Teste: {len(X_te)} (split estratificado 80/20, seed={SEED})")

# ----------------------------------------------------------------- 5. Modelos
tfidf = lambda: TfidfVectorizer(sublinear_tf=True, min_df=2)
modelos = {
    "Regressão Logística": (
        Pipeline([("tfidf", tfidf()), ("clf", LogisticRegression(max_iter=2000, class_weight="balanced"))]),
        {"tfidf__ngram_range": [(1, 1), (1, 2)], "clf__C": [0.5, 1, 5, 10]}),
    "SVM Linear": (
        Pipeline([("tfidf", tfidf()), ("clf", LinearSVC(class_weight="balanced", random_state=SEED))]),
        {"tfidf__ngram_range": [(1, 1), (1, 2)], "clf__C": [0.1, 0.5, 1, 2]}),
    "Random Forest": (
        Pipeline([("tfidf", tfidf()), ("clf", RandomForestClassifier(class_weight="balanced", random_state=SEED, n_jobs=-1))]),
        {"tfidf__ngram_range": [(1, 1), (1, 2)], "clf__n_estimators": [200, 400], "clf__min_samples_leaf": [1, 2]}),
}
cv = StratifiedKFold(5, shuffle=True, random_state=SEED)
p("\n== 3. MODELOS == (TF-IDF + classificador; GridSearchCV 5-fold, métrica F1-macro)")
resumo, melhores, previsoes = [], {}, {}
for nome, (pipe, grid) in modelos.items():
    gs = GridSearchCV(pipe, grid, cv=cv, scoring="f1_macro", n_jobs=-1).fit(X_tr, y_tr)
    pred = gs.predict(X_te)
    melhores[nome], previsoes[nome] = gs.best_estimator_, pred
    rep = classification_report(y_te, pred, output_dict=True, zero_division=0)
    resumo.append({"modelo": nome, "melhores_params": gs.best_params_, "F1_macro_CV": round(gs.best_score_, 4),
                   "accuracy_teste": round(accuracy_score(y_te, pred), 4),
                   "F1_macro_teste": round(f1_score(y_te, pred, average="macro"), 4),
                   "F1_ponderado_teste": round(f1_score(y_te, pred, average="weighted"), 4)})
    p(f"\n--- {nome} --- {gs.best_params_}")
    p(classification_report(y_te, pred, zero_division=0, digits=3))
res = pd.DataFrame(resumo).sort_values("F1_macro_teste", ascending=False)
res.to_csv(SAIDA / "comparacao_modelos.csv", index=False)
p("\n== COMPARAÇÃO ==\n", res.to_string(index=False))
melhor = res.iloc[0]["modelo"]
p("\nMelhor classificador (F1-macro no teste):", melhor)

fig, ax = plt.subplots(1, 3, figsize=(15, 4.5))
for a, nome in zip(ax, modelos):
    ConfusionMatrixDisplay.from_predictions(y_te, previsoes[nome], ax=a, cmap="Blues", colorbar=False)
    a.set_title(nome)
plt.tight_layout(); plt.savefig(SAIDA / "02_matrizes_confusao.png", dpi=150); plt.close()

# ------------------------------------- 5b. Nested cross-validation (estimativa final)
# 5 folds externos medem o desempenho; 3 folds internos escolhem os hiperparâmetros.
# Tudo (incl. TF-IDF) é ajustado só no treino de cada fold -> sem data leakage.
p("\n== 3b. NESTED CROSS-VALIDATION == (5 folds externos x 3 internos, todo o dataset)")
ext = StratifiedKFold(5, shuffle=True, random_state=SEED)
inte = StratifiedKFold(3, shuffle=True, random_state=SEED)
X_all, y_all = df["texto_limpo"], df["sentiment"]
classes = sorted(y_all.unique())
linhas, oof, medias = [], {}, {}
for nome, (pipe, grid) in modelos.items():
    met = {k: [] for k in ("accuracy", "precision_macro", "recall_macro", "f1_macro", "recall_negative")}
    pred_oof = pd.Series(index=y_all.index, dtype=object)
    hp = []
    for tr, va in ext.split(X_all, y_all):
        gs = GridSearchCV(pipe, grid, cv=inte, scoring="f1_macro", n_jobs=-1).fit(X_all.iloc[tr], y_all.iloc[tr])
        pr = gs.predict(X_all.iloc[va]); yv = y_all.iloc[va]
        pred_oof.iloc[va] = pr; hp.append(gs.best_params_)
        met["accuracy"].append(accuracy_score(yv, pr))
        met["precision_macro"].append(precision_score(yv, pr, average="macro", zero_division=0))
        met["recall_macro"].append(recall_score(yv, pr, average="macro", zero_division=0))
        met["f1_macro"].append(f1_score(yv, pr, average="macro"))
        met["recall_negative"].append(recall_score(yv, pr, labels=["negative"], average="macro", zero_division=0)
                                      if "negative" in classes else np.nan)
    oof[nome] = pred_oof
    medias[nome] = float(np.mean(met["f1_macro"]))
    linhas.append({"modelo": nome, **{f"{k}": f"{np.mean(v):.4f} ± {np.std(v, ddof=1):.4f}" for k, v in met.items()}})
    pd.DataFrame(hp).to_csv(SAIDA / f"hiperparametros_{nome.replace(' ', '_')}.csv", index=False)
nested = pd.DataFrame(linhas)
nested.to_csv(SAIDA / "nested_cv.csv", index=False)
p(nested.to_string(index=False))
from sklearn.metrics import confusion_matrix
for nome in modelos:
    p(f"\n[{nome}] matriz de confusão out-of-fold (linhas=real, colunas=previsto; {classes}):")
    p(confusion_matrix(y_all, oof[nome], labels=classes))
    p(classification_report(y_all, oof[nome], digits=3))
fig, ax = plt.subplots(1, 3, figsize=(15, 4.5))
for a, nome in zip(ax, modelos):
    ConfusionMatrixDisplay.from_predictions(y_all, oof[nome], labels=classes, ax=a, cmap="Blues", colorbar=False)
    a.set_title(f"{nome} (out-of-fold)")
plt.tight_layout(); plt.savefig(SAIDA / "03_matrizes_confusao_nested.png", dpi=150); plt.close()

# O melhor classificador é o de maior F1-macro médio na nested CV (estimativa mais fiável que um único split).
melhor = max(medias, key=medias.get)
p("\nMelhor classificador (F1-macro médio na nested CV):", melhor, f"({medias[melhor]:.4f})")

# ---------------------------------------------- 6. Termos mais influentes (LR)
lr = melhores["Regressão Logística"]
termos = np.array(lr.named_steps["tfidf"].get_feature_names_out())
coef = lr.named_steps["clf"].coef_
cls = list(lr.named_steps["clf"].classes_)
if coef.shape[0] == 1:                      # caso binário: 1 linha de coeficientes (classe cls[1])
    coef = np.vstack([-coef[0], coef[0]])
for k, c in enumerate(cls):
    idx = np.argsort(coef[k])[-10:][::-1]
    p(f"Termos mais associados a [{c}]:", ", ".join(termos[idx]))

# ------------------------------------------------- 7. Sinalização de risco
# Probabilidade de 'negative' no melhor modelo (SVM é calibrado para obter probabilidades).
best = melhores[melhor]
if not hasattr(best, "predict_proba"):
    best = Pipeline([("tfidf", best.named_steps["tfidf"]),
                     ("clf", CalibratedClassifierCV(best.named_steps["clf"], cv=5))])
    best.fit(X_tr, y_tr)
proba = best.predict_proba(X_te)
col_neg = list(best.classes_).index("negative") if "negative" in best.classes_ else 0
aval = df.loc[i_te].copy()
aval["p_negativo"] = proba[:, col_neg]
aval["previsto"] = best.predict(X_te)
LIMIAR = 0.5
aval["alerta_risco"] = aval["p_negativo"] >= LIMIAR
p(f"\n== 4. RISCO == limiar p(negative) >= {LIMIAR}")
neg = (y_te == "negative")
p(f"Alertas: {aval['alerta_risco'].sum()} / {len(aval)}; recall de negativos: "
  f"{(aval['alerta_risco'] & neg).sum() / max(neg.sum(), 1):.3f}; precisão: "
  f"{(aval['alerta_risco'] & neg).sum() / max(aval['alerta_risco'].sum(), 1):.3f}")
for lim in (0.3, 0.4, 0.5, 0.6, 0.7):
    a = aval["p_negativo"] >= lim
    p(f"  limiar {lim}: alertas={a.sum():4d}  recall_neg={(a & neg).sum() / max(neg.sum(), 1):.3f}  "
      f"precisão_neg={(a & neg).sum() / max(a.sum(), 1):.3f}")
if "netloc" in aval:
    dom = (aval.groupby("netloc").agg(n=("text", "size"), taxa_alerta=("alerta_risco", "mean"),
                                       p_neg_media=("p_negativo", "mean"))
           .query("n >= 5").sort_values("taxa_alerta", ascending=False).head(10).round(3))
    p("\nDomínios com maior taxa de alertas (n>=5):\n", dom)
cols = [c for c in ["text", "netloc", "url", "sentiment", "previsto", "p_negativo"] if c in aval]
aval[aval["alerta_risco"]].sort_values("p_negativo", ascending=False)[cols].to_csv(
    SAIDA / "alertas_risco.csv", index=False)
p("\nFicheiros gerados em:", SAIDA.resolve())
log.close()
