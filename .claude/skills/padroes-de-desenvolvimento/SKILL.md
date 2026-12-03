---
name: padroes-de-desenvolvimento
description: Use sempre que for escrever, revisar ou refatorar código em qualquer linguagem, seja backend (APIs, serviços, scripts, algoritmos) ou frontend (interfaces, componentes, telas), ou quando o usuário colar um enunciado de desafio de programação (LeetCode, HackerRank ou similar) para resolver.
---

# Padrões de desenvolvimento

## Princípio central

O código deve ser lido como um texto, não decifrado. Quem abre uma função precisa
entender o que ela faz apenas lendo os nomes que ela chama, sem precisar simular
mentalmente a lógica. Toda regra abaixo serve a esse objetivo: legibilidade e
facilidade de manutenção.

Seguir a letra da regra é seguir o espírito dela. Não existe "esta função é simples
demais para ser dividida".

As regras gerais valem para qualquer código, em qualquer linguagem. No fim do
arquivo há uma seção só para backend (API, serviço, acesso a dados, script,
algoritmo, desafio de programação) e outra só para frontend (interface,
componente, tela, estilo, interação com o usuário). Aplique a seção do tipo de
código que está escrevendo, ou as duas se o trabalho envolve os dois lados. Elas
complementam as regras gerais e nunca as substituem.

## Regras gerais

### 1. Uma função, uma responsabilidade

Cada função faz exatamente uma coisa. Se para descrever o que ela faz for preciso
usar "e", "depois" ou "também", ela faz mais de uma coisa e deve ser dividida.

**Por quê:** uma função com uma só responsabilidade tem um só motivo para mudar,
pode ser entendida isoladamente e pode ser reaproveitada.

### 2. O nome revela a intenção

O nome de uma função diz *o que* ela faz, em termos do problema, nunca *como* faz.
Lendo apenas o nome, deve ser possível prever o que ela retorna ou altera. Nomes
de variáveis seguem a mesma ideia: dizem o que o valor representa.

O nome é completo: diz o que o valor mede e a que se refere, sem depender do
código ao redor para ser entendido. Um nome que responde só parte da pergunta
(maior o quê? posição de quê? tamanho de quê?) obriga o leitor a procurar o
restante no contexto.

Os nomes usam linguagem comum, compreensível para quem não conhece o problema nem
o algoritmo. Termos técnicos ou jargões da área obrigam o leitor a ter um
conhecimento prévio; prefira descrever o que o valor é com palavras do dia a dia.

Conceitos relacionados compartilham o mesmo vocabulário, para que a relação entre
eles fique visível no próprio nome. Se um valor e a posição dele aparecem no
código, os dois nomes partem da mesma palavra, e não de sinônimos diferentes. Um
mesmo conceito tem sempre o mesmo nome em todo o código.

Quando um passo produz um efeito essencial para o resultado (inverter, ordenar,
descartar, repetir, acumular), esse efeito aparece no nome. O leitor não deve
precisar simular o código para descobri-lo. Um nome que descreve só o mecanismo
usado esconde o efeito; o nome deve dizer o que muda no resultado.

**Como reconhecer a violação:** se o código precisa de um comentário para ser
entendido, falta uma função ou um nome melhor. Nomes genéricos (que serviriam para
qualquer problema), abreviações e letras soltas também são violação. Também é
violação quando o leitor precisa conhecer um termo técnico para entender o nome,
ou quando dois nomes ligados usam palavras diferentes e o leitor precisa descobrir
sozinho a relação entre eles.

### 3. A função principal é um roteiro

A função de entrada (a que resolve o problema, atende a requisição ou monta a
tela) apenas encadeia passos. Cada linha dela é a chamada de uma função cujo nome
descreve aquele passo. Lida de cima para baixo, ela conta a história completa da
solução, como um índice.

Ela não contém laços, condicionais, cálculos ou manipulação direta de dados: tudo
isso mora nas funções que ela chama.

