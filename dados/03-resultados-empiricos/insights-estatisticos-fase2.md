# Principais Insights Estatísticos — MADA Fase 2

**Data de geração:** 23/11/2026 15:46:06

## 1) Baseline entre anotadores
- **Cohen's Kappa inicial:** `0.7663`
- **IC 95% do Kappa (bootstrap):** `[0.7355, 0.7957]`
- **Concordância observada:** `0.8453` (84.53%)
- **Cramér's V:** `0.7677`

> Interpretação: há concordância inicial relativamente alta entre os grupos de anotadores.

## 2) Concordância entre modelos pareados
- **Média de κ_pred (4 classificadores):** `0.6296`
- **Melhor κ_pred:** `LR` com `0.6580`
- **Pior κ_pred:** `SVM` com `0.6107`

## 3) Amplificação de divergências (Δκ = κ_anot - κ_pred)
- **Δκ médio:** `+0.1367`
- **Maior amplificação:** `SVM` com `Δκ=+0.1557`
- **Menor amplificação:** `LR` com `Δκ=+0.1083`
- **Modelos com amplificação detectada:** `4/4`

### Severidade (Landis & Koch, 1977)
- **Nulo:** 4 modelo(s)
- **Restrito:** 0 modelo(s)
- **Amplo:** 0 modelo(s)
- **Acentuado:** 0 modelo(s)

## 4) Significância estatística (bootstrap de Δκ)
- **Modelos com Δκ estatisticamente significativo:** `4/4`
  - SVM: Δκ observado `+0.1557`, IC95% `[+0.1197, +0.1929]`, direção: **AMPLIFICA**
  - NB: Δκ observado `+0.1457`, IC95% `[+0.1094, +0.1833]`, direção: **AMPLIFICA**
  - RF: Δκ observado `+0.1373`, IC95% `[+0.1018, +0.1738]`, direção: **AMPLIFICA**
  - LR: Δκ observado `+0.1083`, IC95% `[+0.0718, +0.1467]`, direção: **AMPLIFICA**

## 5) Conclusão executiva
- **Amplificação pontual (Δκ > 0):** `4/4` classificadores.
- **Evidência de amplificação (IC95% inteiramente positivo):** `4` classificadores.
- As faixas de Landis e Koch descrevem deslocamento categórico, não determinam significância estatística.

---
Arquivo gerado automaticamente em: `dados\03-resultados-empiricos\insights-estatisticos-fase2.md`