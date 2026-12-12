"""Screen texts: key -> (English, Portuguese)."""
S = {
    "tagline": ("BLUS31584  ·  the PS2 look on the PS3  ·  pick, build", "BLUS31584  ·  o visual do PS2 no PS3  ·  escolha e monte"),
    "simple": ("Simple", "Simples"),
    "detailed": ("Detailed", "Detalhado"),
    "help": ("Help", "Ajuda"),
    "none": ("None", "Nenhum"),
    "confirmed": ("Only confirmed", "Só confirmados"),
    "defaults": ("Recommended", "Recomendados"),
    "count": ("%d of %d patches on", "%d de %d patches ligados"),
    "tab_base": ("Essentials", "Essenciais"),
    "tab_image": ("PS2 image", "Imagem do PS2"),
    "tab_world": ("PS2 world", "Mundo do PS2"),
    "tab_gameplay": ("Game & controls", "Jogo e controles"),
    "tab_performance": ("Performance", "Desempenho"),
    "note_base": ("What other patches are built on.", "A base para os outros patches."),
    "note_image": ("Colours, light and screen effects as on the PS2.", "Cores, luz e efeitos de tela como no PS2."),
    "note_world": ("Things of the world that should be in the game and are not.", "Coisas do mundo que deveriam estar no jogo e não estão."),
    "note_gameplay": ("Your character, camera and controls.", "Seu personagem, câmera e controles."),
    "note_performance": ("Frame rate. Some patches above cost a lot of it.", "FPS. Alguns patches acima custam caro."),
    "st_tested": ("CONFIRMED", "CONFIRMADO"),
    "st_untested": ("NOT CONFIRMED", "NÃO CONFIRMADO"),
    "st_experimental": ("EXPERIMENTAL", "EXPERIMENTAL"),
    "indispensable": ("INDISPENSABLE", "INDISPENSÁVEL"),
    "required_by": ("Required by: %s", "Exigido por: %s"),
    "needs": ("Needs: %s", "Precisa de: %s"),
    "use_with": ("Use with: %s", "Use junto com: %s"),
    "not_with": ("Not with: %s", "Não usar com: %s"),
    "your_files": ("Uses your PS2 files", "Usa os seus arquivos de PS2"),
    "missing_files": ("%d PS2 file(s) of yours missing in %s", "Faltam %d arquivo(s) seu(s) do PS2 em %s"),
    "h_good": ("WHAT IT FIXES OR ADDS", "O QUE CORRIGE OU ACRESCENTA"),
    "h_bad": ("WHAT CAN BE WORSE", "O QUE PODE PIORAR"),
    "h_contribute": ("HOW YOU CAN HELP", "COMO VOCÊ PODE AJUDAR"),
    "h_code": ("CODE ON GITHUB", "CÓDIGO NO GITHUB"),
    "contribute_link": ("How to contribute (CONTRIBUTING.md)", "Como contribuir (CONTRIBUTING.md)"),
    "h_addresses": ("ADDRESSES OF THE ORIGINAL EBOOT THAT CHANGE", "ENDEREÇOS DO EBOOT ORIGINAL QUE MUDAM"),
    "addresses_note": ("Virtual addresses in the original BLUS31584 executable.", "Endereços virtuais no executável original BLUS31584."),
    "bytes": ("bytes", "bytes"),
    "new_code": ("New code: at 0x%X (%s)", "Código novo: em 0x%X (%s)"),
    "h_data": ("FILES IT EXPECTS ON THE PS3", "ARQUIVOS QUE ELE ESPERA NO PS3"),
    "h_gamefiles": ("YOUR OWN GAME FILES IT IS BUILT FROM", "ARQUIVOS SEUS DO JOGO USADOS NA MONTAGEM"),
    "gamefiles_note": ("Copy them from your PS2 game into %s :", "Copie-os do seu jogo de PS2 para %s :"),
    "h_scripts": ("WHAT THE SCRIPTS DO", "O QUE OS SCRIPTS FAZEM"),
    "output": ("Output name", "Nome da saída"),
    "install": ("Also install into", "Também instalar em"),
    "browse": ("Browse…", "Procurar…"),
    "build": ("BUILD", "MONTAR"),
    "cancel": ("CANCEL", "CANCELAR"),
    "open_out": ("Open EBOOTs", "Abrir EBOOTs"),
    "open_game": ("Your game files", "Seus arquivos"),
    "update": ("Check updates", "Atualizar"),
    "log": ("Log", "Log"),
    "game_folder": ("Game folder (with PS3_GAME) or USRDIR", "Pasta do jogo (com PS3_GAME) ou USRDIR"),
    "checking": ("Checking GitHub for new patches…", "Procurando patches novos no GitHub…"),
    "updated": ("Patches updated: %s", "Patches atualizados: %s"),
    "no_patches": ("No patches yet: connect to the internet and press Check updates.",
                   "Ainda não há patches: conecte à internet e clique em Atualizar."),
    "no_eboot": ("Put your own original EBOOT.BIN or EBOOT.ELF (BLUS31584) in: %s", "Coloque o seu EBOOT.BIN ou EBOOT.ELF original (BLUS31584) em: %s"),
    "no_resigner": ("This EBOOT.BIN is still encrypted. Provide your own resigner (see Help), or a decrypted EBOOT.ELF.",
                    "Este EBOOT.BIN ainda está criptografado. Use o seu resigner (veja Ajuda) ou um EBOOT.ELF descriptografado."),
    "not_original": ("Your EBOOT is not the unmodified original of BLUS31584.", "Seu EBOOT não é o original sem modificações do BLUS31584."),
    "need_game": ("%s needs your PS2 files in %s", "%s precisa dos seus arquivos de PS2 em %s"),
    "pick_one": ("Turn on at least one patch.", "Ligue pelo menos um patch."),
    "ready": ("Ready: %d patches. The result is a signed EBOOT.BIN.", "Pronto: %d patches. O resultado é um EBOOT.BIN assinado."),
    "ready_unsigned": ("Ready: %d patches. No resigner: the result is an unsigned EBOOT.ELF that you sign yourself.",
                       "Pronto: %d patches. Sem resigner: o resultado é um EBOOT.ELF sem assinatura, que você assina."),
    "is_required": ("%s is required by: %s. Turn those off first.", "%s é exigido por: %s. Desligue esses primeiro."),
    "also_off": ("Also turned off (they need it): %s.", "Também desligados (precisam dele): %s."),
    "also_on": ("Also turned on (needed): %s.", "Também ligados (necessários): %s."),
    "conflict_off": ("Turned off (conflict): %s.", "Desligados (conflito): %s."),
    "recommend": ("Recommended with it: %s.", "Recomendado junto: %s."),
    "cancelling": ("Cancelling after the current step…", "Cancelando depois do passo atual…"),
    "no_install": ("Install folder does not exist: %s", "A pasta de instalação não existe: %s"),
    "step": ("Step %d of %d  ·  %s", "Passo %d de %d  ·  %s"),
    "done_signed": ("✔  EBOOTs\\%s\\EBOOT.BIN signed and verified in %.1fs", "✔  EBOOTs\\%s\\EBOOT.BIN assinado e conferido em %.1fs"),
    "done_unsigned": ("✔  EBOOTs\\%s\\EBOOT.ELF built in %.1fs. UNSIGNED: sign it with your own resigner.",
                      "✔  EBOOTs\\%s\\EBOOT.ELF montado em %.1fs. SEM ASSINATURA: assine com o seu resigner."),
    "installed": ("Installed.", "Instalado."),
    "remember": ("Remember: %s", "Lembre-se: %s"),
    "failed": ("✖  Build failed: %s", "✖  A montagem falhou: %s"),
    "tutorial_link": ("Full tutorial on GitHub", "Tutorial completo no GitHub"),
    "help_text": (
        "WHAT THIS PROGRAM DOES\n"
        "It applies the patches you choose to your own copy of the game's executable and writes a new one.\n"
        "Your original file is never changed.\n\n"
        "WHAT YOU PROVIDE\n"
        "1. Your own EBOOT of GTA San Andreas PS3 (BLUS31584), placed next to this program.\n"
        "2. Your own tool to decrypt and sign it (a resigner), in a folder named resigner next to this program,\n"
        "   or decrypt and sign yourself: give EBOOT.ELF, get EBOOT.ELF.\n"
        "3. For the PS2 grass: a few files of your own PS2 copy, in the gamefiles folder.\n\n"
        "WHY THE RESIGNER AND THE EBOOT ARE NOT INCLUDED\n"
        "The executable and the game files belong to their owners, and signing tools are third-party software with\n"
        "their own keys. This project has no right to distribute any of them, so it does not. Where you get them and\n"
        "how you use them is your own responsibility; the developer of this program does not provide them, does not\n"
        "point you to them and takes no responsibility for their use or for any damage to your console or data.\n\n"
        "This is a fan project, not affiliated with or endorsed by Rockstar Games, Take-Two or Sony.",
        "O QUE O PROGRAMA FAZ\n"
        "Aplica os patches que você escolher na sua própria cópia do executável do jogo e grava um novo.\n"
        "O seu arquivo original nunca é alterado.\n\n"
        "O QUE VOCÊ FORNECE\n"
        "1. O seu EBOOT do GTA San Andreas de PS3 (BLUS31584), ao lado deste programa.\n"
        "2. A sua ferramenta para descriptografar e assinar (um resigner), numa pasta chamada resigner ao lado\n"
        "   do programa, ou faça isso por conta própria: entra EBOOT.ELF, sai EBOOT.ELF.\n"
        "3. Para a grama do PS2: alguns arquivos da sua cópia de PS2, na pasta gamefiles.\n\n"
        "POR QUE O RESIGNER E O EBOOT NÃO VÊM JUNTO\n"
        "O executável e os arquivos do jogo pertencem aos donos deles, e ferramentas de assinatura são programas de\n"
        "terceiros com chaves próprias. Este projeto não tem direito de distribuir nada disso, por isso não distribui.\n"
        "Onde você os obtém e como os usa é responsabilidade sua; o desenvolvedor deste programa não os fornece, não\n"
        "indica onde conseguir e não se responsabiliza pelo uso nem por danos ao console ou aos seus dados.\n\n"
        "Este é um projeto de fã, sem vínculo nem apoio da Rockstar Games, Take-Two ou Sony."),
}