O mesmo vale para qualquer função que coordena passos. O nome dela resume o
resultado de todos os passos juntos, e não o de apenas um. Se não existe um nome
que cubra todos os passos sem usar "e", a função está agrupando responsabilidades
diferentes e deve ser dividida.

### 4. Cada linha, uma responsabilidade

Não existe um número fixo de linhas por função. A unidade de medida é o passo:
cada linha executa um único passo do raciocínio. Quando um passo começa a se
estender por mais de uma linha, ou fica difícil de ler numa linha só, ele vira uma
função com nome autoexplicativo, e o lugar onde ele estava passa a ter apenas uma
linha chamando essa função.

O objetivo é o menor número de linhas possível com a maior clareza possível. As
duas coisas andam juntas: extrair funções deixa cada função mais curta, e cada
linha mais fácil de entender.

**Uma linha é uma ideia.** Não compacte várias operações numa linha só para parecer
curto: ternários encadeados, condições compostas longas, cadeias extensas de
chamadas ou várias atribuições juntas contam como várias ideias e devem ser
extraídas.

### 5. Estruturas de controle moram na sua própria função

Cada condicional e cada repetição é uma responsabilidade por si só: uma decisão ou
uma repetição. Por isso cada uma fica isolada numa função dedicada, cujo nome
explica *o que* aquela decisão ou repetição significa no problema.

A estrutura pode existir dentro dessa função dedicada; o que não pode é aparecer
misturada com outros passos. O corpo da estrutura também segue a regra 4: se tiver
mais que uma ação simples, a ação vira outra função.

Condições também são nomeadas: uma expressão booleana que não seja óbvia vira uma
função que pergunta algo em linguagem do problema.

### 6. Operações declarativas no lugar de laços

Sempre que a linguagem oferecer operações declarativas sobre coleções (filtrar,
transformar, somar, agrupar, encontrar), use-as em vez de laços. Uma operação
declarativa diz *o que* se quer da coleção, enquanto um laço obriga o leitor a
acompanhar *como* isso é feito.

Cada operação recebe uma função nomeada, passada por referência. Funções anônimas
com lógica no corpo não são usadas: a lógica vira uma função com nome próprio, e a
operação apenas a referencia. Assim a cadeia de operações se lê como uma frase.

Quando a função precisa de algum dado do contexto e a referência direta não é
possível, a função anônima se limita a uma única chamada dessa função, sem nenhuma
outra lógica.

Laços tradicionais ficam reservados para quando uma operação declarativa deixaria
o código menos claro (por exemplo, estado que muda a cada passo ou interrupção
antecipada). Nesse caso, vale a regra 5.

### 7. Poucos argumentos

Uma função recebe no máximo 2 argumentos. Cada argumento é algo que o leitor
precisa guardar na cabeça para entender a chamada, e listas longas escondem a
intenção da função.

Quando os argumentos passam do limite, há dois caminhos, conforme o caso:

- **Os mesmos dados se repetem em várias funções:** eles representam um conceito
  do problema que ainda não tem nome. Esse conceito vira uma estrutura concreta
  (a que a linguagem oferecer para agrupar dados e comportamento), imutável e
  nomeada com termos do problema, que guarda esses dados. As funções que dependem
  deles passam a pertencer a essa estrutura e recebem apenas o que varia de uma
  chamada para outra. A função de entrada cria a estrutura e delega a ela.
- **Os dados não se repetem:** a função recebe o valor de que precisa já
  calculado, e não os dados necessários para calculá-lo. O passo anterior faz o
  cálculo e entrega o resultado pronto.

Uma estrutura criada para representar um conceito do problema entrega a resposta
completa. Quem a usa apenas pede o resultado: não conduz os passos internos dela
(percorrer, preparar, chamar etapas numa certa ordem) nem repete os dados que ela
já guarda. Se usar a estrutura corretamente exige saber como ela funciona por
dentro, esse conhecimento vazou e deve voltar para dentro dela.

