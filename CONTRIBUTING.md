# Contributing / Como contribuir

## English

Every patch says in the program (detailed view) what is still open. A patch is:

- one `NN_<id>.json` (texts in English and `pt`, `tab`, `good`, `bad`, `contribute`, needs, scripts);
- Python scripts in `ghidra/scripts/` taking `IN.ELF OUT.ELF`, never changing the input. They check the original
  instruction words before writing and place new code with `cavelib`.

Rules:

1. Never commit game executables, game files, game artwork, signing tools or keys. Run `python check_repo.py` first.
2. Data that comes from the game must be read from the user's own files at build time (see `ghidra/scripts/gamedata.py`).
3. PS2 behaviour is the reference: reproduce what the PS2 code does rather than approximating it.
4. Say what you tested (console or emulator) and add the addresses you found to the script's description.

**Open in the PS2 grass:** with a single grass card in front of the camera, looking toward distant grass, the far grass
can look as if it stood in front of the ground next to it. Drawing: `ghidra/grassdraw/grass_ps2.rs`; SPU:
`ghidra/grassdraw/spu/grass_spu.c`. After changing them the recorded patch in `frozen/` must be made again (the maintainer can do it); this needs
rustc (target powerpc64-unknown-linux-gnu) and a GCC built for the Cell SPU.

## Português

Cada patch diz no programa (modo detalhado) o que ainda está em aberto. Um patch é:

- um `NN_<id>.json` (textos em inglês e em `pt`, `tab`, `good`, `bad`, `contribute`, dependências, scripts);
- scripts Python em `ghidra/scripts/` que recebem `IN.ELF OUT.ELF` e nunca alteram a entrada. Conferem as instruções
  originais antes de escrever e colocam código novo com `cavelib`.

Regras:

1. Nunca envie executáveis, arquivos ou arte do jogo, ferramentas de assinatura ou chaves. Rode `python check_repo.py`.
2. Dados que vêm do jogo devem ser lidos dos arquivos do próprio usuário na montagem (veja `ghidra/scripts/gamedata.py`).
3. A referência é o PS2: reproduza o que o código do PS2 faz em vez de aproximar.
4. Diga onde testou (console ou emulador) e anote na descrição do script os endereços que encontrou.

**Em aberto na grama do PS2:** com um só "sprite" de grama na frente da câmera, olhando para grama distante, a grama
distante pode parecer à frente do chão ao lado dela. Desenho: `ghidra/grassdraw/grass_ps2.rs`; SPU:
`ghidra/grassdraw/spu/grass_spu.c`. Depois de mudar, o patch gravado em `frozen/` precisa ser refeito (o mantenedor pode fazer); isso exige rustc
(alvo powerpc64-unknown-linux-gnu) e um GCC para o SPU do Cell.
