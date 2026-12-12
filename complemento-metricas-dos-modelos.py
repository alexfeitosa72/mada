"""Complemento independente: somente leitura dos resultados certificados.

Execute com o Python do projeto. Não treina modelos nem altera as Fases 1–4.
"""
from pathlib import Path
import base64
import hashlib
import json
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy.stats import chi2_contingency
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, f1_score, cohen_kappa_score

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'dados/06-complemento-metricas-dos-modelos'
MODELOS = ['SVM', 'NB', 'RF', 'LR']
GRUPOS = ['masculino', 'feminino']
LABELS = [-1, 0, 1]
LIMIAR_LK = 0.60  # fronteira entre as faixas moderada e substancial de Landis e Koch


def analisar():
    OUT.mkdir(parents=True, exist_ok=True)
    paths = [ROOT / 'dados/03-resultados-empiricos/predicoes-completas.csv',
             ROOT / 'dados/03-resultados-empiricos/metricas-modelos-pareados.csv',
             ROOT / 'dados/02-logs-processados/mqd-1222-majoritarias.csv',
             ROOT / 'fase2-dados-empiricos.ipynb', ROOT / 'fase3-dados-sinteticos.ipynb',
             ROOT / 'dados/03-resultados-empiricos/metricas-folds-repeticoes.csv',
             ROOT / 'dados/03-resultados-empiricos/predicoes-repeticoes.csv']
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    pred = pd.read_csv(paths[0])
    folds_rep = pd.read_csv(paths[5])
    # predicoes-completas.csv é o primeiro sorteio de folds (semente 42)
    certificado = folds_rep[folds_rep.semente == 42].set_index(['modelo', 'fold'])
    corpus = pd.read_csv(paths[2], sep='\t')
    mapping = {'negativa': -1, 'neutra': 0, 'positiva': 1}
    assert len(corpus) == 1222
    assert set(pred.modelo) == set(MODELOS)
    assert not pred.duplicated(['modelo', 'frase_id']).any()
    folds = []
    classes = []
    pooled = []
    cruzadas = []
    fold_ref = pred[pred.modelo == 'SVM'].set_index('frase_id').fold.sort_index()
    for modelo in MODELOS:
        dados = pred[pred.modelo == modelo]
        assert set(dados.frase_id) == set(range(len(corpus)))
        assert set(dados.fold) == set(range(1, 6))
        pd.testing.assert_series_equal(dados.set_index('frase_id').fold.sort_index(), fold_ref)
        for grupo in GRUPOS:
            y = dados[f'real_{grupo}']
            yp = dados[f'pred_{grupo}']
            assert set(y) == set(LABELS) and set(yp) <= set(LABELS)
            esperado = corpus[f'classificacao_majoritaria_{grupo}'].map(mapping)
            np.testing.assert_array_equal(y, esperado.iloc[dados.frase_id])
            assert all(dados.frase.to_numpy() == corpus.frase.iloc[dados.frase_id].str[:100].to_numpy())
            pooled.append(dict(modelo=modelo, grupo=grupo, n=len(y),
                               acuracia=accuracy_score(y, yp),
                               f1_ponderado=f1_score(y, yp, average='weighted', zero_division=0),
                               f1_macro=f1_score(y, yp, average='macro', zero_division=0)))
            pr, re, f1, suporte = precision_recall_fscore_support(y, yp, labels=LABELS, zero_division=0)
            for j, label in enumerate(LABELS):
                classes.append(dict(modelo=modelo, grupo=grupo, classe=label,
                                    sentimento={-1:'negativa',0:'neutra',1:'positiva'}[label],
                                    precisao=pr[j], revocacao=re[j], f1=f1[j], suporte=int(suporte[j])))
            outro = GRUPOS[1 - GRUPOS.index(grupo)]
            cruzadas.append(dict(modelo=modelo, modelo_treinado_em=grupo, referencia=outro,
                                 acuracia=accuracy_score(dados[f'real_{outro}'], yp),
                                 f1_ponderado=f1_score(dados[f'real_{outro}'], yp, average='weighted', zero_division=0)))
            for fold, d in dados.groupby('fold'):
                teste = d[f'real_{grupo}']
                previsao = d[f'pred_{grupo}']
                treino = dados[dados.fold != fold][f'real_{grupo}']
                # Empates da moda: menor código, regra explícita e determinística.
                majoritaria = int(treino.mode().min())
                base = np.full(len(teste), majoritaria)
                c = certificado.loc[(modelo, fold)]
                assert c.n == len(d)
                np.testing.assert_allclose(accuracy_score(teste, previsao), c[f'acc_{grupo}'], rtol=0, atol=1e-12)
                np.testing.assert_allclose(f1_score(teste, previsao, average='weighted', zero_division=0),
                                           c[f'f1_{grupo}'], rtol=0, atol=1e-12)
                folds.append(dict(modelo=modelo, grupo=grupo, fold=fold, n=len(d),
                                  kappa_modelo_humano=cohen_kappa_score(teste, previsao),
                                  acuracia=accuracy_score(teste, previsao),
                                  f1_ponderado=f1_score(teste, previsao, average='weighted', zero_division=0),
                                  f1_macro=f1_score(teste, previsao, labels=LABELS, average='macro', zero_division=0),
                                  baseline_classe=majoritaria,
                                  baseline_acuracia=accuracy_score(teste, base),
                                  baseline_f1_ponderado=f1_score(teste, base, average='weighted', zero_division=0)))
    folds = pd.DataFrame(folds)
    resumo = folds.groupby(['modelo','grupo'], sort=False).agg(
        acuracia_media=('acuracia','mean'), acuracia_dp=('acuracia','std'),
        f1_ponderado_medio=('f1_ponderado','mean'), f1_ponderado_dp=('f1_ponderado','std'),
        f1_macro_medio=('f1_macro','mean'), f1_macro_dp=('f1_macro','std'),
        baseline_acuracia=('baseline_acuracia','mean'),
        baseline_f1_ponderado=('baseline_f1_ponderado','mean')).reset_index()
    resumo['ganho_acuracia_pp'] = 100*(resumo.acuracia_media-resumo.baseline_acuracia)
    # E3: κ entre os dois modelos do par, por fold, nos 10 sorteios
    kappa_folds = folds_rep[['semente', 'modelo', 'fold', 'n', 'kappa_inter_modelos',
                             'concordancia_inter_modelos']].copy()
    for (modelo, fold), d in pred.groupby(['modelo', 'fold']):
        np.testing.assert_allclose(cohen_kappa_score(d.pred_masculino, d.pred_feminino),
                                   certificado.loc[(modelo, fold), 'kappa_inter_modelos'], rtol=0, atol=1e-12)
    # E8: κ_pred de cada sorteio (média dos cinco folds) diante da fronteira de 0,60
    rep = pd.read_csv(paths[6])
    assert sorted(rep.semente.unique()) == list(range(42, 52))
    recalculado = (rep.groupby(['modelo', 'semente', 'fold'])
                   .apply(lambda d: cohen_kappa_score(d.pred_masculino, d.pred_feminino), include_groups=False)
                   .groupby(['modelo', 'semente']).mean())
    pareados = pd.read_csv(paths[1]).set_index('modelo')
    por_sorteio, limiar = [], []
    for modelo in MODELOS:
        d = folds_rep[folds_rep.modelo == modelo]
        assert (d.groupby('semente').size() == 5).all()
        k = d.groupby('semente')['kappa_inter_modelos'].mean()
        assert len(k) == 10
        np.testing.assert_allclose(k.to_numpy(), recalculado.loc[modelo].loc[k.index].to_numpy(), rtol=0, atol=1e-12)
        np.testing.assert_allclose(k.mean(), pareados.loc[modelo, 'kappa_mean'], rtol=0, atol=1e-12)
        abaixo = k[k < LIMIAR_LK]
        por_sorteio += [dict(modelo=modelo, semente=int(s), kappa_pred=v, abaixo_060=bool(v < LIMIAR_LK))
                        for s, v in k.items()]
        limiar.append(dict(modelo=modelo, kappa_pred_medio=k.mean(), distancia_060=k.mean() - LIMIAR_LK,
                           kappa_pred_min=k.min(), kappa_pred_max=k.max(), n_sorteios=len(k),
                           n_sorteios_abaixo_060=len(abaixo),
                           sementes_abaixo_060=' '.join(str(int(s)) for s in abaixo.index)))
    # Matrizes de contingência entre predições e V de Cramér nos 10 sorteios.
    # A matriz é a contagem média por célula (N = 1.222); χ² e V são calculados em
    # cada sorteio e resumidos. Agrupar os sorteios multiplicaria o N por 10.
    cont_sorteio, cramer = [], []
    medias = {}
    for modelo in MODELOS:
        matrizes = []
        for semente, d in rep[rep.modelo == modelo].groupby('semente'):
            m = pd.crosstab(d.pred_masculino, d.pred_feminino).reindex(index=LABELS, columns=LABELS, fill_value=0)
            assert m.to_numpy().sum() == len(corpus), (modelo, semente)
            if semente == 42:
                p42 = pred[pred.modelo == modelo]
                m42 = pd.crosstab(p42.pred_masculino, p42.pred_feminino).reindex(index=LABELS, columns=LABELS, fill_value=0)
                assert m.equals(m42), modelo
            chi2, p, gl, _ = chi2_contingency(m)
            n = int(m.to_numpy().sum())
            cramer.append(dict(modelo=modelo, semente=int(semente), n=n, chi2=chi2, gl=int(gl), p_valor=p,
                               cramers_v=np.sqrt(chi2 / (n * (min(m.shape) - 1)))))
            cont_sorteio += [dict(modelo=modelo, semente=int(semente), pred_masculino=a, pred_feminino=b,
                                  contagem=int(m.loc[a, b])) for a in LABELS for b in LABELS]
            matrizes.append(m.to_numpy())
        assert len(matrizes) == 10
        medias[modelo] = np.mean(matrizes, axis=0)
    cont_sorteio = pd.DataFrame(cont_sorteio)
    cont_media = (cont_sorteio.groupby(['modelo', 'pred_masculino', 'pred_feminino'], sort=False)['contagem']
                  .agg(contagem_media='mean', contagem_min='min', contagem_max='max').reset_index())
    cramer = pd.DataFrame(cramer)
    cramer_resumo = []
    for modelo in MODELOS:
        c = cramer[cramer.modelo == modelo]
        c42 = c[c.semente == 42].iloc[0]
        cramer_resumo.append(dict(modelo=modelo, cramers_v_medio=c.cramers_v.mean(), cramers_v_min=c.cramers_v.min(),
                                  cramers_v_max=c.cramers_v.max(), cramers_v_dp=c.cramers_v.std(),
                                  chi2_medio=c.chi2.mean(), p_valor_max=c.p_valor.max(),
                                  cramers_v_semente42=c42.cramers_v, chi2_semente42=c42.chi2))
    # Modelo contra humano por gênero e por fold nos 10 sorteios, com a mesma lógica da semente 42
    metricas_folds = ['kappa_modelo_humano', 'acuracia', 'f1_ponderado', 'f1_macro',
                      'baseline_acuracia', 'baseline_f1_ponderado']
    ref42 = folds.set_index(['modelo', 'grupo', 'fold'])
    folds_rep10 = []
    for (semente, modelo), dados in rep.groupby(['semente', 'modelo']):
        certificado_s = folds_rep[folds_rep.semente == semente].set_index(['modelo', 'fold'])
        for grupo in GRUPOS:
            for fold, d in dados.groupby('fold'):
                teste, previsao = d[f'real_{grupo}'], d[f'pred_{grupo}']
                treino = dados[dados.fold != fold][f'real_{grupo}']
                majoritaria = int(treino.mode().min())
                base = np.full(len(teste), majoritaria)
                linha = dict(semente=int(semente), modelo=modelo, grupo=grupo, fold=int(fold), n=len(d),
                             kappa_modelo_humano=cohen_kappa_score(teste, previsao),
                             acuracia=accuracy_score(teste, previsao),
                             f1_ponderado=f1_score(teste, previsao, average='weighted', zero_division=0),
                             f1_macro=f1_score(teste, previsao, labels=LABELS, average='macro', zero_division=0),
                             baseline_classe=majoritaria,
                             baseline_acuracia=accuracy_score(teste, base),
                             baseline_f1_ponderado=f1_score(teste, base, average='weighted', zero_division=0))
                c = certificado_s.loc[(modelo, fold)]
                np.testing.assert_allclose(linha['acuracia'], c[f'acc_{grupo}'], rtol=0, atol=1e-12)
                np.testing.assert_allclose(linha['f1_ponderado'], c[f'f1_{grupo}'], rtol=0, atol=1e-12)
                if semente == 42:
                    o = ref42.loc[(modelo, grupo, fold)]
                    for k in metricas_folds:
                        np.testing.assert_allclose(linha[k], o[k], rtol=0, atol=1e-12)
                folds_rep10.append(linha)
    folds_rep10 = pd.DataFrame(folds_rep10)
    assert len(folds_rep10) == 10 * len(MODELOS) * len(GRUPOS) * 5
    por_sorteio_g = folds_rep10.groupby(['modelo', 'grupo', 'semente'])[metricas_folds].mean().sort_index()
    resumo_rep = []
    for modelo in MODELOS:
        for grupo in GRUPOS:
            s = por_sorteio_g.loc[(modelo, grupo)]
            linha = dict(modelo=modelo, grupo=grupo, n_sorteios=len(s))
            for k in metricas_folds:
                linha.update({f'{k}_media': s[k].mean(), f'{k}_dp_sorteios': s[k].std(),
                              f'{k}_min': s[k].min(), f'{k}_max': s[k].max()})
            linha['ganho_acuracia_pp'] = 100 * (linha['acuracia_media'] - linha['baseline_acuracia_media'])
            resumo_rep.append(linha)
    tabelas = {'resumo-fidelidade-fonte':resumo, 'metricas-por-fold':folds,
               'kappa-entre-modelos-por-fold':kappa_folds,
               'kappa-pred-por-sorteio':pd.DataFrame(por_sorteio),
               'kappa-pred-limiar-060':pd.DataFrame(limiar),
               'predicoes-contingencia-por-sorteio':cont_sorteio,
               'predicoes-contingencia-media':cont_media,
               'predicoes-cramer-por-sorteio':cramer,
               'predicoes-cramer-resumo':pd.DataFrame(cramer_resumo),
               'metricas-por-fold-repeticoes':folds_rep10,
               'resumo-fidelidade-fonte-repeticoes':pd.DataFrame(resumo_rep),
               'metricas-oof-reunidas':pd.DataFrame(pooled),
               'metricas-por-classe':pd.DataFrame(classes),
               'referencia-cruzada-exploratoria':pd.DataFrame(cruzadas)}
    for nome, tabela in tabelas.items():
        tabela.to_csv(OUT / f'{nome}.csv', index=False, encoding='utf-8-sig')
    plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
    figuras = []
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.5))
    x = np.arange(4)
    for ax, metrica, dp, titulo in zip(axes, ['acuracia_media','f1_ponderado_medio'],
            ['acuracia_dp','f1_ponderado_dp'], ['Acurácia','F1 ponderado']):
        for j, (grupo, cor) in enumerate(zip(GRUPOS,['#0c4a6e','#0284c7'])):
            r = resumo[resumo.grupo == grupo].set_index('modelo').loc[MODELOS]
            barras = ax.bar(x+(j-.5)*.36, r[metrica]*100, .36, yerr=r[dp]*100,
                           capsize=4, label=grupo.capitalize(), color=cor)
            ax.bar_label(barras, labels=[f'{v:.1f}' for v in r[metrica]*100], padding=17, fontsize=10)
        ax.set(xticks=x, xticklabels=MODELOS, ylim=(0,100), ylabel='Percentual (%)', title=titulo)
        ax.grid(axis='y',alpha=.18)
    axes[0].legend(loc='upper right')
    fig.suptitle('Aderência às referências de cada grupo — MQD-1222', fontsize=16)
    fig.text(.5,.015,'Média de 5 folds; barras de erro = desvio-padrão amostral, não IC. Referência: rótulos majoritários de cada grupo.', ha='center',fontsize=10)
    fig.tight_layout(rect=(0,.06,1,.93))
    figuras.append(('acuracia-f1-fontes',fig))
    fig, axes = plt.subplots(1,2,figsize=(13.5,5.5),sharey=True)
    for ax, grupo in zip(axes,GRUPOS):
        r=resumo[resumo.grupo == grupo].set_index('modelo').loc[MODELOS]
        ax.bar(x-.18,r.acuracia_media*100,.36,label='Modelo',color='#0c4a6e')
        ax.bar(x+.18,r.baseline_acuracia*100,.36,label='Classe majoritária do treino',color='#94a3b8')
        ax.set(xticks=x,xticklabels=MODELOS,ylim=(0,100),title=f'Referência: grupo {grupo}',ylabel='Acurácia (%)')
        ax.legend(fontsize=9)
        ax.grid(axis='y',alpha=.18)
    fig.suptitle('Contexto de desempenho: baseline sem informação textual',fontsize=16)
    fig.text(.5,.015,'Mesmos folds; baseline definido somente pelos rótulos do treino. Comparação descritiva, sem teste de superioridade.',ha='center',fontsize=10)
    fig.tight_layout(rect=(0,.06,1,.93))
    figuras.append(('baseline-acuracia',fig))
    fig, axes = plt.subplots(2, 2, figsize=(8, 8))
    cmap = sns.light_palette('#0c4a6e', as_cmap=True)
    for ax, modelo in zip(axes.flatten(), MODELOS):
        rotulos = np.vectorize(lambda v: f'{v:.1f}'.replace('.', ','))(medias[modelo])
        sns.heatmap(medias[modelo], annot=rotulos, fmt='', cmap=cmap, cbar=False,
                    xticklabels=['Neg', 'Neu', 'Pos'], yticklabels=['Neg', 'Neu', 'Pos'],
                    annot_kws={'fontsize': 11}, linewidths=.5, linecolor='white', ax=ax)
        kp = pareados.loc[modelo, 'kappa_mean']
        ax.set_title(f'{modelo}: ' + r'$\kappa_{\mathrm{pred}}$' + f' = {kp:.4f}'.replace('.', ','),
                     fontsize=11, color='#0c4a6e')
        ax.set_xlabel(r'Modelo feminino (treinado em $\mathbf{y}_B$)', fontsize=10)
        ax.set_ylabel(r'Modelo masculino (treinado em $\mathbf{y}_A$)', fontsize=10)
    fig.suptitle('Matrizes de contingência entre predições pareadas\n(contagem média por célula nos 10 sorteios de folds)',
                 fontsize=13, color='#0c4a6e')
    fig.tight_layout()
    figuras.append(('matrizes-predicoes-media', fig))
    for nome, fig in figuras:
        fig.savefig(OUT / f'{nome}.png',dpi=200)
        fig.savefig(OUT / f'{nome}.svg')
        plt.close(fig)
    import sklearn
    manifest = {'python':sys.version,'pandas':pd.__version__,'numpy':np.__version__,
                'sklearn':sklearn.__version__,'matplotlib':matplotlib.__version__,
                'entradas_sha256':hashes,
                'validacoes':'Cobertura 1222/modelo; IDs únicos; folds pareados; rótulos e texto alinhados ao corpus; acurácia, F1 e κ entre modelos de cada fold da semente 42 reproduzidos a 1e-12 contra metricas-folds-repeticoes.csv; κ_pred de cada um dos 10 sorteios recalculado de predicoes-repeticoes.csv e conferido a 1e-12 contra metricas-folds-repeticoes.csv, com a média igual a kappa_mean de metricas-modelos-pareados.csv; matrizes de contingência entre predições somando 1222 em cada sorteio, com a da semente 42 idêntica à de predicoes-completas.csv; modelo contra humano por fold nos 10 sorteios com acurácia e F1 ponderado conferidos a 1e-12 contra metricas-folds-repeticoes.csv e a semente 42 idêntica a metricas-por-fold.csv.',
                'sintetico':'Acurácia/F1 não recuperáveis dos resumos salvos; nenhum treinamento executado.'}
    (OUT/'verificacao.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf8')
    return tabelas