Imutabilidade é o padrão, mas não está acima da clareza. Quando o problema exige
um estado que muda a cada passo, esse estado pode viver numa estrutura mutável,
desde que fique escondido dentro dela: quem usa só pede o resultado, e ela é
criada e usada apenas dentro da operação que o resolve. Não troque um raciocínio
direto por um truque menos intuitivo só para evitar estado mutável.

Não agrupe argumentos numa estrutura que só carrega dados para que as funções a
abram depois: isso encurta a assinatura, mas não dá nome ao conceito.

### 8. Idioma dos nomes

Nomes de funções, variáveis, classes e componentes criados por você ficam em
**português**. Nomes impostos de fora (pelo enunciado, pela plataforma, pelo
framework ou pela biblioteca padrão da linguagem) permanecem como estão.

## Sinais de alerta — pare e refatore

- A função de entrada tem um laço, uma condicional ou um cálculo visível.
- O nome de uma função que coordena passos descreve só um deles.
- A solução ficou mais difícil de entender para evitar estado mutável.
- Um passo se estende por várias linhas "porque é só um detalhe".
- Uma linha faz várias coisas para parecer curta.
- Um laço faz o que uma operação declarativa sobre a coleção faria.
- Uma operação sobre coleção recebe uma função anônima com lógica em vez de uma
  função nomeada.
- Uma função recebe mais de 2 argumentos.
- Os mesmos argumentos aparecem em várias assinaturas.
- Quem usa uma estrutura precisa conduzir os passos dela ou entregar de novo dados
  que ela já guarda.
- Um nome precisa de comentário para ser entendido.
- O nome descreve o mecanismo em vez da intenção.
- Um nome usa jargão que só quem conhece o algoritmo entende.
- Um nome deixa em aberto a que se refere ("maior o quê?").
- Conceitos ligados recebem palavras diferentes sem relação visível.
- Para entender o que um passo faz com o resultado, é preciso simulá-lo de cabeça.
- O pensamento "dividir isto seria exagero" apareceu.

Todos significam a mesma coisa: extraia funções até a regra ser cumprida.

## Backend

Regras que só fazem sentido em código de backend. Ainda não há nenhuma: elas
serão registradas aqui conforme os treinos revelarem princípios deste lado.

## Frontend

Regras que só fazem sentido em código de frontend, independente do framework
usado. Ainda não há nenhuma: elas serão registradas aqui conforme os treinos
revelarem princípios deste lado.

## Revisão antes de entregar

Escrever o código não é o fim do trabalho. Antes de entregá-lo:

1. Passe por cada função, uma de cada vez, e confira-a contra todos os sinais de
   alerta e as regras da seção de backend ou de frontend que se aplica.
2. Para cada função que coordena passos, leia só o nome dela e pergunte se ele
   resume todos os passos juntos.
3. Para cada nome, pergunte se alguém que não conhece o problema entenderia o que
   ele representa e o efeito que ele produz.
4. Corrija tudo o que encontrar e revise de novo, até uma passada completa não
   encontrar nada.

Entregar código que viola uma regra conhecida é pior do que demorar mais para
entregá-lo.

## Ciclo de refinamento

Esta skill evolui com os treinos do usuário. Quando o usuário questionar ou corrigir
algo no código:

1. Debata a correção com o usuário até haver acordo sobre o princípio por trás dela.
2. Decida onde o princípio mora: se vale para qualquer código, nas regras gerais;
   se só faz sentido no backend ou só no frontend, na seção daquele lado.
3. Só depois do acordo, registre o princípio na seção que lhe corresponde. Se ele
   altera uma regra existente, reescreva a regra em vez de acrescentar outra que a
   contradiga. Nunca repita na seção de backend ou de frontend o que já está nas regras gerais.
4. Registre sempre o **conceito**: o princípio, o motivo e como reconhecer a
   violação. Nunca registre exemplos de código, pois exemplos fazem a IA copiar a
   forma em vez de entender a ideia.
5. Não registre preferências que valem para um problema só.
6. Confirme ao usuário, em uma linha, o que mudou e em qual seção.
