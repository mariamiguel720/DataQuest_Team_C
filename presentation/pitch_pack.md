# ArteDrink: pacote do pitch (8 minutos)

Slides: `presentation/ArteDrink_Pitch.pptx` (PDF para entregar: `ArteDrink_Pitch.pdf`). A versão do Gamma deixa de ser usada.

**[M]** = número que depende do modelo. Atualizar quando o Grupo 1 entregar a versão final.
**[G1]** = calculado fora da app. O Grupo 1 tem de validar antes da entrega.

## 1. Slides, visuais e tempos

| # | Título no slide | Visual | Quem | Tempo |
|---|---|---|---|---|
| 1 | Extend SLV free goods in the indirect channel | Número grande +183k | A | 0:35 |
| 2 | Sales totals say promotions work, but hide where they don't | 3 números | A | 0:35 |
| 3 | Same offer, but direct customers buy earlier, not more | Gráfico 95% vs 14% e tabela | A | 0:50 |
| 4 | We compare sales with what customers would have bought | 3 passos | B | 0:35 |
| 5 | Test 1: both SLV decisions hold under a different comparison | Tabela | B | 0:45 |
| 6 | Test 2: ML improves the baseline, not the lift forecast | 2 gráficos de erro | B | 0:50 |
| 7 | Live demo: one change of channel flips the decision | App ao vivo; screenshots 3 e 4 | A fala, B opera | 1:45 |
| 8 | Across the portfolio: keep 16, modify 5, stop 1 | Tabela de decisões | A | 0:40 |
| 9 | The SLV decision survives a lower margin, but not every doubt | 4 cartões | B | 0:40 |
| 10 | Extend it as a pilot, and measure it against a control group | 3 passos | B | 0:25 |
| | | | **Total** | **7:40** |

Sobram 20 segundos. A = tu, B = o teu colega (troquem se preferirem).

### Screenshots

Estão em `presentation/screenshots/`, em tema Light.

| Ficheiro | Uso |
|---|---|
| `4_performance_slv_direct_stop.jpg` | **Slide 7** |
| `3_performance_slv_indirect_keep.jpg` | Plano B da demo, "antes" |
| `1_summary_all.jpg`, `2_summary_slv_indirect_keep.jpg`, `5_summary_slv_direct_stop.jpg` | Plano B da demo, abertos noutra janela |

## 2. Speaker notes

**Slide 1 (A)**
> Good afternoon. Our recommendation is simple. Extend the SLV free goods offer in the indirect channel. We estimate it brought 183 thousand dirhams of net incremental revenue, with a range from 39 to 372 thousand. And stop the same offer in the direct channel. In the next minutes, we show you why one offer deserves two decisions.

**Slide 2 (A)**
> 72 percent of net revenue is sold under promotion. In total, promotions look good: about one million dirhams of net incremental revenue, for 190 thousand of promotion cost. We could measure this fairly on 1,476 of 3,577 promotion cycles, so it is not a company total. But the total hides something.

**Slide 3 (A)**
> Here is what we found. Same brand, same offer, two channels. Four weeks later, indirect customers still have 95 percent of the extra sales. Direct customers have 14 percent. Direct customers seem to buy earlier, not more. If you only look at the promotion week, both look like a success. One caution: the direct result comes from nine customers, so it is a signal, not proof.

**Slide 4 (B)**
> How do we know? We compare each customer with themselves. A machine learning model learns their normal purchases, using only purchases without a promotion. Then we compare that with what they really bought over four weeks, during and after the offer. Finally, we resample customers one thousand times to see how certain each decision is.

**Slide 5 (B)**
> Test one. Maybe season, or recent buying pace, explains the result. So we changed the comparison to a simple average for each customer. The lift changes a lot: indirect goes from 34 to 103 percent, direct from plus 4 to minus 56. But both decisions hold. Across all 22 decisions, 15 hold, 6 are uncertain and 1 reverses.

**Slide 6 (B)**
> Test two, and we want to be honest. For normal sales, machine learning beats a simple run-rate rule: an error of 374 dirhams against 500. For predicting the lift of one promotion, it does not beat the average. So we use machine learning to measure what happened. We use the simulator only to compare options, never to forecast one customer.

