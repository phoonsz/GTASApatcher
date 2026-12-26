# SA_Patcher — patcher do EBOOT de San Andreas no PS3

[English](README.md) · **Português**

Um projeto de fã que traz de volta o visual do PS2 e coisas que faltam no GTA San Andreas de PS3 (BLUS31584). Você
escolhe os patches; o programa os aplica na **sua própria** cópia do executável do jogo e grava um novo.

- Modo simples: o que cada patch corrige ou acrescenta, e o que pode piorar (em vermelho).
- Modo detalhado: os endereços que mudam, o que os scripts fazem, links para o código e como ajudar.
- Inglês e Português.

## O que há neste repositório

| Pasta | O quê |
|---|---|
| `app/` | o programa (Python, tkinter) |
| [`patches/`](patches/README.md) | os patches que o programa baixa, com a lista deles |
| `tools/` | `build_exe.py` compila o `SA_Patcher.exe` (o pronto está em [Releases](https://github.com/phoonsz/GTASApatcher/releases)), `check_repo.py`, `prepare.py` (como os arquivos dos patches são feitos) |
| `docs/` | o tutorial, e [o que foi testado e o que não foi](docs/TESTED.pt-BR.md), com os defeitos conhecidos |
| `docs/ADDRESSES.md`, `docs/research/` | endereços do PS3 e do PS2, nomes de funções e notas de pesquisa, livres para projetos de decompilação |
| `AGENTS.md` | guia para agentes e colaboradores: regras, como um patch é montado, situação |

## O que **não** está aqui, de propósito

Nenhum executável do jogo, nenhum arquivo do jogo, nenhuma arte do jogo, nenhuma ferramenta de assinatura e nenhuma
chave. Você fornece os seus; veja o [tutorial](docs/TUTORIAL.pt-BR.md). O desenvolvedor não os fornece, não indica onde
obter e não se responsabiliza pelo uso deles.

## Rodar

```
python -m pip install pillow
python app/app.pyw
```

O Pillow só é necessário para a imagem do topo e o ícone. Para ajudar, veja [CONTRIBUTING](CONTRIBUTING.md).

Sem vínculo nem apoio da Rockstar Games, Take-Two Interactive ou Sony. "Grand Theft Auto" e "PlayStation" são marcas de
seus donos. Use por sua conta e risco; guarde uma cópia dos seus arquivos originais.
