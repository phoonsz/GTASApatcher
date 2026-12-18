"""Screen texts: key -> (English, Portuguese). Plain words: the program is for people who are not technical."""
S = {
    "subtitle": ("Bring the PS2 look back to your PS3 game", "Traga o visual do PS2 de volta ao seu jogo de PS3"),
    "lang_other": ("Português", "English"),
    "help": ("Help", "Ajuda"),
    "settings": ("Settings", "Configurações"),
    "step1_ok": ("Your game found", "Jogo encontrado"),
    "step1_no": ("Find your game", "Encontre seu jogo"),
    "step2": ("Choose what to change", "Escolha o que mudar"),
    "step3": ("Build", "Montar"),
    "step3_done": ("Built", "Pronto"),
    "start_title": ("Start here: show where your PS3 game is", "Comece aqui: mostre onde está o seu jogo de PS3"),
    "start_body": ("Pick the PS3_GAME folder of your GTA San Andreas copy. Your files are never sent anywhere.",
                   "Escolha a pasta PS3_GAME da sua cópia do GTA San Andreas. Seus arquivos nunca são enviados a lugar nenhum."),
    "choose_game": ("Choose game folder", "Escolher pasta do jogo"),
    "none": ("None", "Nenhum"),
    "confirmed": ("Only tested", "Só testados"),
    "defaults": ("Recommended", "Recomendados"),
    "count": ("%d changes chosen", "%d mudanças escolhidas"),
    "count1": ("1 change chosen", "1 mudança escolhida"),
    "count0": ("No changes chosen", "Nenhuma mudança escolhida"),
    "tab_base": ("Essentials", "Essenciais"),
    "tab_image": ("Picture", "Imagem"),
    "tab_world": ("World", "Mundo"),
    "tab_gameplay": ("Controls", "Controles"),
    "tab_performance": ("Performance", "Desempenho"),
    "note_base": ("Other changes are built on these.", "As outras mudanças dependem destas."),
    "note_image": ("Colours, light and screen effects as on the PS2.", "Cores, luz e efeitos de tela como no PS2."),
    "note_world": ("Things that should be in the world and are missing.", "Coisas que deveriam estar no mundo e estão faltando."),
    "note_gameplay": ("Your character, camera and controls.", "Seu personagem, câmera e controles."),
    "note_performance": ("Frame rate. Some changes in other groups make the game slower.",
                         "FPS. Algumas mudanças de outros grupos deixam o jogo mais lento."),
    "st_approved": ("Approved", "Aprovado"),
    "st_tested": ("Works", "Funciona"),
    "st_testing": ("Being tested", "Em fase de teste"),
    "st_untested": ("Not tested yet", "Ainda não testado"),
    "st_experimental": ("Experimental", "Experimental"),
    "indispensable": ("Required", "Obrigatório"),
    "required_by": ("Needed by: %s", "Usado por: %s"),
    "needs": ("Needs: %s", "Precisa de: %s"),
    "use_with": ("Works best with: %s", "Fica melhor com: %s"),
    "not_with": ("Can't be used with: %s", "Não dá para usar com: %s"),
    "your_files": ("Uses files from your PS2 game", "Usa arquivos do seu jogo de PS2"),
    "missing_files": ("%d file(s) from your PS2 game are missing in %s", "Faltam %d arquivo(s) do seu jogo de PS2 em %s"),
    "more": ("More", "Mais"),
    "less": ("Less", "Menos"),
    "tech": ("Technical details", "Detalhes técnicos"),
    "h_good": ("What it fixes or adds", "O que corrige ou acrescenta"),
    "h_bad": ("Good to know", "Bom saber"),
    "h_contribute": ("How you can help", "Como você pode ajudar"),
    "h_code": ("Code on GitHub", "Código no GitHub"),
    "contribute_link": ("How to contribute (CONTRIBUTING.md)", "Como contribuir (CONTRIBUTING.md)"),
    "h_addresses": ("Addresses of the original EBOOT that change", "Endereços do EBOOT original que mudam"),
    "addresses_note": ("Virtual addresses in the original BLUS31584 executable.", "Endereços virtuais no executável original BLUS31584."),
    "bytes": ("bytes", "bytes"),
    "new_code": ("New code: at 0x%X (%s)", "Código novo: em 0x%X (%s)"),
    "h_data": ("Files it expects on the PS3", "Arquivos que ele espera no PS3"),
    "h_gamefiles": ("Your own game files it is built from", "Arquivos seus do jogo usados na montagem"),
    "gamefiles_note": ("Copy them from your PS2 game into %s :", "Copie-os do seu jogo de PS2 para %s :"),
    "h_scripts": ("What the scripts do", "O que os scripts fazem"),
    "output": ("Name of the build", "Nome da montagem"),
    "output_note": ("Each build is saved in its own folder under EBOOTs with this name.",
                    "Cada montagem é salva numa pasta com este nome dentro de EBOOTs."),
    "browse": ("Choose", "Escolher"),
    "clear": ("Remove", "Remover"),
    "install": ("Put it in my game folder (your original is kept)", "Colocar na pasta do jogo (o original é guardado)"),
    "noupdate": ("Block game updates (they would undo the changes)", "Bloquear atualizações do jogo (elas desfariam as mudanças)"),
    "grassfiles": ("Prepare the PS2 grass files", "Preparar os arquivos da grama do PS2"),
    "paths": ("Game folders", "Pastas do jogo"),
    "paths_note": ("Everything here is your own. Nothing is copied into this program or sent anywhere.",
                   "Tudo aqui é seu. Nada é copiado para dentro do programa nem enviado a lugar nenhum."),
    "p_game": ("Your PS3 game folder (PS3_GAME)", "Pasta do seu jogo de PS3 (PS3_GAME)"),
    "p_ps2": ("Your PS2 game folder (the patches take their PS2 files from it)", "Pasta do seu jogo de PS2 (os patches tiram dela os arquivos do PS2)"),
    "p_pc": ("Your PC game folder (only for the PS2 light on buildings)", "Pasta do seu jogo de PC (só para a luz dos prédios do PS2)"),
    "none_pc": ("Not chosen. Needed only for the PS2 light on buildings.", "Não escolhida. Só é necessária para a luz dos prédios do PS2."),
    "step_done": ("Game files ready: %s.", "Arquivos do jogo prontos: %s."),
    "step_need_ps2": ("%s: skipped, choose your PS2 game folder and GTASAtool in Game folders.", "%s: não feito, escolha a pasta do jogo de PS2 e o GTASAtool em Pastas do jogo."),
    "step_prelit_in_map": ("%s: the PS2 map already has the PS2 light on its buildings.", "%s: o mapa do PS2 já tem a luz do PS2 nos prédios."),
    "step_need_pc": ("%s: skipped, choose your PC game folder in Game folders.", "%s: não feito, escolha a pasta do jogo de PC em Pastas do jogo."),
    "step_need_skin": ("%s: no skin model name in Settings: the game keeps its own player.", "%s: sem nome de modelo de skin nas Configurações: o jogo mantém o próprio jogador."),
    "step_need_gtatool": ("%s: skipped, choose GTASAtool in Game folders.", "%s: não feito, escolha o GTASAtool em Pastas do jogo."),
    "skin_name": ("Player skin model", "Modelo da skin do jogador"),
    "skin_note": ("Model name for the Player skin patch (e.g. claude). It must be in the game or in mods.", "Nome do modelo para o patch da skin (ex.: claude). Precisa estar no jogo ou na pasta mods."),
    "steps_skipped": ("The game files were not made: choose your game folder in Game folders.", "Os arquivos do jogo não foram feitos: escolha a pasta do jogo em Pastas do jogo."),
    "p_eboot": ("Original EBOOT (only if it is not in the game folder)", "EBOOT original (só se não estiver na pasta do jogo)"),
    "p_resigner": ("Your resigner (scetool.exe)", "Seu resigner (scetool.exe)"),
    "p_gtatool": ("Your GTASAtool (only for the PS2 grass)", "Seu GTASAtool (só para a grama do PS2)"),
    "none_game": ("Not chosen yet. Without it, the new EBOOT is only saved under EBOOTs.",
                  "Ainda não escolhida. Sem ela, o EBOOT novo só é salvo em EBOOTs."),
    "none_ps2": ("Not chosen. Needed by the patches that use PS2 files.", "Não escolhida. Necessária para os patches que usam arquivos do PS2."),
    "none_eboot": ("Found by itself in the game folder, or next to this program.",
                   "Encontrado sozinho na pasta do jogo, ou ao lado deste programa."),
    "none_resigner": ("Not chosen. You will get an unsigned EBOOT.ELF to sign yourself.",
                      "Não escolhido. Você recebe um EBOOT.ELF sem assinatura para assinar você mesmo."),
    "none_gtatool": ("Not chosen. Needed only for the PS2 grass.", "Não escolhido. Só é necessário para a grama do PS2."),
    "bad_game": ("This is not a PS3 game folder: it has no USRDIR with EBOOT.BIN.",
                 "Esta não é uma pasta de jogo de PS3: não tem USRDIR com EBOOT.BIN."),
    "bad_ps2": ("Something is missing here: %s", "Falta algo aqui: %s"),
    "bad_file": ("File not found.", "Arquivo não encontrado."),
    "no_eboot": ("Choose your game folder first.", "Escolha primeiro a pasta do jogo."),
    "blocked_done": ("Game updates are blocked.", "Atualizações do jogo bloqueadas."),
    "unblocked_done": ("Game updates are allowed again.", "Atualizações do jogo liberadas de novo."),
    "grass_done": ("Grass files are ready.", "Arquivos da grama prontos."),
    "grass_skipped": ("The grass files were not prepared: choose your PS2 folder and GTASAtool in Game folders.",
                      "Os arquivos da grama não foram preparados: escolha a pasta do PS2 e o GTASAtool em Pastas do jogo."),
    "carfx_done": ("The PS2 car shaders are in mods/PS3Cache.dat.", "Os shaders de carro do PS2 estão em mods/PS3Cache.dat."),
    "carfx_skipped": ("The PS2 car shaders were not made: choose your game folder in Game folders.",
                      "Os shaders de carro do PS2 não foram feitos: escolha a pasta do jogo em Pastas do jogo."),
    "minfo_done": ("MINFO.BIN is ready for your mods folder.", "MINFO.BIN pronto para a sua pasta mods."),
    "minfo_same": ("MINFO.BIN: the game's own list fits your files.", "MINFO.BIN: a lista do próprio jogo serve para os seus arquivos."),
    "minfo_case": ("MINFO.BIN is ready, but some mods files have the wrong upper/lower case and the game will not load "
                   "them (see the log).", "MINFO.BIN pronto, mas alguns arquivos da pasta mods estão com maiúsculas/"
                   "minúsculas erradas e o jogo não vai carregá-los (veja o log)."),
    "minfo_skipped": ("MINFO.BIN was not made: choose your game folder and GTASAtool in Game folders.",
                      "O MINFO.BIN não foi feito: escolha a pasta do jogo e o GTASAtool em Pastas do jogo."),
    "build": ("Build my game", "Montar meu jogo"),
    "cancel": ("Cancel", "Cancelar"),
    "open_out": ("Open my builds", "Abrir minhas montagens"),
    "update": ("Check for new changes", "Procurar mudanças novas"),
    "log": ("Show the log", "Mostrar o log"),
    "checking": ("Looking for new changes online…", "Procurando mudanças novas na internet…"),
    "updated": ("New or updated: %s", "Novas ou atualizadas: %s"),
    "app_title": ("New version", "Versão nova"),
    "app_new": ("SA Patcher %s is out (you have %s).", "Saiu o SA Patcher %s (você tem o %s)."),
    "app_note": ("It is downloaded from the program's GitHub page and checked before it replaces this one. The program "
                 "then opens again by itself. Your settings and builds stay.",
                 "Ele é baixado da página do programa no GitHub e conferido antes de substituir este. Depois o "
                 "programa abre de novo sozinho. Suas configurações e montagens continuam."),
    "app_update": ("Update now", "Atualizar agora"),
    "app_later": ("Later", "Depois"),
    "app_downloading": ("Downloading SA Patcher %s… %d%%", "Baixando o SA Patcher %s… %d%%"),
    "app_failed": ("The program was not updated: %s", "O programa não foi atualizado: %s"),
    "no_patches": ("Nothing to choose yet. Connect to the internet and press Check for new changes in Settings.",
                   "Nada para escolher ainda. Conecte à internet e clique em Procurar mudanças novas, em Configurações."),
    "no_resigner": ("Your EBOOT.BIN is still encrypted. Choose your resigner in Game folders (see Help).",
                    "Seu EBOOT.BIN ainda está criptografado. Escolha o seu resigner em Pastas do jogo (veja Ajuda)."),
    "not_original": ("Your EBOOT has already been changed. This program needs the original one.",
                     "Seu EBOOT já foi modificado. Este programa precisa do original."),
    "need_game": ("%s needs files from your PS2 game: choose your PS2 folder in Game folders (now %s)",
                  "%s precisa de arquivos do seu jogo de PS2: escolha a pasta do PS2 em Pastas do jogo (agora %s)"),
    "pick_one": ("Turn on at least one change.", "Ligue pelo menos uma mudança."),
    "ready": ("Ready to build.", "Pronto para montar."),
    "ready_unsigned": ("Ready to build. Without a resigner you get an unsigned EBOOT.ELF to sign yourself.",
                       "Pronto para montar. Sem resigner você recebe um EBOOT.ELF sem assinatura para assinar."),
    "is_required": ("%s is needed by: %s. Turn those off first.", "%s é usado por: %s. Desligue esses primeiro."),
    "also_off": ("Also turned off, because they need it: %s.", "Também desligados, porque precisam dele: %s."),
    "also_on": ("Also turned on, because it needs them: %s.", "Também ligados, porque ele precisa deles: %s."),
    "conflict_off": ("Turned off, because they can't be used together: %s.", "Desligados, porque não dá para usar juntos: %s."),
    "need_folder": ("%s needs %s: choose it in Game folders first.", "%s precisa de %s: escolha em Pastas do jogo primeiro."),
    "folder_ps2": ("your PS2 game folder", "a pasta do jogo de PS2"),
    "folder_pc": ("your PC game folder", "a pasta do jogo de PC"),
    "folder_gtatool": ("GTASAtool.exe", "o GTASAtool.exe"),
    "folder_gone": ("Turned off, because they need a folder that is no longer valid: %s.",
                    "Desligados, porque precisam de uma pasta que não é mais válida: %s."),
    "recommend": ("Works best together with: %s.", "Fica melhor junto com: %s."),
    "cancelling": ("Stopping after this step…", "Parando depois deste passo…"),
    "step": ("Building, step %d of %d (%s)…", "Montando, passo %d de %d (%s)…"),
    "done_signed": ("Done! Your new EBOOT.BIN is in EBOOTs\\%s (%.1f s).", "Pronto! Seu EBOOT.BIN novo está em EBOOTs\\%s (%.1f s)."),
    "done_unsigned": ("Done: EBOOTs\\%s\\EBOOT.ELF (%.1f s). It is not signed yet: sign it with your own resigner.",
                      "Pronto: EBOOTs\\%s\\EBOOT.ELF (%.1f s). Ainda sem assinatura: assine com o seu resigner."),
    "installed": ("It's already in your game folder.", "Já está na pasta do seu jogo."),
    "remember": ("Remember: %s", "Lembre-se: %s"),
    "failed": ("The build didn't work: %s", "A montagem não deu certo: %s"),
    "tutorial_link": ("Full tutorial on GitHub", "Tutorial completo no GitHub"),
    "close": ("Close", "Fechar"),
    "help_text": (
        "What this program does\n"
        "It applies the changes you choose to your own copy of the game's executable (the EBOOT) and writes a new\n"
        "one. Your original file is never changed.\n\n"
        "How to use it\n"
        "1. Show where your PS3 game is (Game folders).\n"
        "2. Turn on the changes you want. \"Approved\": tested and finished. \"Works\": tested, still being improved.\n"
        "\"Being tested\": being tried right now. \"Not tested yet\": nobody has tried it in the game.\n"
        "3. Press Build my game.\n\n"
        "What you provide (in Game folders)\n"
        "1. Your PS3 game folder (PS3_GAME), or only your original EBOOT of GTA San Andreas (BLUS31584).\n"
        "2. Your own tool to decrypt and sign it (a resigner), or sign it yourself: without one you get EBOOT.ELF.\n"
        "3. For the PS2 grass: your PS2 game folder and your own GTASAtool.\n\n"
        "Why the resigner and the EBOOT are not included\n"
        "The executable and the game files belong to their owners, and signing tools are third-party software with\n"
        "their own keys. This project has no right to distribute any of them, so it does not. Where you get them and\n"
        "how you use them is your own responsibility; the developer of this program does not provide them, does not\n"
        "point you to them and takes no responsibility for their use or for any damage to your console or data.\n\n"
        "This is a fan project, not affiliated with or endorsed by Rockstar Games, Take-Two or Sony.",
        "O que o programa faz\n"
        "Aplica as mudanças que você escolher na sua própria cópia do executável do jogo (o EBOOT) e grava um novo.\n"
        "O seu arquivo original nunca é alterado.\n\n"
        "Como usar\n"
        "1. Mostre onde está o seu jogo de PS3 (Pastas do jogo).\n"
        "2. Ligue as mudanças que quiser. \"Aprovado\": testado e pronto. \"Funciona\": testado, ainda sendo melhorado.\n"
        "\"Em fase de teste\": sendo testado agora. \"Ainda não testado\": ninguém testou no jogo.\n"
        "3. Clique em Montar meu jogo.\n\n"
        "O que você fornece (em Pastas do jogo)\n"
        "1. A pasta do seu jogo de PS3 (PS3_GAME), ou só o EBOOT original do GTA San Andreas (BLUS31584).\n"
        "2. A sua ferramenta para descriptografar e assinar (um resigner), ou assine você: sem ela sai EBOOT.ELF.\n"
        "3. Para a grama do PS2: a pasta do seu jogo de PS2 e o seu GTASAtool.\n\n"
        "Por que o resigner e o EBOOT não vêm junto\n"
        "O executável e os arquivos do jogo pertencem aos donos deles, e ferramentas de assinatura são programas de\n"
        "terceiros com chaves próprias. Este projeto não tem direito de distribuir nada disso, por isso não distribui.\n"
        "Onde você os obtém e como os usa é responsabilidade sua; o desenvolvedor deste programa não os fornece, não\n"
        "indica onde conseguir e não se responsabiliza pelo uso nem por danos ao console ou aos seus dados.\n\n"
        "Este é um projeto de fã, sem vínculo nem apoio da Rockstar Games, Take-Two ou Sony."),
}
