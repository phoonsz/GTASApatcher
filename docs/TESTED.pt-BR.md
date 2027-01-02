# O que foi testado e o que não foi

[English](TESTED.md)

Escrito a partir dos próprios patches. "Funciona" e "Aprovado" querem dizer que uma pessoa viu no jogo. "Em fase de teste" quer dizer que roda, ou que só foi conferido por cálculo, e que ninguém confirmou o resultado. A maioria dos testes foi no RPCS3, não num PS3 de verdade.

## Defeitos conhecidos com muitos patches juntos

- No RPCS3 o jogo pode ficar lento com muitos patches ligados: o emulador roda o código dos patches no modo lento dele. Um PS3 de verdade não tem esse modo, mas a velocidade dele com todos os patches não foi medida.
- O patch da imagem 16:9 só tem números para 16:9. Numa TV 4:3 a câmera fica aberta demais a pé e nos veículos, e os objetos aparecem longe demais.
- Primeira cutscene com todos os patches do PS2: um V escuro no farol do carro de polícia e um contorno claro fino em volta, coqueiros um pouco alaranjados demais, um coqueiro a mais, e um semáforo sem a lâmpada acesa.
- "Resolução do PS2" ainda não foi publicada: precisa de uma versão nova do programa.

## Patches

| Patch | Versão | Estado | Testes e defeitos conhecidos |
|---|---|---|---|
| Dificuldade das missões do PS2 | 1.0.0 | Em fase de teste | Testado: o jogo começa e a primeira cutscene roda com ele, no RPCS3.<br>Não testado: as missões mudadas: ninguém jogou elas ainda.<br>Não testado: esta versão num PS3 de verdade.<br>Defeito conhecido: nem toda missão está como no PS2 ainda (por exemplo Just Business, Interdiction, Freefall, Blood Ring).<br>Mais difícil que no PS3: menos tempo, menos vida, menos ajudas.<br>A 8-Track com 12 carros pode pesar um pouco no console.<br>Precisa da pasta do jogo de PS2 em Pastas do jogo. |
| Trainer | 1.1.1 | Em fase de teste | O phoonsz usou até a 1.0.0 no jogo. Não testado: abrir com L3 + R3, a invencibilidade nova da 1.1.1 e o menu num PS3 de verdade. O 2k testa.<br>Missões iniciadas pelo menu contam na sua história, em qualquer ordem: use um save separado.<br>Os textos do menu são em inglês em todas as línguas.<br>Troféus podem vir antes do que você gostaria. |
| Medalhas, cartas e fliperamas do PS2 | 1.3.0 | Em fase de teste | Testado: roda no RPCS3, no jogo de teste do phoonsz. Se ficou como no PS2 ainda não foi confirmado.<br>Não testado: esta versão num PS3 de verdade.<br>Não inclui os ícones nem o aro do radar: para eles, escolha "Ícones do radar do PS2".<br>Precisa da pasta do jogo de PS2 e do GTASAtool 1.4.3 ou mais novo em Pastas do jogo. |
| Dados de jogo do PS2 | 1.0.1 | Em fase de teste | Em verificação: os arquivos são lidos certo, mas o phoonsz ainda não confirmou no jogo que cada valor se comporta como no PS2.<br>Precisa da pasta do jogo de PS2 nas Configurações. |
| Personagens das cutscenes e CJ do PS2 | 1.1.0 | Em fase de teste | Testado: roda no RPCS3, no jogo de teste do phoonsz. Se ficou como no PS2 ainda não foi confirmado.<br>Não testado: esta versão num PS3 de verdade.<br>Defeito conhecido: o carro de polícia da primeira cutscene ainda está um pouco diferente: um V escuro no farol e um contorno claro fino em volta.<br>Menos detalhe que os modelos e roupas do PS3: é assim que o PS2 é.<br>Precisa da pasta do jogo de PS2 e do GTASAtool 1.4.3 ou mais novo em Pastas do jogo. |
| Mapa do PS2 | 1.5.0 | Em fase de teste | Testado: a 1.2.0 no RPCS3 (confirmada), a 1.4.0 roda nele. Cada modelo comparado com os arquivos do PS2: mesmas formas, cores e ordem de desenho.<br>Não testado: a 1.5.0 no jogo, e esta versão num PS3 de verdade.<br>Defeito conhecido: placas vermelhas e pretas ficam brancas, e o texto de muitas placas fica pequeno, sem o patch Cor e linhas dos textos das placas.<br>Defeito conhecido: na primeira cutscene os coqueiros são um pouco mais alaranjados que no PS2, aparece um coqueiro a mais, e a lâmpada do semáforo não acende.<br>Superfícies distantes cintilam um pouco quando a câmera se move, como no PS2.<br>Precisa da pasta do jogo de PS2 e do GTASAtool 1.4.3 ou mais novo em Pastas do jogo.<br>Água, neon e letreiros que rolam só se mexem com o patch Animações UV em prédios.<br>Não pode ser usado com Texturas com o mesmo nome ou Mapa aprimorado: eles mudam os mesmos arquivos.<br>A montagem demora vários minutos, e o jogo carrega devagar no console. |
| Mapa aprimorado | 1.8.0 | Em fase de teste | Testado: o phoonsz jogou a 1.7.1 no RPCS3 e aprovou.<br>Não testado: o que a 1.8.0 mudou (Pleasure Domes, avião de carga, uma chapa de metal, vidro dos chuveiros). O 2k testa.<br>Não testado: num PS3 de verdade.<br>Precisa da pasta do jogo de PS2. O jogo de PC é opcional, mas as texturas mais limpas e as posições certas vêm dele.<br>Não pode ser usado com o Mapa do PS2: aquele troca o mapa inteiro. |
| Pulo e escalada do PS2 (sem escalada automática) | 1.2.0 | Funciona | Testado só no RPCS3, não em um console. |
| Névoa colorida do PS2 nas luzes | 1.0.0 | Funciona | Testado só no RPCS3, não em um console. |
| Execução silenciosa em pé, como no PS2 | 1.0.0 | Funciona | Testado só no RPCS3, não em um console. |
| Nuvens baixas firmes no céu | 1.0.1 | Funciona | No PS2 essas nuvens seguem o jogador. |
| Zoom do PS2 ao travar a mira | 1.0.0 | Funciona | Testado só no RPCS3, não em um console.<br>O zoom precisa dos patches Widescreen e Mira do PS2; sem eles muda só o movimento da câmera. |
| Vida do PS2 | 1.0.0 | Funciona | Um save feito sem este patch pode começar com mais vida do que o PS2 permite; a sobra some conforme o CJ leva dano. |
| Correr com arma de duas mãos (Liberty City Stories) | 1.0.0 | Funciona | O San Andreas do PS2 não faz isso.<br>Precisa da pasta do seu próprio Liberty City Stories (PS2).<br>Copie juntos para o console o EBOOT.BIN, mods/anim/ped.ifp e mods/texdb/gta3.img: só com o EBOOT.BIN o jogo trava. |
| Cenas do PS2 de volta nas missões | 1.0.0 | Funciona | Não testado: num PS3 de verdade.<br>Nem toda missão mudada foi jogada até o fim.<br>As três cenas que os criadores desligaram também não aparecem no jogo do PS2.<br>Life's a Beach pede 4000 pontos, como no PS2: mais difícil que os 2500 do PS3. |
| Dois jogadores: escolher a skin, Rampage sozinho | 1.1.0 | Funciona | O PS2 não tem: Rampage para um jogador, escolha do personagem nele, saída com o Select.<br>O EBOOT.BIN e a pasta mods andam juntos: copie os dois para o console.<br>Os textos novos estão só em inglês. |
| Falas cortadas: missões, encontros, telefone | 1.0.0 | Funciona | O jogo do PS2 também não toca estas falas.<br>Não testado: num PS3 de verdade.<br>Nem toda fala foi ouvida no jogo ainda.<br>Vozes e textos em inglês.<br>Os três telefonemas precisam do patch dos menus de loja do PS2. |
| Ícones do radar do PS2 | 1.1.0 | Funciona | Testado só no RPCS3, não em um console.<br>Os ícones (16x16) e o aro (32x32) são imagens pequenas e ficam quadriculados ou borrados: é assim que o PS2 tem.<br>Precisa da pasta do jogo de PS2 e do GTASAtool 1.4.3 ou mais novo em Pastas do jogo. |
| Início do PS2: vídeos e último save | 1.3.0 | Funciona | Saves feitos em um slot antes deste patch não são conhecidos como o último: a primeira abertura carrega o autosave. |
| Hélices borradas do PS2 | 1.1.0 | Funciona | No PS3 o modelo do Stuntplane não tem a textura borrada na hélice, então ele pode ficar diferente do PS2.<br>Testado só no RPCS3, não em um PS3. |
| Nuvens do Vice City | 1.7.1 | Funciona | O San Andreas do PS2 não faz isso.<br>Sem nuvens grandes na neblina e na tempestade de areia.<br>A luz avermelhada das nuvens precisa da pasta do seu próprio Vice City (PS2). |
| Radar nítido em alta velocidade | 1.0.1 | Funciona | Testado só no RPCS3, não em um console. |
| Correr com o taco | 1.0.0 | Funciona | O San Andreas do PS2 não faz isso.<br>Testado só no RPCS3, não em um console. |
| Pirâmide sem piscar | 1.0.0 | Funciona | Testado só no RPCS3, não em um console.<br>Outros lugares que piscam de longe não mudam. |
| Rifle com mira no ombro | 1.0.0 | Funciona | Testado só no RPCS3, não em um console. |
| Andar mirando com a sniper | 1.0.0 | Funciona | O San Andreas do PS2 não faz isso.<br>Testado só no RPCS3, não em um console. |
| Mais objetos do mapa prontos | 1.0.0 | Funciona | Usa um pouco mais de memória.<br>Testado só no RPCS3, não em um console. |
| Sem objetos surgindo no voo | 1.2.0 | Funciona | Diferente do PS2, de propósito.<br>A 1.1.0 foi testada no RPCS3 e num PS3 de verdade; a 1.2.0, só no RPCS3.<br>Do alto há mais coisa para desenhar que antes; os quadros por segundo num PS3 de verdade não foram medidos. |
| Árvores vistas de longe | 1.14.0 | Funciona | Diferente do PS2, de propósito.<br>Vistas bem de cima, as árvores distantes parecem planas.<br>A 1.0.0 foi testada num PS3 de verdade; a 1.14.0, só no RPCS3.<br>Mais árvores são desenhadas inteiras, e à noite, do alto, mais mapa: os quadros por segundo num PS3 de verdade não foram medidos.<br>Precisa das pastas dos seus próprios jogos de PS2 e de PS3.<br>Quando o jogo fica lento, algumas coisas distantes somem aos poucos para ele ficar mais leve. |
| Mira na missão Catalyst | 1.0.0 | Funciona | Testado só no RPCS3, não em um console.<br>Só a Catalyst: nas outras missões a mira vem da arma, e nada muda nelas. |
| Nuvens do PS2 vistas de cima | 1.0.0 | Funciona | Há mais para desenhar quando você voa no meio das nuvens.<br>Testado só no RPCS3, não em um console. |
| Neblina do PS2 por distância | 1.0.0 | Funciona | Nos lados da tela dá para ver um pouco mais longe dentro da névoa do que antes.<br>Testado só no RPCS3, não em um console. |
| Emendas do mapa fechadas | 1.0.0 | Funciona | Diferente do PS2, que tem as mesmas frestas.<br>Cerca de 2 % das emendas continuam abertas: nelas a aba apareceria.<br>Os modelos do mapa ficam 5 % maiores (o gta3.img cresce 14 MB); os quadros por segundo num PS3 de verdade não foram medidos.<br>Os modelos do mapa do PS2 ficam como estão.<br>Põe uma cópia do gta3.img (300 MB) em mods.<br>Testado só no RPCS3, não em um console. |
| Luzes da cidade de longe | 1.1.3 | Aprovado | O San Andreas do PS2 não faz isso.<br>Uma luz pode aparecer através de um morro ou prédio longe demais para ser desenhado.<br>Precisa da pasta do seu próprio jogo de PS2. |
| Pasta de mods | 1.0.0 | Aprovado | Uma pasta mods grande deixa o carregamento mais lento.<br>Os arquivos são substituídos por inteiro; adicionar um modelo num .img também exige refazer o MINFO.BIN. |
| Lista de modelos da pasta mods (MINFO) | 1.0.0 | Aprovado | Precisa do GTASAtool (escolhido em Pastas do jogo) e da pasta do jogo. |
| Controles: Definitive e Classic | 3.6.0 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: esta versão num PS3 de verdade.<br>Defeito conhecido: o Definitive difere da Definitive Edition em três pontos: trocar de alvo e o zoom da sniper ficam em L1/R1 (lá: nos analógicos), o holofote do helicóptero em L3 (lá: direcional para cima).<br>Defeito conhecido: Classic: o ímã fica no direcional Esquerda/Direita; o minigame de dança sai com Select.<br>Sem roda de armas, roda de rádio nem zoom do radar: este jogo não tem. L1/R1 passam pelas armas, direcional Direita vai para a próxima estação. |
| Movimento do PS2: analógicos, nado, bicicleta | 2.1.0 | Aprovado | Testado: no RPCS3, com a correção da BMX.<br>Não testado: esta versão num PS3 de verdade.<br>Defeito conhecido: não inclui a inclinação da câmera do PS2 com o analógico esquerdo todo empurrado no carro. |
| Aviões do PS2 no céu | 1.0.0 | Aprovado | Testado só no RPCS3, não em um console. |
| Mira do PS2: trava, tamanhos, zoom | 1.3.0 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: num PS3 de verdade. |
| Tiros na mira | 1.0.0 | Aprovado | - |
| Widescreen e céu do PS2 | 1.1.0 | Aprovado | Testado só no RPCS3, não em um PS3.<br>A mira e a primeira pessoa mostram uma visão mais fechada que antes, como no PCSX2.<br>Feito para TVs 16:9. |
| Câmera de aviões e Hydra | 1.9.0 | Aprovado | O rádio do Hydra vai para Esquerda/Direita.<br>Ainda não confirmado num console. |
| Câmera cinematográfica do PS2 | 1.1.0 | Aprovado | Testado só no RPCS3, não em um console.<br>Em russo e japonês a ajuda na tela continua a do jogo, que fala do botão de câmera. |
| Direção do PS2: marchas e barcos | 1.2.0 | Aprovado | Testado só no RPCS3, não em um console. |
| Skin do jogador | 1.1.0 | Aprovado | Com uma skin escolhida, as roupas e mudanças de corpo do CJ não aparecem. |
| Animações do paraquedas do PS2 | 1.2.0 | Aprovado | Testado só no RPCS3, não em um console.<br>Precisa do seu jogo de PS2 e põe uma cópia do gta3.img (270 MB) em mods. |
| Esforço da academia do PS2 | 1.0.0 | Aprovado | Precisa do seu jogo de PS2.<br>Não testado em um console. |
| CJ afogado mantém a pose | 1.0.0 | Aprovado | O jogo do PS2 não faz isso; deixe desligado para ter o jogo exatamente como era. |
| Som do PS2 | 1.3.0 | Aprovado | A 1.1.0 rodou em um PS3, com estouros e picotes; a correção (1.2.1) foi conferida por cálculo, ainda não ouvida em um PS3.<br>Os arquivos de som originais são mono: para o estéreo ligue também os patches Arquivos de som do PS2 e Músicas do rádio do PS2.<br>A 1.3.0 foi testada só no RPCS3. |
| Arquivos de som do PS2 | 1.0.0 | Aprovado | Testado só no RPCS3, não em um console.<br>Precisa da pasta do seu jogo de PS2 e de 4 GB livres; põe 2,9 GB em mods.<br>As estações de rádio não entram: continuam com o som mono desta versão.<br>O Windows edição N precisa do Media Feature Pack da Microsoft (codificador de MP3). |
| Músicas do rádio do PS2 | 1.2.0 | Aprovado | Testado só no RPCS3, não em um console.<br>Precisa da pasta do seu jogo de PS2: sem ela, o rádio fica como nesta versão, mudo no lugar das músicas perdidas.<br>Ocupa cerca de 2 GB a mais na pasta do jogo, e 4 GB livres enquanto é feito. |
| Tela de carregamento do PS2 | 1.6.2 | Aprovado | O PS2 sempre leva 38 segundos e mostra seis imagens.<br>As imagens novas e a duração nova ainda não foram vistas em um PS3 de verdade. |
| HUD do PS2 | 1.1.5 | Aprovado | - |
| Menus do PS2 nas lojas | 1.0.0 | Aprovado | Precisa do seu jogo de PS2 (scripts e figuras saem dele).<br>A missão de lowrider do Cesar continua com o script do PS3. A sinuca não aceita um segundo controle: os scripts do PS3 só leem o primeiro.<br>A escola de voo pede os tempos do PS2, que são mais difíceis.<br>Não testado em um console. |
| Menu de pausa do PS2 | 1.5.2 | Aprovado | Não dá para copiar as fotos da galeria para um PC; sem ajuste da posição da imagem e sem Dolby: a versão de PS3 não tem isso.<br>O menu e a galeria de fotos (1.4.1) rodaram em um PS3; o novo lugar das fotos (1.4.2), só no RPCS3; salvar e carregar sem as janelas do console ainda não foi confirmado nele. Faça uma cópia dos seus saves antes.<br>Enquanto houver fotos, um jogo sem este patch (ou com o 1.4.1) não consegue ler os ajustes e começa com os padrões: apague todas as fotos na Galeria antes de desligar. Os saves não são afetados.<br>A correção das fotos da 1.5.1 ainda não foi confirmada em um PS3 de verdade. |
| Sem ícones de toque do celular | 1.0.0 | Aprovado | As telas da autoescola, do videopôquer e das apostas de cavalo mantêm os botões de menu.<br>Ainda não confirmado num console. |
| Filtro de cor do PS2 | 1.1.0 | Funciona | O colorcycle.dat deixa de ter efeito; mods que o editam não fazem mais nada.<br>A 1.1.0 foi testada só no RPCS3. |
| Brilho do PS2 | 1.1.0 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: esta versão num PS3 de verdade.<br>O controle de brilho muda menos do que antes, como no PS2. |
| Transparência do PS2 | 1.1.0 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: esta versão num PS3 de verdade.<br>Esses objetos são desenhados duas vezes: 15 a 40% mais trabalho para o chip gráfico onde há muitas plantas. |
| Luz de prédios do PS2 | 1.1.1 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: esta versão num PS3 de verdade.<br>Pixels transparentes ainda podem diferir em um passo de cor: o hardware do PS3 arredonda ao misturar.<br>Água, neon e letreiros que rolam precisam do patch Animações UV em prédios.<br>Substitui o mods/PS3Cache.dat: outro mod que mude os shaders não pode ser usado junto. |
| Luz dos pedestres do PS2 | 1.2.2 | Aprovado | Testado: armas e objetos certos num PS3 de verdade (diechrist).<br>Substitui o mods/PS3Cache.dat: outro mod que mude os shaders não pode ser usado junto. |
| Luz do CJ com arma na mão | 1.0.0 | Aprovado | - |
| Armas atrás da grama | 1.0.0 | Aprovado | - |
| Luzes pontuais do PS2 | 1.0.2 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: esta versão num PS3 de verdade.<br>Substitui o mods/PS3Cache.dat: outro mod que mude os shaders não pode ser usado junto. |
| Sombras do PS2 | 1.0.3 | Aprovado | Testado só no RPCS3, não em um PS3. |
| Carros do PS2 | 2.8.1 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e confirmou.<br>Não testado: a luz das rodas de outro tamanho e as peças de tuning no jogo; e esta versão num PS3 de verdade.<br>Defeito conhecido: o carro de polícia da primeira cutscene ainda está um pouco diferente: um V escuro no farol e um contorno claro fino em volta.<br>Na neblina, o reflexo pode ter uma diferença mínima em relação ao PS2.<br>Substitui o mods/PS3Cache.dat: outro mod que mude os shaders não pode ser usado junto. |
| Vidro dos veículos por todos os lados | 1.1.0 | Aprovado | A 1.1.0 foi testada só no RPCS3. |
| Rostos e corpos do PS2 | 1.2.0 | Aprovado | Testado só no RPCS3, não em um PS3. |
| Sol do PS2: ofuscamento e escurecimento | 1.3.0 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e confirmou.<br>Não testado: num PS3 de verdade.<br>Quem conhece a versão de PC pode estranhar o brilho por cima dos objetos.<br>A imagem fica mais escura com o sol na tela (é o esperado). |
| Fases da lua do PS2 | 1.0.0 | Aprovado | Ainda não confirmado num console. |
| Efeitos do clima do PS2 | 1.2.0 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: esta versão num PS3 de verdade. |
| Granulado da chuva do PS2 | 1.0.0 | Aprovado | Testado só no RPCS3, ainda não num console. |
| Mar do PS2 sem o quadrado | 1.2.0 | Aprovado | Testado só no RPCS3, não em um PS3.<br>A mira e a primeira pessoa mostram uma visão mais fechada que antes, como no PCSX2.<br>Feito para TVs 16:9. |
| Efeitos de tela | 1.1.0 | Aprovado | Um pouco mais de trabalho da GPU enquanto um efeito está na tela. |
| Bloom do PS2 | 1.3.1 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: num PS3 de verdade.<br>Defeito conhecido: em luz laranja forte, partes que já são brancas recebem até um décimo a menos de brilho que no PS2.<br>Pesado: cerca de seis telas inteiras de trabalho a mais por quadro; pode baixar o FPS. |
| Imagem suave do PS2 | 1.1.0 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: num PS3 de verdade.<br>A imagem fica menos nítida. É o PS2, mas nem todos gostam. |
| Granulado do PS2 | 1.1.0 | Aprovado | - |
| Óculos do PS2 | 1.0.2 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: num PS3 de verdade. |
| Calor do PS2 | 1.0.2 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: num PS3 de verdade. |
| Distância de visão do PS2 | 1.2.0 | Aprovado | Testado: a 1.0.0 (confirmada); a 1.1.0 roda no RPCS3 junto com o mapa do PS2; a 1.2.0 (prédios altos) no RPCS3.<br>Não testado: esta versão num PS3 de verdade.<br>Defeito conhecido: objetos isolados ainda podem aparecer um pouco mais perto ou mais longe que no PS2: o PS3 conta a distância deles com outros números.<br>Só fica igual ao PS2 com o seu timecyc.dat de PS2 em mods. |
| Cor e linhas dos textos das placas | 1.1.0 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e confirmou.<br>Não testado: num PS3 de verdade. |
| Luz dos prédios do PS2 | 1.3.0 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e aprovou.<br>Não testado: esta versão num PS3 de verdade.<br>Precisa da pasta do jogo de PS2 e do GTASAtool 1.4.2 ou mais novo em Pastas do jogo. |
| Texturas com o mesmo nome | 1.3.1 | Aprovado | Testado: o phoonsz jogou esta versão no RPCS3 e confirmou.<br>Não testado: num PS3 de verdade.<br>Acrescenta umas 50 texturas aos arquivos de textura do jogo. |
| Animações UV em prédios | 1.0.0 | Aprovado | Substitui o mods/PS3Cache.dat (feito junto com os outros patches de shader quando estão ligados).<br>Testado só no RPCS3, ainda não num console. |
| Tabela de grama do PS2 | 1.1.0 | Aprovado | Sozinho não muda nada na tela. |
| Grama do PS2 | 2.1.0 | Aprovado | Testado num PS3 de verdade pelo diechrist (2.1.0).<br>Defeito conhecido: quando há só um "sprite" de grama na sua frente e você olha na direção de outra grama distante, a distante pode parecer mais à frente do que o chão ao lado dela.<br>Custa muita GPU: use junto com a memória de vídeo em blocos (tiled) e com Matas e nuvens mais leves.<br>Precisa dos modelos e texturas de grama em mods; o programa os faz a partir dos seus jogos usando o seu gtatool. |
| Memória da grama | 1.0.0 | Aprovado | - |
| Sem lentidão nas ruas cheias | 1.0.0 | Aprovado | Não faz diferença no emulador.<br>Grama muito cheia (a floresta perto de Whetstone) ainda pode cair para 23 a 27 quadros por segundo. |
| Menos trabalho em cada desenho | 1.0.0 | Aprovado | O ganho é pequeno: sozinho quase não se sente.<br>Não faz diferença no emulador. |
| Sem parada total na grama cheia | 1.0.0 | Aprovado | Sozinho não leva as matas mais cheias a 30 quadros por segundo: ali o limite é o próprio chip gráfico. |
| Nada é pintado nos pontos vazios | 1.0.0 | Aprovado | Sozinho o ganho é pequeno; junto com Matas e nuvens mais leves, as matas rodam bem. |
| Ritmo de quadros do PS2 | 1.1.0 | Aprovado | Não deixa uma cena pesada mais rápida: onde o jogo não segura 30 fps, ele ainda cai.<br>Uma imagem que fica pronta cedo espera até uma atualização a mais.<br>Testado só no RPCS3, não em um console. |
| Matas e nuvens mais leves | 1.2.3 | Aprovado | A imagem não é idêntica até o último ponto: degraus pequenos nas bordas do que fica na frente das nuvens altas.<br>No emulador quase não muda a velocidade.<br>As versões desde a 1.1.0 (sem contorno em volta das pessoas na grama cheia) foram testadas só no RPCS3; isso pode custar cerca de 3 ms do chip gráfico nas matas. |
| Brilho e cores com menos trabalho | 1.0.0 | Aprovado | - |
| Memória de vídeo em blocos (tiled) | 1.5.1 | Aprovado | Usa um pouco mais de memória de vídeo. |
| Bloquear atualizações do jogo | 1.0.0 | Aprovado | Precisa da pasta do seu jogo de PS3: muda o PARAM.SFO dela (o original é guardado). |