def notebook(tabelas):
    cells=[]
    def md(s):
        cells.append(dict(cell_type='markdown',metadata={},source=s.splitlines(keepends=True)))
    def code(s, outputs=None):
        cells.append(dict(cell_type='code',metadata={},source=s.splitlines(keepends=True),
                          execution_count=sum(c['cell_type']=='code' for c in cells)+1,outputs=outputs or []))
    def table(nome):
        d=tabelas[nome]
        code(f"display(tabelas[{nome!r}])",[dict(output_type='display_data',metadata={},
             data={'text/html':[d.to_html(index=False,float_format=lambda x:f'{x:.6f}')],
                   'text/plain':[d.to_string(index=False)]})])
    def pic(nome):
        code(f"display(Image(filename=str(mod.OUT / '{nome}.png')))",
             [dict(output_type='display_data',metadata={},data={'image/png':base64.b64encode((OUT/f'{nome}.png').read_bytes()).decode()})])
    md('''# Complemento para qualificação: acurácia e F1 na MADA

**Conclusão:** acurácia e F1 exigem rótulos de referência. Não exigem que esses rótulos sejam uma verdade objetiva incontestável. Aqui, os consensos majoritários de cada grupo são **referências operacionais distintas**. As métricas abaixo medem aderência à fonte anotativa correspondente; não validam o sentimento verdadeiro nem demonstram qual grupo está correto.

Complemento independente, produzido a partir das predições out-of-fold já salvas, sem novos treinamentos ou alteração dos resultados certificados. As tabelas por modelo e grupo usam o primeiro sorteio de folds (semente 42), o mesmo de `predicoes-completas.csv`; o κ entre modelos por fold traz os dez sorteios. As tabelas e figuras estão incorporadas neste notebook e podem ser consultadas sem executar as células.
''')
    md('''## O que a metodologia propõe

1. A Fase 1 consolida anotações por grupo e obtém o MQD-1222.
2. A Fase 2 treina dois modelos de cada algoritmo, cada um com os rótulos de um grupo, nos mesmos cinco folds (estratificação masculina), em dez sorteios de folds (sementes 42 a 51). O TF-IDF é ajustado apenas no treino.
3. A medida principal compara a concordância anotativa à preditiva: **Δκ = κ_anotativo − κ_preditivo**, com κ_preditivo igual à média dos κ por fold em cada sorteio e, depois, à média dos dez sorteios. Δκ positivo indica redução da concordância segundo esse protocolo, sem estabelecer uma verdade externa.
4. Acurácia e F1 ponderado já são calculados na célula 19 (índice começando em zero) da Fase 2, em relação à própria fonte, e exportados por fold em `metricas-folds-repeticoes.csv`.

**Distinção para a banca:** concordância entre os dois modelos não é acurácia de classificação. As matrizes entre predições da Fase 2 são tabelas de contingência; as métricas de classificação comparam cada predição ao respectivo rótulo anotativo de teste.
''')
    code("from pathlib import Path\nimport importlib.util\nfrom IPython.display import display, Image\nraiz = Path.cwd()\nif not (raiz / 'complemento-metricas-dos-modelos.py').exists():\n    raise FileNotFoundError('Execute este notebook na raiz do repositório mada.')\nspec = importlib.util.spec_from_file_location('complemento', raiz / 'complemento-metricas-dos-modelos.py')\nmod = importlib.util.module_from_spec(spec)\nspec.loader.exec_module(mod)\ntabelas = mod.analisar()\nprint('Métricas reconstruídas e verificadas; nenhum treinamento executado.')",
         [dict(output_type='stream',name='stdout',text=['Métricas reconstruídas e verificadas; nenhum treinamento executado.\n'])])
    md('''## Tabela principal — média dos cinco folds

Valores entre 0 e 1. **F1 ponderado** é a média dos F1 por classe ponderada pelo suporte no teste, conforme a implementação original; F1 macro atribui o mesmo peso às três classes. DP é desvio-padrão amostral entre folds (ddof=1), não intervalo de confiança. `ganho_acuracia_pp` é a diferença descritiva para o baseline em pontos percentuais.

A acurácia e o F1 ponderado de cada fold foram reconstruídos e comparados a `metricas-folds-repeticoes.csv` (semente 42) com tolerância absoluta de 1e-12. O DP de F1, o F1 macro e o κ entre modelo e referência humana são acréscimos deste complemento.
''')
    table('resumo-fidelidade-fonte')
    pic('acuracia-f1-fontes')
    md('''## Baseline e limites da interpretação

O baseline sempre prediz a classe majoritária **do treino de cada fold e grupo**, sem acessar os rótulos de teste. Empates são resolvidos pelo menor código de classe. A comparação com o baseline, em acurácia e em F1 ponderado, está na coluna `ganho_acuracia_pp` e nas colunas `baseline_*` da tabela principal. As duas métricas avaliam aspectos distintos da distribuição dos erros e podem levar a conclusões diferentes. São comparações descritivas; não há teste de superioridade neste complemento.

Uma acurácia próxima de 1/3, isoladamente, não permite concluir desempenho equivalente ao acaso: a distribuição de classes e a regra do baseline precisam ser consideradas. Tampouco a redução de κ prova que os modelos aprenderam diferenças substantivas de perspectiva; erros, instabilidade e distribuições marginais também podem afetar a concordância. As métricas de aderência complementam Δκ e recomendam cautela na interpretação substantiva.
''')
    pic('baseline-acuracia')
    md('''## Diagnóstico por classe e por fold

Mapeamento confirmado no código: −1 = negativa; 0 = neutra; 1 = positiva. As métricas por classe abaixo usam as 1.222 predições out-of-fold reunidas por modelo. São um estimador diferente da média de métricas por fold, sobretudo para F1. Não substituir uma agregação pela outra nos slides sem identificar a mudança.
''')
    table('metricas-por-classe')
    table('metricas-por-fold')
    md('''## κ entre os modelos do par, por fold

κ de Cohen entre o modelo treinado com os rótulos masculinos e o treinado com os femininos, em cada fold dos dez sorteios. O κ_pred de um sorteio é a média dos seus cinco folds.
''')
    table('kappa-entre-modelos-por-fold')
    md('''### κ_pred de cada sorteio e a fronteira de 0,60

O κ_pred de cada sorteio é a média dos cinco κ por fold da tabela acima, recalculada a partir de `predicoes-repeticoes.csv` e conferida contra `metricas-folds-repeticoes.csv`; a média dos dez sorteios reproduz `kappa_mean` de `metricas-modelos-pareados.csv`. A segunda tabela conta, por classificador, os sorteios com κ_pred abaixo de 0,60, a fronteira entre as faixas moderada e substancial de Landis e Koch, e dá a distância do κ_pred médio a ela. A contagem é um recurso de leitura do deslocamento entre categorias, não um teste.
''')
    table('kappa-pred-por-sorteio')
    table('kappa-pred-limiar-060')
    md('''## Matrizes de contingência entre predições e V de Cramér nos dez sorteios

Para cada classificador e sorteio, a matriz 3 × 3 cruza a predição do modelo masculino (linhas) com a do feminino (colunas) nas 1.222 frases. A figura mostra a contagem média por célula nos dez sorteios, que mantém N = 1.222. O χ² de independência e o V de Cramér são calculados em cada sorteio, com a mesma fórmula da Fase 2, e resumidos pela média, pela faixa e pelo desvio; os sorteios não são agrupados, porque isso contaria cada frase dez vezes e multiplicaria o N do χ² por dez. A matriz da semente 42 é a mesma de `predicoes-completas.csv` e da figura `matrizes-confusao-modelos.png` da Fase 2; o V e o χ² dela ficam no resumo como referência à qualificação.
''')
    pic('matrizes-predicoes-media')
    table('predicoes-cramer-resumo')
    table('predicoes-cramer-por-sorteio')
    table('predicoes-contingencia-media')
    md('''## Modelo contra humano nos dez sorteios

As métricas por fold das seções anteriores usam a semente 42 e ficam como referência à qualificação. Aqui, a mesma conta é feita nos dez sorteios de folds (sementes 42 a 51): para cada sorteio, modelo, grupo e fold, o κ entre o modelo e os rótulos do próprio grupo, a acurácia, o F1 ponderado, o F1 macro e o baseline da classe majoritária do treino do fold. A acurácia e o F1 ponderado são conferidos contra `metricas-folds-repeticoes.csv` em todos os sorteios, e as linhas da semente 42 reproduzem `metricas-por-fold.csv`. O resumo dá, por modelo e grupo, a média dos dez sorteios (cada um a média dos seus cinco folds), o desvio entre sorteios e a faixa.
''')
    table('resumo-fidelidade-fonte-repeticoes')
    table('metricas-por-fold-repeticoes')
    table('metricas-oof-reunidas')
    md('''## Referência cruzada — análise exploratória

Modelo treinado no grupo masculino avaliado contra a referência feminina e vice-versa, sobre os mesmos itens out-of-fold. Esta tabela mede aderência à outra fonte, não corrige o resultado oficial e não transforma nenhum grupo em árbitro. Valores agregados nas predições reunidas; não são médias dos folds.
''')
    table('referencia-cruzada-exploratoria')
    md('''## Fase sintética: o que é e o que não é recuperável

Existem referências sintéticas geradas (`rotulo_masculino` e `rotulo_feminino`), portanto seria possível calcular acurácia/F1 **contra essas referências** durante a avaliação. Entretanto, a função `treinar_e_comparar` da Fase 3 usa as predições transitoriamente e não exporta acurácia/F1 nem predições individuais. Os CSV consolidados de κ, χ² e V de Cramér não determinam essas métricas. **Não disponível não significa zero.**

Este complemento não inventa valores sintéticos nem refaz os treinamentos. Para obtê-los, seria necessário executar avaliação adicional isolada, preservando parâmetros e verificando κ contra os resultados certificados. Os textos sintéticos são tokens aleatórios gerados sem vínculo semântico com os rótulos: acurácia/F1 nesse experimento seriam um diagnóstico do controle sintético, não evidência de competência em sentimento.

## Conteúdo sugerido para os slides de reserva

**Slide 1 — O que conta como referência?** “A MADA não pressupõe um ground truth único. Acurácia e F1 são reportados relativamente aos consensos majoritários de cada grupo; Δκ mede a mudança de concordância entre fontes e modelos.”

**Slide 2 — Aderência às fontes.** Usar a tabela principal e `acuracia-f1-fontes.png`; identificar média de cinco folds, F1 ponderado e DP. Não chamar a concordância entre predições de acurácia.

**Slide 3 — Contexto e limites.** Usar `baseline-acuracia.png` e a comparação com a classe majoritária do treino, em acurácia e em F1 ponderado, conforme a tabela principal.

**Slide 4 — Controle sintético.** “Há rótulos sintéticos de referência; acurácia/F1 não foram exportados no experimento certificado e não são recuperáveis de κ. O controle não representa compreensão semântica.”

## Rastreabilidade e definições

Entradas: `predicoes-completas.csv`, `predicoes-repeticoes.csv`, `metricas-folds-repeticoes.csv`, `metricas-modelos-pareados.csv` e corpus `mqd-1222-majoritarias.csv`. Verificadas cobertura, unicidade, pareamento dos folds, alinhamento de rótulos/textos e reprodução dos valores certificados. Hashes SHA-256 e versões estão em `dados/06-complemento-metricas-dos-modelos/verificacao.json`.

Definições: [acurácia — scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.accuracy_score.html) e [F1 — scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.f1_score.html). Ambos exigem `y_true`; a interpretação da referência depende do desenho do estudo.
''')
    doc=dict(nbformat=4,nbformat_minor=5,metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':sys.version.split()[0]}},cells=cells)
    for i,c in enumerate(cells):
        c['id']=f'complemento-{i:02d}'
    (ROOT/'complemento-metricas-dos-modelos.ipynb').write_text(json.dumps(doc,ensure_ascii=False,indent=1),encoding='utf8')


if __name__ == '__main__':
    tabelas = analisar()
    notebook(tabelas)
    print(tabelas['resumo-fidelidade-fonte'].to_string(index=False))
    print('Complemento gerado; resultados certificados preservados.')