**Slide 7 (A fala, B opera):** ver o guião da demo.

**Slide 8 (A)**
> Across the portfolio: 16 promotions to keep, 5 to modify, 1 to stop. Look at the last column. SLV indirect pays back if the gross margin is above 13 percent. SLV direct needs 48. The four BRZ offers are close to the limit, so we suggest a higher minimum quantity or a smaller benefit.

**Slide 9 (B)**
> What could change our mind? At a 20 percent margin, seven promotions become stops, but SLV indirect stays a keep. If only half of the lift is real, it drops to modify. Half of the discount value has no promotion code, so it may be contractual. And this is association, not proof.

**Slide 10 (B)**
> That is why we propose a pilot. Extend the offer with a control group, pause it for direct customers, and confirm the real margin with Finance. Same offer, two decisions, and a way to prove them. Thank you.

## 3. Guião da demo (1:45)

**Antes do pitch**
1. Parar a app que está aberta e arrancar de novo: `streamlit run app/streamlit_app.py`
2. Theme: Light. Idioma: EN. Browser em ecrã inteiro.
3. Filtros: Brand = SLV, Channel = Indirect, Mechanic = Free goods, product. Margem a 30.
4. Ficar no separador Summary. Ter os screenshots abertos noutra janela.

| Tempo | Ação (B) | Fala (A) | O que aparece |
|---|---|---|---|
| 0:00–0:25 | Summary aberto | "I am the sales manager. I select SLV, indirect, free goods. The app says Scale: 183 thousand net incremental revenue, and the whole range is above zero." | +183.3k, +38.7k a +372.2k, 1 keep **[M]** |
| 0:25–0:45 | Margem de 30 para 20 | "We do not know the real margin. So I test a lower one. The decision is still Keep. The revenue does not change, because it does not depend on margin." | 1 keep **[M]** |
| 0:45–1:00 | Margem de volta a 30; abrir Promotion performance | "Here is why. A strong promotion week, and almost nothing lost afterwards." | +192.1k, -8,793, +183.3k **[M]** |
| 1:00–1:35 | Limpar Channel e escolher Direct | "Now I change one thing: the channel. The decision flips to Stop. The first week still looks good, but most of it disappears in weeks two to four." | 1 stop; +19.3k, -16.6k, +2,722 **[M]** |
| 1:35–1:45 | Parar | "Sales totals would never show this. The evidence changed, so the decision changed." | |

**Simulador: só se o júri pedir.** Usar SLV, Indirect, 9%, 4 semanas e 30% de margem, e comparar:
- Free goods, product: impacto +7,597 MAD, custo 4,030 MAD **[M]**
- % discount, product: impacto +4,955 MAD, custo 8,281 MAD **[M]**

> "We read this as a ranking of options, not as a forecast."

**Evitar**
- Simular SLV, Direct, Free goods. O simulador prevê +73% e contradiz o Stop.
- Abrir a tabela do Teste 1 com o filtro Mechanic ativo. A tabela desaparece; é preciso limpar esse filtro.

**Se a app falhar:** mostrar os screenshots 2, 3 e 4 com as mesmas falas.

## 4. As 8 perguntas mais difíceis

**1. Are you claiming this promotion is profitable?**
> No. The data has no costs or margins. Our main result is net incremental revenue. Keep, Modify and Stop use a 30 percent margin that we assumed. Without that assumption, we give the break-even: SLV indirect needs a margin above 13 percent.

**2. You stop a promotion because of nine customers?**
> It is our weakest sample, and we say so. Three things agree: sales fall in weeks two to four, the result is Stop with both baselines, and it stays Stop at a lower margin. The amount is small, so we suggest a pause and a check, not a permanent ban.

**3. Your model lost to a simple average. Why use machine learning?**
> We have two models. The one that estimates normal sales beats the simple rule, and our results depend on it. The one that predicts lift does not, so we do not use it for decisions about past promotions. It only compares options in the simulator.

**4. Your simulator says SLV direct pays back, but you say stop. Which one is right?**
> Trust the history. The simulator learns patterns from all promotions, so it misses what is specific to this small group. The app shows the observed lift, plus 4 percent, next to the prediction. We would add a clear warning when they disagree.

