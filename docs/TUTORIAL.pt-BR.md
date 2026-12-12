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

## 4. Passo a passo

1. Coloque o `SA_Patcher.exe` numa pasta vazia.
2. Coloque o seu `EBOOT.BIN` ou `EBOOT.ELF` ao lado dele.
3. Opcional: se o seu resigner for o `scetool`, coloque-o numa pasta chamada `resigner` ao lado do programa; ele então
   descriptografa, assina e confere o resultado descriptografando de novo. A assinatura usa key revision 0A, firmware
   3.55. Sem essa pasta, forneça o `EBOOT.ELF`; o resultado é um `EBOOT.ELF` sem assinatura, que você assina.
4. Abra o programa. Ele baixa os patches atuais.
5. Escolha os patches. O modo simples mostra o que cada um dá e o que pode piorar.
6. Clique em **MONTAR**. O resultado fica em `EBOOTs\<nome>\`, com um `patches.txt` listando o que há dentro.
7. Guarde o seu EBOOT original em lugar seguro e então instale o novo em `PS3_GAME/USRDIR` do jogo.

## 5. Os seus arquivos do jogo

### 5.1 Para montar os patches de grama

Copie do seu jogo de **PS2** para a pasta `gamefiles` ao lado do programa (o botão *Seus arquivos* a abre):

```
gamefiles/DATA/PLANTS.DAT
gamefiles/DATA/SURFINFO.DAT
gamefiles/MODELS/GRASS/GRASS2_1.DFF … GRASS2_4.DFF
gamefiles/MODELS/GRASS/GRASS3_1.DFF … GRASS3_4.DFF
```

O programa lê deles as tabelas e as formas da grama durante a montagem. Eles não saem do seu computador.

### 5.2 Para ver a grama no console

O EBOOT desenha a grama com uma textura e dez modelos que precisam estar em `USRDIR/mods`, feitos dos seus arquivos:

- `mods/texdb/gta3.img` e `mods/data/maps/generic/procobj.ide`: `tools/grassbuild_ps2.py`
- a textura da grama em `mods/texdb/txd`: `tools/grasstex_gain.py --atlas`, a partir das texturas `txgrass` do PS2

Os dois scripts precisam de ferramentas para editar o banco de texturas mobile e arquivos IMG que **não** fazem parte
deste repositório. Hoje é a parte mais difícil; um auxiliar que faça tudo num passo seria uma ótima contribuição.

## 6. A pasta mods

Com o patch *Pasta de mods*, um arquivo em `USRDIR/mods/<caminho do arquivo do jogo>` substitui o do jogo. Escreva o
caminho como está nos arquivos do jogo. Mantenha os `.obb`, `.zip` e `.idx`.

## 7. Se algo der errado

Coloque o seu `EBOOT.BIN` original de volta e esvazie `USRDIR/mods`. Depois ligue os patches aos poucos para achar o
culpado. Relate nas issues do repositório, com o `patches.txt` da montagem.
