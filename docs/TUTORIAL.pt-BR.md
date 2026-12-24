# Tutorial

[English](TUTORIAL.md) · **Português**

## 1. O que o programa faz

O programa do jogo no disco é um arquivo, o `EBOOT.BIN`. O SA_Patcher pega o seu original, aplica os patches que você
marcar e grava um novo. O seu arquivo nunca é alterado; cada montagem vai para uma pasta nova dentro de `EBOOTs`.

## 2. Por que o EBOOT e o resigner são separados

- **O EBOOT é o programa da Rockstar.** Este projeto não pode distribuí-lo, com ou sem patch. Por isso não há um arquivo
  pronto: cada pessoa monta o seu a partir da própria cópia.
- **Os patches não são cópias do jogo.** São scripts e código nosso compilado, que dizem o que mudar e em qual endereço.
- **Assinatura.** Um executável de PS3 é criptografado e assinado. Transformar o `EBOOT.BIN` no `EBOOT.ELF` legível e
  voltar exige uma ferramenta de terceiros com chaves próprias (um "resigner"). Ela não é nossa e não temos direito de
  distribuí-la.

**Responsabilidade sua.** Obter o executável, os arquivos do jogo e qualquer resigner ou ferramenta de descriptografia,
e usá-los no seu console, é por sua conta e conforme a lei de onde você mora. O desenvolvedor deste programa não os
fornece, não coloca links para eles, não dá suporte a eles e não se responsabiliza pelo que acontecer com o seu console,
conta ou dados.

## 3. O que você precisa

1. Um PS3 que rode homebrew e a sua cópia do GTA San Andreas PS3 (BLUS31584).
2. O seu `EBOOT.BIN` desse jogo, ou o `EBOOT.ELF` que você descriptografou dele.
3. Um jeito de assinar o resultado (o seu resigner).
4. Só para a grama do PS2: arquivos da sua cópia de PS2 do jogo (seção 5).

## 4. Pastas e ferramentas

Abra **Pastas e ferramentas** e escolha o que você tem. Tudo fica no seu computador.

| Campo | O que escolher |
|---|---|
| Pasta do jogo de PS3 | a sua pasta `PS3_GAME` (com `USRDIR` e `PARAM.SFO`) |
| Pasta do jogo de PS2 | o seu disco de PS2 extraído (com `DATA` e `MODELS`), para a grama |
| EBOOT original | só se não for o da pasta do jogo |
| Resigner | o seu `scetool.exe`; sem ele sai um `EBOOT.ELF` sem assinatura |
| GTASAtool | o seu `GTASAtool.exe`, para os arquivos da grama |

O GTASAtool ([download](https://github.com/phoonsz/GTASAtool), gratuito) e o resigner são programas separados que **não** fazem parte deste repositório.

## 5. Passo a passo

1. Coloque o `SA_Patcher.exe` numa pasta vazia e abra. Ele baixa os patches atuais.
2. Defina as pastas (seção 4).
3. Escolha os patches. Cada cartão mostra o que o patch dá e o que pode piorar. Alguns têm uma escolha própria no cartão
   enquanto estão ligados: *Skin do jogador* pede o nome do modelo.
4. O que acontece com a pasta do jogo:
   - **Colocar na pasta do jogo** (perto do botão de montar): o novo `EBOOT.BIN` vai para a pasta do jogo e o sem patches fica como `EBOOT.BIN.bak`.
     As próximas montagens partem desse `.bak`. Para desfazer, apague o `EBOOT.BIN` e renomeie o `.bak`.
   - **Bloquear atualizações do jogo** (um patch em Essenciais): põe a versão 99.99 no `PARAM.SFO` para o console não pedir atualização do jogo. O
     original fica como `PARAM.SFO.bak`; monte de novo com ele desligado para restaurar.
   - **Arquivos dos patches**: feitos sozinhos. Com a grama do PS2 ligada, por exemplo, o GTASAtool faz `mods/texdb/gta3.img`,
     `mods/data/maps/generic/procobj.ide` e a textura da grama em `mods/texdb/txd` a partir dos seus dois jogos. O que
     já estava em `mods` é usado como base e guardado uma vez como `.bak`.
5. Clique em **Montar meu jogo**. Cada montagem fica em `EBOOTs\<nome>\` com o `patches.txt`, a lista dos patches dela. O nome
   está abaixo do botão: o lápis muda, a pasta abre as suas montagens. Sem um nome seu, é `EBOOT_patched`,
   `EBOOT_patched2` e assim por diante. **Log** mostra o que o programa está fazendo; **Atualizar** (no topo) procura
   patches novos.
6. O programa altera a pasta do jogo **no seu computador**. Copie-a (EBOOT.BIN, PARAM.SFO, mods) para o console.

## 6. A pasta mods

Com o patch *Pasta de mods*, um arquivo em `USRDIR/mods/<caminho do arquivo do jogo>` substitui o do jogo. Escreva o
caminho como está nos arquivos do jogo. Mantenha os `.obb`, `.zip` e `.idx`.

## 7. Se algo der errado

Coloque o seu `EBOOT.BIN` original de volta e esvazie `USRDIR/mods`. Depois ligue os patches aos poucos para achar o
culpado. Relate nas issues do repositório, com o `patches.txt` da montagem.