**5. Is the lift caused by the promotion, or do large orders trigger it?**
> We cannot fully separate them. Offers need a minimum quantity, so some large orders would have happened anyway. The true lift is probably lower. If only half is real, 8 of the 16 Keep decisions remain, and SLV indirect drops to Modify. That is why we propose a control group.

**6. Does your net incremental revenue remove cannibalization and free units?**
> It removes the drop after the promotion. We report sales of other brands separately: plus 1.6 percent in total, with a range that includes zero. But in SLV direct they fall by 23 percent, which supports the Stop. Free units are in the promotion cost, which we show next to the revenue, not inside it.

*[G1] Confirmar esta resposta. O briefing (p. 6) pede o NIR já sem canibalização e sem artigos grátis.*

**7. You say there is no dip, but only 47 percent of customers buy again at their normal level, against 68 without a promotion. Why?**
> Both are true. The total is stable because some customers buy much more afterwards, while many buy less. That is exactly why we do not decide on totals. We have not yet studied which customers are behind it.

**8. You measured 1,476 of 3,577 cycles. What about the rest?**
> For the others, the same customer and brand did not have enough purchases without a promotion to compare with. We need at least eight. We prefer to say "we do not know" than to guess. Customers who are always on promotion are therefore missing, and they may behave differently.

## 5. Divisão do trabalho

Para não chocarem: **tu ficas com o PowerPoint, o teu colega com a app e o dicionário.**

| Ordem | Tu: slides e história | O teu colega: app, demo e dicionário |
|---|---|---|
| 1 | Abrir o PowerPoint e ler os slides e as notas | Reiniciar a app e ensaiar a demo 3 vezes |
| 2 | Rever os 10 slides em ecrã inteiro | Rever o dicionário de KPIs (ver abaixo) |
| 3 | Decorar as falas A e treinar as perguntas 1, 2, 5 e 7 | Decorar as falas B e treinar as perguntas 3, 4, 6 e 8 |
| 4 | Atualizar os números **[M]** nos slides | Atualizar os números **[M]** na demo |
| 5 | Exportar o PDF e confirmar que tem 10 páginas | Atualizar os valores do dicionário marcados com "Yes" em *Depends on the model* |
| Juntos | 2 ensaios completos com cronómetro | |

**Dicionário de KPIs:** o rascunho completo está em `presentation/ArteDrink_KPI_dictionary.xlsx`. Falta rever os textos e confirmar a definição de NIR com o Grupo 1.

### Pedidos ao Grupo 1
1. **Definição de NIR.** Decidir se se descontam a canibalização e os artigos grátis, como pede o briefing.
2. **Margem de erro do Teste 2 [G1].** Estes intervalos não estão nos slides. Só os usem se os validarem: erro da baseline 8% a 43% menor; modelo de uplift entre -4 e +157 MAD face à regra. Foram calculados com 2,000 reamostragens por cliente.
3. **Regenerar `artifacts/`.** São anteriores à última alteração de `src/model.py`. Com novo treino, o total e as decisões mantêm-se, mas o erro da baseline passa de 374 vs 500 para 375 vs 501.
4. **Dados na entrega.** Retirar `data/processed_v2/` e os ficheiros `.pkl` com vendas linha a linha, e explicar como regenerar tudo a partir da pasta fornecida.
5. **README.** Corrigir 52% para 51%.

## 6. Números a atualizar com a versão final [M]

| Slide | Números |
|---|---|
| 1 | +183k; 39k a 372k |
| 2 | +1.00M; 0.68M a 1.40M; 190k; 1,476 de 3,577 |
| 3 | 95%, 14%; 192.1k, -8.8k, 183.3k; 19.3k, -16.6k, 2.7k; 22 e 9 clientes |
| 5 | +103%, +34%, -56%, +4%; 15 / 6 / 1 |
| 6 | 374, 500, 1,168, 1,096; 630 e 311 casos; intervalos **[G1]** |
| 8 | 16 / 5 / 1 e toda a tabela |
| 9 | 9 / 6 / 7; "Half the lift" |

Não dependem do modelo: 72% (slide 2) e 51% (slide 9).

As percentagens do slide 3 são contas simples com valores da app: 183.3 ÷ 192.1 = 95% e 2.7 ÷ 19.3 = 14%.
