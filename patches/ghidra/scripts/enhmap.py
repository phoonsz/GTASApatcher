"""Enhanced map: the PS3 map stays whole; what the port lost from the PS2 map is put back on top of it. Inputs are never changed.

  python enhmap.py USRDIR OUTDIR PS2_FOLDER [PC_FOLDER] [--gtatool EXE]

This file holds names only; every position and picture is read from the user's own games when it runs.
  OBJECTS  models the PS2 map places and the PS3 map does not, although it still has model, textures and collision. Each PS2 placement
           with no placement of the same model within 1 m on the PS3 is added to the stream IPL of the same area that covers it.
  LODS     the far away model of a placement: added at the end of the area's text IPL (the numbers of the others stay), and the near
           placement is linked to it, as the PS2 does.
  LOST     (database, TXD, texture): the TXD had a picture of its own on the PS2, and the PS3 shows it another one. Only real models:
           a LOD must look like its near model, and the PS3 darkens some pictures for both because it adds a detail texture on
           top (hasdetail: stormdrain2_nt), so a PS2 LOD picture alone would not match. Skipped when the game already shows the
           PS2 picture (texclash.py runs before). The PC's copy is used when it is the same picture and larger.
  WRONG, OWN, MODELS, FITTED, BRIGHTNESS  see each list. With a PC game also: enhmap_pictures.txt (GTASAtool texdb take, img uv).
  SHARPER  rows of which the PC or the PS2 has the same picture, larger. Checked again here: same picture, larger, else left alone.
Writes OUTDIR/texdb/..., OUTDIR/data/maps/... (only changed files) and OUTDIR/enhmap.csv."""
import collections, csv, itertools, os, re, shutil, struct, subprocess, sys, zipfile, zlib

OBJECTS = ("trdlamp01 trdpillar01 vgsedragon cj_metal_crate vgsn_constrbeam vgsn_constrbeam2 visagesign04").split()
LODS = ("lodagesign04 lodlypllr01_lvs lodmcprkin").split()
LOST = [("gta3", t, x) for t, x in (
    ("des_stownmain3", "duskyred_64"), ("des_airfieldhus", "quar_cranerail"), ("a51", "bluemetal"), ("a51", "sl_metalwalk"),
    ("hubint2", "ws_fuckedwin2"), ("sofybu", "specsm"), ("pierb_law2", "sancorn7"), ("cuntywire", "telewireslong2"),
    ("laealpha", "telewireslong"), ("casinoshops1", "vinesign1_law"), ("eastbeach2a_lae2", "gangsign1_lae"),
    ("idlewood46_lae", "vengardoor01_law"),
    # see-through on the PS2 and the PC; the PS3 has one row for them and a solid picture of the same name (or the other way round)
    ("des_boneyard", "ws_trainstationwin1"), ("bighangarsfxr", "ws_trainstationwin1"), ("station_sfse", "ws_trainstationwin1"),
    ("silicon2_sfse", "ws_trainstationwin1"), ("vegasshangar", "ws_trainstationwin1"), ("vgssairportcpark", "ws_trainstationwin1"),
    ("beafron2_law2", "bobo_law"), ("cunte_wires", "inwindow1shdw"), ("newhubgrg1_sfse", "ws_hubbeams2"), ("sfw_victemp2", "ws_chinagate"))]
# database, row, the game with the larger copy, its TXD
SHARPER = [
    ("gta3", "CJ_DarkWood", "PS2", "gta_brokentrees", "cj_darkwood"),
    ("gta3", "CJ_LAMPPOST1", "PS2", "cj_dfext", "cj_lamppost1"),
    ("gta3", "CJ_RUBBISH1", "PS2", "junkpiles", "cj_rubbish1"),
    ("gta3", "CJ_SCOR_DOOR", "PS2", "shop_doors", "cj_scor_door"),
    ("gta3", "CJ_SKIP2", "PC", "cj_street_props", "cj_skip2"),
    ("gta3", "CJ_tyre", "PS2", "junkpiles", "cj_tyre"),
    ("gta3", "GZ_vic7c", "PC", "vict_sfw", "gz_vic7c"),
    ("gta3", "GZ_vic7d", "PC", "vict_sfw", "gz_vic7d"),
    ("gta3", "cj_sheetmetal", "PS2", "junkpiles", "cj_sheetmetal"),
    ("gta3", "cl_cig", "PS2", "propbarstuff", "cl_cig"),
    ("gta3", "des_sherrifwall1", "PC", "ce_fact01", "des_sherrifwall1"),
    ("gta3", "desertstones256grass", "PC", "ce_ground14", "desertstones256grass"),
    ("gta3", "orange1", "PS2", "cuntwshopscs_t", "orange1"),
    ("gta3", "parking2plain", "PC", "sfn_roadssfn", "parking2plain"),
    ("gta3", "rooftiles1", "PS2", "cuntwbtxcs_t", "rooftiles1"),
    ("gta3", "shingles3", "PS2", "cuntwbtzzcs_t", "shingles3"),
    ("gta3", "sw_grass01", "PC", "ce_ground11", "sw_grass01"),
    ("gta_int", "CJ_DarkWood", "PS2", "cj_beds", "cj_darkwood"),
    ("gta_int", "CJ_LAMPPOST1", "PS2", "external", "cj_lamppost1"),
    ("gta_int", "CJ_MATRESS2", "PS2", "cj_s_beds", "cj_matress2"),
    ("gta_int", "cj_sheetmetal", "PS2", "cj_kitchen", "cj_sheetmetal"),
    ("gta_int", "kb_sofa5_256", "PS2", "mrk_couches2", "kb_sofa5_256"),
]
# rows the PC drew again without need, or mixed up, for every model that uses them: database, row, then where the PS2 has its picture
# (archive, TXD, texture). Checked one by one on their models (2026-12-24).
WRONG = [
    ("gta_int", "mp_apt1_pic2", "gta_int", "dr_gsbits", "mp_apt1_pic2"), ("gta_int", "mp_apt1_pic5", "gta_int", "dr_gsbits", "mp_apt1_pic5"),
    ("gta_int", "mp_apt1_pic6", "gta_int", "dr_gsbits", "mp_apt1_pic6"), ("gta_int", "mp_apt1_pic7", "gta_int", "dr_gsbits", "mp_apt1_pic7"),
    ("gta_int", "mp_apt1_pic8", "gta_int", "dr_gsbits", "mp_apt1_pic8"),           # views of San Andreas, now other photos
    ("gta3", "base5_1", "gta_int", "cj_banner2", "base5_1"), ("gta_int", "BASE5_1", "gta_int", "cj_banner2", "base5_1"),   # a square picture on a wide board
    ("gta3", "vendoor01_law", "gta3", "vegashse2", "vendoor01_law"),                # another door, with strips of wall in the picture
    ("gta3", "shutter01LA", "gta3", "glenpark6d_lae", "shutter01la"), ("gta3", "shutter02LA", "gta3", "chicano10_lae", "shutter02la"),
    ("gta3", "shutter03LA", "gta3", "glenpark1x_lae", "shutter03la"),               # the gangs' names were gone
    ("gta_int", "Bdup2_wallpaper", "gta_int", "bdupsnew", "bdup2_wallpaper"),
    ("gta3", "lasviper6", "gta3", "lahills_whisky", "lasviper6"),                   # an empty sign, square on a wide board
    ("gta_int", "bplasticsack", "gta_int", "dirtrack", "bplasticsack"),                      # a blue sheet, black since the PC
    ("gta_int", "ab_docbox", "gta_int", "paperchase_bits2", "ab_docbox"),                                # boxes, much whiter since the PC
    ("gta_int", "ab_tiles", "gta_int", "ab_abbatoir01", "ab_tiles"),      # tiles, only brighter since the PC
    ("gta_int", "ab_tileWall", "gta_int", "ab_abbatoir01", "ab_tilewall"),      # the wall with the same tiles
    ("gta_int", "nt_phone1", "gta_int", "estateprops", "nt_phone1"),                              # a telephone, darker and smaller since the PC
    ("gta_int", "shadow_wuzi_blak", "gta_int", "ab_wooziesshad", "shadow_wuzi_blak")]                            # blank on the phone and the PS3
# plants the phone version drew again, larger but in other colours. phoonsz looked at each one (2026-12-30): the large drawing stays and gets the colours of the
# original (the PC's picture, the same as the PS2's). Locustbra, oakleaf1 and oakleaf2 stay as they are on the PS3.
# Row, where the original is (TXD, texture), how: "match" for the same drawing (its colours point by point), "colour" for another one (the average of each channel),
# "leaves" the same for the leaves only: the wood has the original's colour already and would turn pink (phoonsz 2026-12-30).
PLANTS = {"gta3": [tuple(q.split()) for q in ("planta256_cityhall_tr_lan gta_tree_palm planta256 match", "trunk3 gta_tree_palm trunk3 match", "deadpalm01 lawnbush deadpalm01 match",
    "kbtree4_test kbplantssmz2 kbtree4_test colour", "cedar1 gtatreeshi7 cedar1 leaves", "weeelm tree2prc weeelm colour", "Elm_treegrn tree1prc elm_treegrn colour",
    "elmtreered tree1prc elmtreered colour", "sm_des_bush1 desn2_minestuff sm_des_bush1 colour", "sm_Agave_1 gta_procdesert sm_agave_1 colour",
    "sm_Agave_2 gta_deserttrees sm_agave_2 colour", "dead_agave lawnbush dead_agave colour")], "gta_int": []}
# rows whose picture is another row's of the game itself: the PC swapped the two walls; a railing got the solid metal
OWN = [("gta3", "hc_brickwall1", "hc_brickwall2"), ("gta3", "hc_brickwall2", "hc_brickwall1"), ("gta3", "des_facmetal_sfn_office", "des_facmetal")]
# models the PC joined two textures in: the PS2 one has the same triangles and keeps them apart
MODELS = {"gta3": ["boatoffice_sfn"]}
# trees the phone version drew again: another shape, a palm that became a leafy tree, trunks away from their place. The PS2's and the PC's
# are the same mesh; it comes back with the light of the PS2 and the textures the PS3 has.
TREES = ("veg_palm04 sm_bevhiltree sm_veg_tree6 sm_veg_tree4 veg_palm02 veg_palmbig14 new_bushtest sm_bushytree tree_hipoly04 sm_bevhiltreepv "
         "veg_treea1 sm_bush_small_1 sjmpalmbigpv elmwee_hism veg_bevtree1 tree_hipoly07 veg_palmkb13 veg_bevtree2 locust_hi elmwee_hi "
         "tree_hipoly10 sjmpalmtall vgs_palmvtall").split()
MODELS["gta3"] += TREES
# hidden by the phone version: placed where the PS2 has them, but their points lie up to 3 km lower, under the ground. The wires the lanterns
# of the Four Dragons hang from; the light of the floodlights of a building site at night; the layers of rock and earth over the ground of the
# countryside (3 cm above it, as the layers the PS3 kept); the shadows in four safe houses.
BURIED = {"gta3": ("triadwires vgsecnstrct09 vgsecnstrct11 vgsecnstrct13 vgsecnstrct15 "
    "xxxxxxtra xxxover xoverlaymap10 xxxtra2 xxovr2 xoverlaymap09 xoverlaymap07 rockovergay xoverlaymap08 xxxzc "
    "xoverlaymap07b xxxza xxxe xxxxxxxxa xoverlaymap02 xoverlaymap13 xoverlay_rock xoverlaymap03 cn2_detail01 xxxd "
    "xoverlaymap06 xoverlaymap05 xoverelaya xxxc01 dirtover").split(),
    "gta_int": "sweetshadows svsfmdshadflr1 svlamidshad lamidshadfloor".split()}
for _db, _names in BURIED.items():
    MODELS.setdefault(_db, []).extend(_names)
# the floodlights of the building sites of San Fierro, with the PS2's light at night, which the phone version's do not have
MODELS["gta3"].append("ws_floodbeams")
# layers and beams that fade by the alpha of their points. The PS3 blends a ready-made model only when the row of its picture says so (EBOOT 0xce4c4 clears
# the mark "points with alpha"), and the ground's own pictures do not: these models ask for a copy of the row that does.
FADING = {"gta3": {
    "white": "vgsecnstrct09 vgsecnstrct11 vgsecnstrct13 vgsecnstrct15",
    "des_dirt1": "cn2_detail01", "grasstype10": "dirtover", "rocktq128_dirt": "dirtover", "stones256": "dirtover", "rocktq128": "rockovergay",
    "cw2_mountdirt": "xoverelaya", "grasstype4": "xoverelaya", "sw_stones": "xoverelaya",
    "cw2_mounttrailblank": "xoverlaymap02 xoverlaymap03 xoverlaymap05 xoverlaymap06 xoverlaymap13",
    "rock_country128": "xoverlay_rock xoverlaymap07 xoverlaymap07b xoverlaymap08 xoverlaymap09 xoverlaymap10 xxovr2 xxxc01 xxxd xxxe xxxover xxxtra2 xxxxxxtra xxxxxxxxa"},
    "gta_int": {}}
# the lights of the Pleasure Domes: the PC version took the moving circles and beams out of the model and drew some of the beams again, standing still
# and with another picture, as a model of its own (pdomecones, at the same place). That one gets the PS2's circles and beams instead, so nothing is there
# twice and the game's own room stays as it is: model -> (the PS2's model, its materials).
CARRY = {"gta3": {}, "gta_int": {"pdomecones": ("pleasure-dl", ("ab_circles", "ab_volumelight"))}}
MODELS["gta_int"] += CARRY["gta_int"]
LOST += [("gta_int", "pleas_dome", "ab_circles"), ("gta_int", "pleas_dome", "ab_volumelight")]
# pictures two of them lost with it: soft shadows, which must not be cut off at a fixed transparency (noalphatest, as their sisters have it)
LOST += [("gta_int", "savesfmid", "andydark"), ("gta_int", "vgsvmdshad", "andydark2")]
SOFT = ("andydark",)
# pictures no database of the phone version has at all, so the game draws the surface plain: the steel lattice under the two bridges of the storm drain by
# Grove Street, on two signs in the desert and on the television studio; lit windows by night (only the PS2 has those). Found by looking for every picture a placed
# model asks for (2026-12-30): 88 are missing, the other 86 are missing on the PS2 and the PC too.
LOST += [("gta3", "stormd_fill", "sw_metalgate1"), ("gta3", "des_stownstrip1", "sw_metalgate1"), ("gta3", "tvstudio_law2", "sw_metalgate1"),
         ("gta3", "nitelites_lae2", "nitwin01_la_m")]
# lattices and glass the PC filled in, on the same surfaces: the frames of the sign in the Pleasure Domes, frames and nets in the cargo plane, a sheet with holes, the
# glass of showers. Found by looking for pictures with holes on the PS2 and none here (2026-12-30). Left as the PC drew them again: the lights round the palms of Las Venturas
# (vgsn_rope); the other panes of cj_frame_glass, whose models are half see-through themselves.
HOLES = [("gta_int", "pleas_dome", "gen_crain_mast"), ("gta_int", "ab_cargo_int", "metal_frame"), ("gta_int", "maint1", "cj_sheet2holes"), ("gta_int", "cj_bathroom", "cj_frame_glass")]      # the PC's own picture is the filled one: never taken
LOST += HOLES
# the same picture with its holes, larger, that the game has in another database under this name
LARGER_HERE = {("gta_int", "pleas_dome", "gen_crain_mast"): ("gta3", "Gen_Crain_Mast")}
# so faint that the game would throw every point of them away (it leaves out what is less than a fifth there): the circles are 18 % there, the beams up to 20 %.
# They were in the model since 1.5.0, but nobody could see them
FAINT = ("ab_circles",)
FADING["gta_int"]["ab_volumelight"] = "pdomecones"
# twelve iron brackets under a balcony of the Pleasure Domes
MODELS["gta_int"].append("pleasure-mid")
# moving pictures the PC version broke; the PS2's movement goes into the game's own model. The wheel of fortune sign of the Four Dragons lost its
# turn (every angle 0), the Visage sign its whole movement; the others stand still for most of 8.7 s (their time line got a last frame far behind) or
# are cut short: lights and dragons' ceiling, the bubbles of the aquarium, the televisions.
MOVING = {"gta3": ["visagesign04"], "gta_int": "triad_neon triad_main triad_main3 tr_man_glass chinafurn1 chinafurn2".split()}
# 2d effects (texts on signs, lights, smoke, places for people and cover) as on the PS2: the PC version wrote other texts on the signs of the
# Come-A-Lot and the Four Dragons, on one side only; the phone version lost all effects of the other twelve models, which the PC still has:
# a street sign, 32 lights round the Buddha of the Four Dragons, 8 in Woozie's room, an entrance, stations...
EFFECTS = {"gta3": ("exclbrsign01_lvs triadcasign_lvs lae2_roads17 compfukhouse3 las2stripbar1 manns03_lawn railtunn01_lawn stolenbuilds08 "
                    "unmainstat_las vegaswtrainstat nt_aircon1dbl").split(), "gta_int": "ab_woozies01 triad_buddha01 veg_pol_main2".split()}
# a tree that stands up to 4 m from its PS2 place for no reason goes back there
REPLANT = ["veg_bevtree1"]
# trees the PC dropped without putting anything else there: stream IPL of the PS2, number of the placement, model. The other 17 places that
# differ stay the PC's, which repaired them (trunks in a wall, a hedge or a railing, firs in the air, palms through a sign) or planted
# another kind of tree instead.
MISSING = [("lae2_stream6.ipl", 25, "new_bushtest"), ("law_stream4.ipl", 9, "veg_palm02"),
           ("law2_stream1.ipl", 158, "veg_palm04"), ("law2_stream1.ipl", 166, "veg_palm04")]
# the PC's drawing with the average brightness ("light") or colour ("colour") of the PS2's: one factor for the picture, or one a
# channel. "match": the PS2's colours all over the picture, by the one linear map from the PC's to the PS2's three colours that
# leaves the least difference; for the same drawing in several colours. "paint": the same with a map of its own around every pixel, for a picture that the PC
# left grey. For those that the PC made so much brighter or darker that they no longer fit what is beside them.
FITTED = [
    ("gta3", "shopface06_law", "melrose17_lawn", "shopface06_law", "paint"),      # an orange shop front, grey since the PC
    ("gta3", "ws_hippy2", "hashblock1_sfs", "ws_hippy2", "paint"),      # a figure that lost its colours
    ("gta3", "fredwall2_LAwN", "sunrise04_lawn", "fredwall2_lawn", "match"),      # blue columns, yellow since the PC
    ("gta_int", "ab_carpethexi", "pleas_dome", "ab_carpethexi", "match"),      # a carpet, much stronger since the PC
    ("gta3", "strpclb1_LAe", "gangblok1_lae2", "strpclb1_lae", "match"),      # purple, pink since the PC
    ("gta3", "strpclb3_LAe", "gangblok1_lae2", "strpclb3_lae", "match"),      # the same building
    ("gta_int", "ab_lipSofa", "pdome_extras", "ab_lipsofa", "match"),                       # a dark red sofa, bright red since the PC
    ("gta3", "Upt_Fence_Mesh_a51_detailstuff", "a51_detailstuff", "upt_fence_mesh", "ps3"),      # the PS3's larger drawing with the PC's brightness
    ("gta3", "Grass_path_law", "sw_poorhouse", "grass_path_law", "light"),
    ("gta3", "rufwaldock1", "indust_lax", "rufwaldock1", "light"),
    ("gta3", "sfe_arch2", "sfe_park1", "sfe_arch2", "colour"),
    ("gta_int", "CJ_cammonet", "cj_ammo_net", "cj_cammonet", "light"),
    ("gta3", "vgntext1_256", "vgnfremnt2", "vgntext1_256", "light"),
]
# row=TXD/texture: the same picture as the PC's and the PS2's, made brighter (or darker) for the phone; the PC's copy, of the same size
BRIGHTNESS = {
    "gta3": """Bio_64=sw_well1/bio_64|CJ_WOOD1=apsecurity_sfxrf/cj_wood1|CJ_fire=hubprops2_sfse/cj_fire|
        GenScaffoldWood_lod=vegaselod3/genscaffoldwood_lod|LAnbuilding2LOD=lanlod/lanbuilding2lod|LODA05_b=lod2_sfe/loda05_b|
        LODA05_c=lod2_sfe/loda05_c|LODA05_f=lod2_sfe/loda05_f|LODA07_b=lod3_sfe/loda07_b|LODA15_a=lod7_sfe/loda15_a|LODA16_d=lod7_sfe/loda16_d|
        LODA18_a=lod5_sfe/loda18_a|LODA20_b=lod3_sfe/loda20_b|LODA20_c=lod3_sfe/loda20_c|LODA26_d=lod3_sfe/loda26_d|LODA27_d=lod2_sfe/loda27_d|
        LODA28_g=lod5_sfe/loda28_g|LODA29_a=lod5_sfe/loda29_a|LODA35_b=lod6_sfe/loda35_b|LODA35_c=lod6_sfe/loda35_c|LODA42_d=lod6_sfe/loda42_d|
        LODA63_a=lod3_sfe/loda63_a|LODSFSbeach4=lod_sfs1/lodsfsbeach4|LOD_CMtempobj_SFS02=lod_sfs4/lod_cmtempobj_sfs02|
        LOD_blahblah4=lod_sfs4/lod_blahblah4|LOD_cn_stown1=lod_countryn/lod_cn_stown1|LOD_demolish4=lod_dem_sfxrf/lod_demolish4|
        LOD_demolish5=lod_dem_sfxrf/lod_demolish5|LOD_queens2_SFS=lod_sfs3/lod_queens2_sfs|LOD_yetmore1=lod_sfs3/lod_yetmore1|
        LOD_yetmore2=lod_sfs3/lod_yetmore2|LODelbits_Sfe07b=lod2_sfe/lodelbits_sfe07b|LODhashblock1_08_cmSFS01_c=lod_sfs4/lodhashblock1_08_cmsfs01_c|
        LODhashblock1_10_SFS01cma=lod_sfs4/lodhashblock1_10_sfs01cma|LODhashblock1_10_SFScmb=lod_sfs4/lodhashblock1_10_sfscmb|
        LODsfshoppie6a_CM04=lod_sfs4/lodsfshoppie6a_cm04|LODshop2_SFS_a=lod_sfs3/lodshop2_sfs_a|LODshop2_SFS_d=lod_sfs3/lodshop2_sfs_d|
        Lombard_door1=slapart01sfe/lombard_door1|MelBlok09_lod=lodlawnsmall/melblok09_lod|SF063LOD=lod_sfs3/sf063lod|
        SanClifft04b_lod=welod_law2/sanclifft04b_lod|Slamvan92chain=slamvan/slamvan92chain|Tar_1linefreewy=des_sw/tar_1linefreewy|
        Tar_freewyleft=des_ne/tar_freewyleft|Was_crush=ground3_las2/was_crush|airvent2_128=sfe_spray1/airvent2_128|ammo_bx=cr_boxes/ammo_bx|
        archsign_lod=laeast2_lodx/archsign_lod|artict2stones128=artict2/artict2stones128|autosign_lae2=eastls4_lae2/autosign_lae2|
        ballywall03_lod=vegaselod1/ballywall03_lod|ballywall04_lod=vegaselod1/ballywall04_lod|ballywall05_lod=vegaselod1/ballywall05_lod|
        beachblok1_lod=laeast2_lod/beachblok1_lod|beachblok5_lod=laeast2_lod/beachblok5_lod|beigeledge=haight1_sfs/beigeledge|
        bigblok_lod=laeast2_lod/bigblok_lod|bluebuildsfse=lod_sfse3/bluebuildsfse|bluesfsealod=lod_sfse3/bluesfsealod|
        brownybuildlod=lod_sfse3/brownybuildlod|buccaneer92wheel64=buccanee/buccaneer92wheel64|bulletbelt=minigx/bulletbelt|
        burger_lod=lod_a_law/burger_lod|camera2=camera/camera2|casinoawn1_128n=vegasnlod2/casinoawn1_128n|
        casinoblock5a_lod=vegasnlod2/casinoblock5a_lod|ciggy=ciggyx/ciggy|circirctex2_64=vgncircir/circirctex2_64|
        circusconstruct05c_lod=vegasnlod1/circusconstruct05c_lod|cliffmid1=cuntrock/cliffmid1|comptroof3=comedhos1_la/comptroof3|
        comptwindo4=hillhousex2_us/comptwindo4|copshop5=ggatepark/copshop5|corporate3greenb_lod=lodvgsslod/corporate3greenb_lod|
        courthse_vgnc_lod=vegasnlod4/courthse_vgnc_lod|cs_rockdetail2=vinewood01_lahills/cs_rockdetail2|csrspalace02_lod=vegaselod1/csrspalace02_lod|
        ct_fruit=ct_stabx/ct_fruit|ct_hole=cemenx/ct_hole|cunts_ammun_LOD=cs_lod_town/cunts_ammun_lod|
        cw2_photoblock01_LOD=cs_lod_town/cw2_photoblock01_lod|cxrf_refbldg1=lod_cxref/cxrf_refbldg1|dam_panel=des_wdam/dam_panel|
        dam_terazzo=dam_genroom/dam_terazzo|desn_fuelpay_LOD=lod_countryn/desn_fuelpay_lod|doc_shedbig30_LOD=ce_lod_02/doc_shedbig30_lod|
        doc_shedroof_LOD=ce_lod_02/doc_shedroof_lod|dt_cops_US_flag=hosbibalsfw/dt_cops_us_flag|eld_box2_law=sunrise10_lawn/eld_box2_law|
        fivewins_law=santamonhus1/fivewins_law|forestfloorblend_cs_mountain=cs_mountain/forestfloorblend|fortclub_5=fort_sfw/fortclub_5|
        fortclub_6=fort_sfw/fortclub_6|fortclub_7=fort_sfw/fortclub_7|gaz22_law1LOD=lod_a_law/gaz22_law1lod|gaz22_law2LOD=lod_a_law/gaz22_law2lod|
        glasses2_law=law_beach2/glasses2_law|grasstype10_rail=railwaycuntw/grasstype10_rail|greybrnlodsfse=lod_sfse3/greybrnlodsfse|
        greybuildsfselod=lod_sfse3/greybuildsfselod|greystones01_128=vegassland62/greystones01_128|gun_chainsaw2=chnsaw/gun_chainsaw2|
        gun_chrome_shot2=chromegun/gun_chrome_shot2|gun_mp5_LONG2=mp5lng/gun_mp5_long2|gun_rocket_launcher=missile/gun_rocket_launcher|
        gun_trigs_16col=shotgspa/gun_trigs_16col|ham_radio=mp_ranchcut/ham_radio|hangplant1_sf=sfxref/hangplant1_sf|helix2_sfe=bigwhitesfe/helix2_sfe|
        hotel02_LAw2LOD=ealod_law2/hotel02_law2lod|ja_marketsgnlae2=eastls4_lae2/ja_marketsgnlae2|japlazalaw_lod=lod_a_law/japlazalaw_lod|
        junk_tv2=dynjunk/junk_tv2|junk_tyre=junk/junk_tyre|kmb_chip1=kmb_atmx/kmb_chip1|ladukfeen1=lahillshilhs1z/ladukfeen1|
        lan2LODbuild11=lod_lan2/lan2lodbuild11|lan2LODbuild16=lod_lan2/lan2lodbuild16|lan2LODbuild17=lodhuge_lan2/lan2lodbuild17|
        lanLODbuild11b=lanlod/lanlodbuild11b|lanLODbuild16=lanlod/lanlodbuild16|lanLODbuild18=lanlod/lanlodbuild18|lanLODbuild19=lanlod/lanlodbuild19|
        lanLODbuild21=lanlod/lanlodbuild21|lanLODbuild29=lanlod/lanlodbuild29|lansjmlod4=lanlod/lansjmlod4|las2_block13=lod_las2/las2_block13|
        las2_block2=lod_las2/las2_block2|las2_block6=lod_las2/las2_block6|las2_lod13=lod_las2/las2_lod13|lawnblkarseLOD=lodlawnsmall/lawnblkarselod|
        lawnstrip1lod=lodlawnsmall/lawnstrip1lod|lawshopfrntalod=lod_a_law/lawshopfrntalod|laxrf_dckcanpy=lod_laxrf/laxrf_dckcanpy|
        lod_cn2_rosmot02=lod_cn2_stown/lod_cn2_rosmot02|lod_mint1=lod_sfs2/lod_mint1|lod_queenapt01=lod_sfs3/lod_queenapt01|
        lod_queenapt04=lod_sfs3/lod_queenapt04|lod_queenapt06=lod_sfs3/lod_queenapt06|lod_queenapt07=lod_sfs3/lod_queenapt07|
        lod_queenapt10=lod_sfs3/lod_queenapt10|lod_queenapt12=lod_sfs3/lod_queenapt12|lod_queenapt13=lod_sfs3/lod_queenapt13|
        lod_queenapt16=lod_sfs3/lod_queenapt16|lod_queenapt19=lod_sfs3/lod_queenapt19|lod_queenapt22=lod_sfs3/lod_queenapt22|
        lod_queenshop2=lod_sfs3/lod_queenshop2|lod_queenshop3=lod_sfs3/lod_queenshop3|lod_queenshop4=lod_sfs3/lod_queenshop4|
        lod_queenshop5=lod_sfs3/lod_queenshop5|lod_queenshop6=lod_sfs3/lod_queenshop6|lod_queenshop8=lod_sfs3/lod_queenshop8|
        lod_queenshop9=lod_sfs3/lod_queenshop9|lod_weemineb=lod_countn2/lod_weemineb|lodlastst1=lod3_las/lodlastst1|lodqueens2=lod_sfs3/lodqueens2|
        lodsfsebrnred=lod_sfse3/lodsfsebrnred|longblok1_lod=laeast2_lod/longblok1_lod|longmultiblksfselod=lod_sfse3/longmultiblksfselod|
        longthinbuildlodsfse=lod_sfse3/longthinbuildlodsfse|magnetY=magnetx/magnety|melrbr01_law=sunsetbittyu/melrbr01_law|
        mp_gimp_oilfloor=ce_terminal/mp_gimp_oilfloor|neon04_LAwN=sunstr_lawn/neon04_lawn|newall16white=vgssairport/newall16white|
        northwood3_128=woodpillar01_lvs/northwood3_128|northwood3_64=ws_jetty_sfx/northwood3_64|ornatesfse1lod=lod_sfse/ornatesfse1lod|
        ornatesfse2lod=lod_sfse/ornatesfse2lod|panel2_64a=sfe_spray1/panel2_64a|phoenix92wheel64=phoenix/phoenix92wheel64|
        pinkylodsfse=lod_sfse3/pinkylodsfse|postcards_law=cunte_gas01/postcards_law|rock_country128_cuntrockcs_t=cuntrockcs_t/rock_country128|
        rocktbrn128LOD=lod_countryn/rocktbrn128lod|rodeo01LAw2_LOD=welod_law2/rodeo01law2_lod|rodeo01dLAw2_LOD=ealod_law2/rodeo01dlaw2_lod|
        rodeo04cLAw2_LOD=ealod_law2/rodeo04claw2_lod|rodwall09_LAw2=sunset01_law2/rodwall09_law2|saintLAWN_lod=lodlawnsmall/saintlawn_lod|
        salogo64=icons4/salogo64|sanflodbuilsfe=lod_sfse3/sanflodbuilsfe|savanna92grill32=savanna/savanna92grill32|
        sfxref_aircon4=sfxref/sfxref_aircon4|shutter04LA=glenpark6d_lae/shutter04la|shuttersb=arprtxxref_las/shuttersb|sjmloda2=lod3_las/sjmloda2|
        sjmloda3=lod3_las/sjmloda3|sjmloda8=lod3_las/sjmloda8|sjmndukwal2=docks_las2/sjmndukwal2|sjmndukwal3=lasxrefdock/sjmndukwal3|
        sky2b_LAwNLOD=lodlawnsmall/sky2b_lawnlod|skylight_meshed=moregenroofstuff/skylight_meshed|sl_fudstore2=oldshops_las/sl_fudstore2|
        sm_josh_bark=gta_deserttrees/sm_josh_bark|sm_quarry_conv_belt=des_quarrybits/sm_quarry_conv_belt|solar_panel_1=moregenroofstuff/solar_panel_1|
        sprasgnlanw_lod=lodlawnsmall/sprasgnlanw_lod|sprunk_factR_LOD=ce_lod_03/sprunk_factr_lod|stainwin_law=presidio01_sfn/stainwin_law|
        stretch92grill=stretch/stretch92grill|suns18bLAwN_LOD=lodlawnsmall/suns18blawn_lod|suns22bLAwN_LOD=lodlawnsmall/suns22blawn_lod|
        suns4LAw2_LOD=welod_law2/suns4law2_lod|sw_brick04=cuntwf/sw_brick04|sw_gasso2=sw_roadgas/sw_gasso2|sw_wallbrick_01=bistro/sw_wallbrick_01|
        telepole2128=mtbfencecs_t/telepole2128|towaway=eastbeach2a_lae2/towaway|tramstation1_sfw=tramstatsfw/tramstation1_sfw|
        tramstation3_sfw=tramstatsfw/tramstation3_sfw|trash=dyn_trash/trash|utility92wheel64=burrito/burrito92wheel64|
        vegasNclub1_lod=vegasnlod4/vegasnclub1_lod|vegaspalm01_128=gta_tree_palm/vegaspalm01_128|vegastemp1a_lod=vegasnlod4/vegastemp1a_lod|
        vgn_ground14_lod=vegasnlod4/vgn_ground14_lod|vgngewall2_256=vgngebuild/vgngewall2_256|vgnlowbuild238b_lod=vegasnlod4/vgnlowbuild238b_lod|
        vgsNbuild07d_lod=vegasnlod1/vgsnbuild07d_lod|vgsSpltshanger02_lod=lodvgsslod01/vgsspltshanger02_lod|
        vgschurchdoor01_128=vgsschurch/vgschurchdoor01_128|vgsgnhotel01a_lod=vegaselod3/vgsgnhotel01a_lod|
        vgsgnhotel02_lod=vegaselod3/vgsgnhotel02_lod|vrock_lod=vegasnlod4/vrock_lod|vrockcafea_lod=vegasnlod4/vrockcafea_lod|
        wattsstax2_LAe=lae2tempshit/wattsstax2_lae|whisk5=lahills_whisky/whisk5|whiterlodsfse=lod_sfse3/whiterlodsfse|
        woodroof01_lod=lodvegashse5/woodroof01_lod|ws_carpark3_shamcpark=shamcpark/ws_carpark3|wtown_shops_LOD=cs_lod_town/wtown_shops_lod|
        yellowbuildsfselod=lod_sfse3/yellowbuildsfselod|""",
    "gta_int": """Bdup2_Ttop2=bdupsfurn/bdup2_ttop2|Bdup_Ashtray=lee_bdupsflat/bdup_ashtray|Bdup_Crack=lee_bdupsflat/bdup_crack|
        Bdup_Pizza=lee_bdupsflat/bdup_pizza|Bow_bar_cooler_upr=whore_furn/bow_bar_cooler_upr|CJ_PAINTING17=picture_frame/cj_painting17|
        CJ_bed1=cjtemp/cj_bed1|CJ_fire=proc_rub/cj_fire|HS2_2Wall4=genhotelsave/hs2_2wall4|HS2_3Wall1=vghsb3int2/hs2_3wall1|
        HS4_Wall7=vghsb3int2/hs4_wall7|HS4_Wall8=vghsb3int2/hs4_wall8|ah_posmarskirt=sfmansion1/ah_posmarskirt|barrier=road/barrier|
        carp01S=ab_mafiasuitea/carp01s|cd_tex1=dr_gsnew/cd_tex1|chin_carp3=triad_main/chin_carp3|cl_seat2temp=castable/cl_seat2temp|
        deck_cards=kbblackjack/deck_cards|dt_office_roof=ab_wooziea/dt_office_roof|gun_chainsaw2=sexdetail/gun_chainsaw2|
        hospital_wall2_lasmall2int2=lasmall2int2/hospital_wall2|kbtree3_test=plants/kbtree3_test|knobs01=dr_gsmix/knobs01|
        light_full=ab_wooziea/light_full|marblebox=casino_props/marblebox|mixingdesk01=dr_gsmix/mixingdesk01|mixingdesk05=dr_gsmix/mixingdesk05|
        mixingdesk09=dr_gsmix/mixingdesk09|mp_apt1_frame4=dr_gsbits/mp_apt1_frame4|mp_bobbie_pompom=gf2/mp_bobbie_pompom|
        mp_bobbie_pompom1=gf2/mp_bobbie_pompom1|mp_gimp_basewall=gf6/mp_gimp_basewall|mp_gimp_oilfloor=mp_policesf/mp_gun_dirt|
        mp_gs_carpet=dr_gsnew/mp_gs_carpet|mp_tat_tats1=int_tatoo/mp_tat_tats1|northwood3_128=svcunthoose/northwood3_128|
        panel2_64a=genintintcarint3/panel2_64a|rock_country128=kickstart/rock_country128|roul_slotbit3=kbroul2/roul_slotbit3|
        sh_tins1=new_cabinets2/sh_tins1|shelf4=shop_shelf1/shelf4|shelf5=shop_shelf1/shelf5|shelf6=shop_shelf1/shelf6|shelf8=shop_shelf1/shelf8|
        sm_rock2_desert=kickstart/sm_rock2_desert|tatoo_chair3=inttattoobits/tatoo_chair3|telepole2128=kickstart/telepole2128|wall6=carls_kit1/wall6|""",
}
DIFFERENT, SAME, LONGEST = 10.0, 10.0, 31

args = [a for a in sys.argv[1:] if not a.startswith("--")]
tool = None
if "--gtatool" in sys.argv:
    tool = sys.argv[sys.argv.index("--gtatool") + 1]
    args.remove(tool)
if len(args) not in (3, 4):
    sys.exit(__doc__)
usrdir, out, ps2_root = args[:3]
pc_root = args[3] if len(args) == 4 else None
tool = tool or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "gtatool", "dist", "GTASAtool.exe")
work = os.path.join(out, "_work")
shutil.rmtree(work, ignore_errors=True)
os.makedirs(work)
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
report = []


def find(root, rel):
    here = root
    for part in rel.split("/"):
        hit = [n for n in os.listdir(here) if n.lower() == part.lower()] if here and os.path.isdir(here) else []
        if not hit:
            return None
        here = os.path.join(here, hit[0])
    return here


def gt(*a, ok=(0, 1)):
    r = subprocess.run([tool] + list(a), capture_output=True, text=True, errors="replace", creationflags=NOWIN)
    if r.returncode not in ok:
        raise SystemExit("GTASAtool %s failed:\n%s" % (" ".join(a[:2]), (r.stdout + r.stderr)[-1500:]))
    return r


ONLY = "OUTDIR [TXD...] [--rows" in gt(ok=(0, 1, 2)).stdout                 # GTASAtool 1.4.4: txd export of single textures


def same(src, dest):
    """dest = src without writing it again where the disk can do that; neither is written to afterwards, only put in the place of another"""
    if os.path.exists(dest):
        os.remove(dest)
    try:
        os.link(src, dest)
    except OSError:
        shutil.copy(src, dest)


def equal(a, b):
    """the same bytes in both files?"""
    if os.path.getsize(a) != os.path.getsize(b):
        return False
    with open(a, "rb") as f, open(b, "rb") as g:
        while True:
            p, q = f.read(1 << 22), g.read(1 << 22)
            if p != q:
                return False
            if not p:
                return True


class Game:
    """The PS3 game: mods/ first, then the .obb archives."""
    def __init__(self):
        self.zips = [zipfile.ZipFile(os.path.join(usrdir, f)) for f in sorted(os.listdir(usrdir)) if f.lower().endswith(".obb")]
        self.names = {}
        for z in self.zips:
            for n in z.namelist():
                self.names.setdefault(n.lower(), (z, n))

    def file(self, rel):
        """a local file with the content of rel (not to be written to)"""
        m = find(os.path.join(usrdir, "mods"), rel)
        if m and os.path.isfile(m):
            return m
        z, n = self.names[rel.lower()]
        dest = os.path.join(work, "game", *n.split("/"))
        if not os.path.isfile(dest):
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with z.open(n) as s, open(dest, "wb") as f:
                shutil.copyfileobj(s, f, 1 << 20)
        return dest

    def spelled(self, rel):
        return self.names[rel.lower()][1] if rel.lower() in self.names else rel

    def ides(self):
        """[text] of the IDE files, in the order the game reads them"""
        order = []
        for dat in ("data/default.dat", "data/gta.dat"):
            for l in open(self.file(dat), encoding="latin1"):
                t = l.split("#")[0].split()
                if len(t) > 1 and t[0].upper() == "IDE":
                    order.append(t[1].replace("\\", "/").lower())
        return [open(self.file(r), encoding="latin1").read() for r in order]


def models(texts):
    """{model: id}, {TXD in lower case: as its first line writes it}, {TXD: models}"""
    ids, spelled, of = {}, {}, collections.defaultdict(set)
    for text in texts:
        sec = None
        for line in text.splitlines():
            f = [x.strip() for x in line.split("#")[0].split(",")]
            if len(f) == 1:
                sec = f[0].lower() or sec
            elif sec in ("objs", "tobj", "anim", "weap", "hier", "cars", "peds") and len(f) > 2:
                ids[f[1].lower()] = int(f[0])
                spelled.setdefault(f[2].lower(), f[2])
                of[f[2].lower()].add(f[1].lower())
            elif sec == "txdp":
                for x in f[:2]:
                    spelled.setdefault(x.lower(), x)
    return ids, spelled, of


def entries(path):
    """{name in lower case: (name, first byte, size)} of an IMG"""
    with open(path, "rb") as f:
        head = f.read(8)
        assert head[:4] == b"VER2", path
        table = f.read(32 * struct.unpack("<I", head[4:])[0])
    got = {}
    for i in range(0, len(table), 32):
        at, size, _, name = struct.unpack_from("<IHH24s", table, i)
        name = name.split(b"\0")[0].decode("latin1")
        got.setdefault(name.lower(), (name, at * 2048, size * 2048))
    return got


def read(path, entry):
    with open(path, "rb") as f:
        f.seek(entry[1])
        return f.read(entry[2])


INST = struct.Struct("<7f3i")                  # position, rotation, model, interior and flags, index of the LOD


def binary(b):
    count, = struct.unpack_from("<I", b, 4)
    at, = struct.unpack_from("<I", b, 28)
    return [INST.unpack_from(b, at + 40 * i) for i in range(count)]


def with_instances(b, change, add):
    """a binary IPL with the placements of change replaced ({index: placement}) and add put after the last one"""
    count, = struct.unpack_from("<I", b, 4)
    at, = struct.unpack_from("<I", b, 28)
    cars, first = struct.unpack_from("<I", b, 20)[0], struct.unpack_from("<I", b, 60)[0]
    others = [struct.unpack_from("<I", b, k)[0] for k in (8, 12, 16, 24)]
    end = at + 40 * count
    if at != 76 or any(others) or cars and first != end:
        raise SystemExit("a stream IPL is laid out in a way this script does not know")
    body = bytearray(b[:end])
    for i, v in change.items():
        INST.pack_into(body, at + 40 * i, *v)
    body += b"".join(INST.pack(*v) for v in add)
    struct.pack_into("<I", body, 4, count + len(add))
    if cars:
        struct.pack_into("<I", body, 60, len(body))
        body += b[first:first + 48 * cars]
    return bytes(body)


def text_instances(text):
    """[fields] of the inst section of a text IPL"""
    got, on = [], False
    for line in text.splitlines():
        t = line.split("#")[0].strip()
        if t.lower() == "inst":
            on = True
        elif t.lower() == "end":
            on = False
        elif on and t:
            got.append([x.strip() for x in t.split(",")])
    return got


def near(a, b, limit=1.0):
    return sum((p - q) ** 2 for p, q in zip(a[:3], b[:3])) <= limit * limit


def with_movement(own, theirs):
    """the model `own` with the UV animation of `theirs` (its dictionary, chunk 0x2B before the clump), under the name the material of `own` asks for"""
    def top(b):
        at = 0
        while at + 12 <= len(b) and struct.unpack_from("<I", b, at)[0] in (0x2B, 0x10):
            kind, size = struct.unpack_from("<2I", b, at)
            yield kind, at, at + 12 + size
            at += 12 + size
    old, new = {k: (i, j) for k, i, j in top(own)}, {k: (i, j) for k, i, j in top(theirs)}
    moves = bytearray(theirs[new[0x2B][0]:new[0x2B][1]])
    asked = [own[m.end():m.end() + 32] for m in re.finditer(rb"\x35\x01\0\0.{8}\x01\0\0\0.{8}\x01\0\0\0", own, re.S)]
    first = [m.start() for m in re.finditer(rb"\x1b\0\0\0.{8}\0\x01\0\0\xc1\x01\0\0", bytes(moves), re.S)]
    if len(asked) != 1 or len(first) != 1:
        raise SystemExit("a model with one movement was expected, found %d and %d" % (len(asked), len(first)))
    at = first[0] + 12 + 24                    # version, type, frames, flags, duration, one word; then the name, 32 bytes
    moves[at:at + 32] = asked[0]
    return bytes(moves) + own[old[0x10][0]:]


def with_effects(own, theirs):
    """the model `own` with the 2d effects (chunk 0x253F2F8 of the geometry's extension) of `theirs`. The sizes in a phone model leave out part of the
    native vertices, so the parts are found by their headers and every size round the chunk changes by the difference."""
    def headers(b, kind):
        return [m.start() for m in re.finditer(re.escape(struct.pack("<I", kind)) + rb".{4}\xff\xff\x03\x18", b, re.S)]
    size = lambda b, at: struct.unpack_from("<I", b, at + 4)[0]
    source = [k for k in headers(theirs, 0x253F2F8) if theirs[k + 12 + size(theirs, k):][:4] == b"\x14\0\0\0"]          # the last part of the geometry; one file has an old copy among its vertices
    clump = headers(own, 0x10)[0]
    pieces = [next(k for k in headers(own, kind) if k > clump) for kind in (0x1A, 0x0F)]
    end = pieces[1] + 12 + size(own, pieces[1])
    ext = [k for k in headers(own, 3) if k > pieces[1] and k + 12 + size(own, k) == end]
    after = [k for k in headers(own, 0x14) if k > pieces[1] and size(own, k) < 200 and own[k + 12:k + 16] == b"\1\0\0\0"]
    mine = headers(own, 0x253F2F8)
    if len(source) != 1 or len(ext) != 1 or len(after) != 1 or len(mine) > 1:
        raise SystemExit("the effects of a model are laid out in a way this script does not know")
    new = theirs[source[0]:source[0] + 12 + size(theirs, source[0])]
    at, stop = (mine[0], mine[0] + 12 + size(own, mine[0])) if mine else (after[0], after[0])
    if stop > after[0]:
        raise SystemExit("the effects of a model reach past its geometry")
    out = bytearray(own[:at] + new + own[stop:])
    for k in (clump, *pieces, ext[0]):
        struct.pack_into("<I", out, k + 4, size(own, k) + len(new) - (stop - at))
    return bytes(out)


def with_materials(pc, names, lights):
    """a PC model of its own with the triangles of `pc` (one geometry) that use the materials called `names`, their moving pictures, and only the 2d
    effects for which `lights` says yes; one frame, for a map object stands where the map says"""
    def inside(at, end):
        while at + 12 <= end:
            kind, n = struct.unpack_from("<2I", pc, at)
            yield kind, at + 12, at + 12 + n
            at += 12 + n
    def part(at, end, kind):
        return next((i, j) for k, i, j in inside(at, end) if k == kind)
    chunk = lambda kind, data: struct.pack("<3I", kind, len(data), 0x1803FFFF) + data
    top = {k: (i, j) for k, i, j in inside(0, len(pc)) if k in (0x2B, 0x10)}
    geo = part(*part(*top[0x10], 0x1A), 0x0F)
    at = part(*geo, 1)[0]
    flags, nt, nv, targets = struct.unpack_from("<4I", pc, at)
    sets = flags >> 16 & 255
    if not flags & 8 or not sets or targets != 1:
        raise SystemExit("a model of another kind than expected")
    at += 16
    day = [pc[at + 4 * i:at + 4 * i + 4] for i in range(nv)]
    at += 4 * nv
    uv = [[pc[at + 8 * (nv * k + i):at + 8 * (nv * k + i) + 8] for i in range(nv)] for k in range(sets)]
    at += 8 * nv * sets
    faces = [struct.unpack_from("<4H", pc, at + 8 * i) for i in range(nt)]          # second, first, material, third corner
    at += 8 * nt
    normals = struct.unpack_from("<I", pc, at + 20)[0]
    pos = [struct.unpack_from("<3f", pc, at + 24 + 12 * i) for i in range(nv)]
    turned = [pc[at + 24 + 12 * (nv + i):][:12] for i in range(nv)] if normals else []
    mats = [pc[i - 12:j] for k, i, j in inside(*part(*geo, 8)) if k == 7]
    keep = [k for k, m in enumerate(mats) if any(struct.pack("<I", 2) in m and n.encode() + b"\0" in m for n in names)]
    if len(keep) != len(names):
        raise SystemExit("the materials of a model were not found")
    faces = [f for f in faces if f[2] in keep]
    used = sorted({c for f in faces for c in (f[0], f[1], f[3])})
    new = {c: i for i, c in enumerate(used)}
    faces = [(new[f[0]], new[f[1]], keep.index(f[2]), new[f[3]]) for f in faces]
    points = [pos[c] for c in used]
    middle = [(min(p[k] for p in points) + max(p[k] for p in points)) / 2 for k in range(3)]
    radius = max(sum((p[k] - middle[k]) ** 2 for k in range(3)) for p in points) ** 0.5
    body = struct.pack("<4I", flags, len(faces), len(used), 1) + b"".join(day[c] for c in used) + b"".join(u[c] for u in uv for c in used)
    body += b"".join(struct.pack("<4H", *f) for f in faces) + struct.pack("<4f2I", *middle, radius, 1, 1 if normals else 0)
    body += b"".join(struct.pack("<3f", *p) for p in points) + (b"".join(turned[c] for c in used) if normals else b"")
    extra = {k: (i, j) for k, i, j in inside(*part(*geo, 3))}
    mesh = b"".join(struct.pack("<2I", 3 * sum(f[2] == k for f in faces), k) + b"".join(struct.pack("<3I", f[1], f[0], f[3]) for f in faces if f[2] == k)
                    for k in range(len(keep)))
    plugins = chunk(0x50E, struct.pack("<3I", 0, len(keep), 3 * len(faces)) + mesh)
    night = extra.get(0x253F2F9)
    if night:
        plugins += chunk(0x253F2F9, pc[night[0]:night[0] + 4] + b"".join(pc[night[0] + 4 + 4 * c:night[0] + 8 + 4 * c] for c in used))
    if 0x253F2F8 in extra:
        at, chosen = extra[0x253F2F8][0], []
        for _ in range(struct.unpack_from("<I", pc, at)[0]):
            n = 20 + struct.unpack_from("<I", pc, at + 20)[0]
            if lights(struct.unpack_from("<3f", pc, at + 4)):
                chosen.append(pc[at + 4:at + 4 + n])
            at += n
        if chosen:
            plugins += chunk(0x253F2F8, struct.pack("<I", len(chosen)) + b"".join(chosen))
    materials = chunk(1, struct.pack("<I", len(keep)) + struct.pack("<i", -1) * len(keep)) + b"".join(mats[k] for k in keep)
    geometry = chunk(0x0F, chunk(1, body) + chunk(8, materials) + chunk(3, plugins))
    frames = chunk(0x0E, chunk(1, struct.pack("<I12fiI", 1, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, -1, 0)) + chunk(3, b""))
    atomic = part(*top[0x10], 0x14)
    ext = part(*atomic, 3)
    atomic = chunk(0x14, chunk(1, struct.pack("<4I", 0, 0, 5, 0)) + chunk(3, pc[ext[0]:ext[1]]))
    clump = chunk(0x10, chunk(1, struct.pack("<3I", 1, 0, 0)) + frames + chunk(0x1A, chunk(1, struct.pack("<I", 1)) + geometry) + atomic + chunk(3, b""))
    moves = pc[top[0x2B][0] - 12:top[0x2B][1]] if 0x2B in top else b""
    return moves + clump


def put(rel, data):
    dest = os.path.join(out, *rel.split("/"))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(data)


game = Game()
ids, spelled, models_of = models(game.ides())
name_of = {i: n for n, i in ids.items()}
ps2_img = find(ps2_root, "MODELS/GTA3.IMG")
ps2_ides, ps2_texts = [], {}
for d, _, fs in os.walk(find(ps2_root, "DATA")):
    for f in fs:
        if f.lower().endswith(".ide"):
            ps2_ides.append(open(os.path.join(d, f), encoding="latin1").read())
        elif f.lower().endswith(".ipl"):
            ps2_texts[f.lower()[:-4]] = text_instances(open(os.path.join(d, f), encoding="latin1").read())
ps2_ids = {i: n for n, i in models(ps2_ides)[0].items()}


# ---- objects and their LODs
def objects():
    img = game.file("texdb/gta3.img")
    mine, theirs = entries(img), entries(ps2_img)
    missing = [n for n in OBJECTS + LODS if n not in ids or n + ".dff" not in mine]
    if missing:
        raise SystemExit("the PS3 game has no model " + ", ".join(missing))
    streams = {n: binary(read(img, e)) for n, e in mine.items() if re.fullmatch(r".+_stream\d+\.ipl", n)}
    add, change = collections.defaultdict(list), collections.defaultdict(dict)
    texts, new_lines = {}, collections.defaultdict(list)

    def area_text(area):
        if area not in texts:
            rel = [r for r in game.names if r.startswith("data/maps/") and r.endswith("/" + area + ".ipl")]
            if len(rel) != 1:
                raise SystemExit("the PS3 game has no text IPL for " + area)
            texts[area] = (rel[0], text_instances(open(game.file(rel[0]), encoding="latin1", newline="").read()))
        return texts[area]

    def lod_index(area, lod):
        """the place of this PS2 LOD placement in the PS3's text IPL, added when it is not there"""
        rel, have = area_text(area)
        name, where = lod[1].lower(), [float(x) for x in lod[3:6]]
        for i, f in enumerate(have + new_lines[area]):
            if name_of.get(int(f[0])) == name and near(where, [float(x) for x in f[3:6]]):
                return i
        new_lines[area].append([str(ids[name]), lod[1]] + lod[2:10] + ["-1"])
        report.append(("object", lod[1], area + ".ipl", " ".join(lod[3:6])))
        return len(have) + len(new_lines[area]) - 1

    placed = collections.defaultdict(list)     # model -> [(stream, index, placement)]
    for s, insts in streams.items():
        for i, v in enumerate(insts):
            placed[name_of.get(v[7])].append((s, i, v))
    for s, e in sorted(theirs.items()):
        m = re.fullmatch(r"(.+)_stream\d+\.ipl", s)
        if not m:
            continue
        area = m[1]
        for v in binary(read(ps2_img, e)):
            name = ps2_ids.get(v[7])
            lod = ps2_texts.get(area, [])[v[9]] if v[9] >= 0 else None
            wanted = lod is not None and lod[1].lower() in LODS
            if name in OBJECTS and lod is None:
                # two of the three Visage signs stand where their LOD does without a link to it; the third has one
                lod = next((f for f in ps2_texts.get(area, []) if f[1].lower() in LODS and near(v, [float(x) for x in f[3:6]], 0.1)), None)
                wanted = lod is not None
            if name not in OBJECTS and not wanted:
                continue
            here = [p for p in placed[name] if near(v, p[2]) and p[2][8] & 255 == v[8] & 255]
            if here:
                for stream, i, p in here:
                    if wanted and p[9] < 0:
                        change[stream][i] = p[:9] + (lod_index(area, lod),)
                continue
            if name not in OBJECTS:
                continue
            index = lod_index(area, lod) if wanted else -1
            if lod is not None and not wanted:
                raise SystemExit("%s has a LOD this script does not know: %s" % (name, lod[1]))
            def outside(stream):               # how far the box of the stream would have to grow
                box = streams[stream]
                return sum(max(min(p[k] for p in box) - v[k], 0, v[k] - max(p[k] for p in box)) for k in (0, 1))
            stream = min((n for n in streams if n.startswith(area + "_stream") and streams[n]), key=lambda n: (outside(n), n))
            add[stream].append(v[:7] + (ids[name], v[8], index))
            report.append(("object", name, stream, "%.3f %.3f %.3f" % v[:3]))
    # ---- trees back to the PS2's places
    def spot(f):                               # a line of a text IPL as a placement
        return tuple(float(x) for x in f[3:10]) + (int(f[0]), int(f[2]), int(f[10]))
    mine_at, theirs_at = collections.defaultdict(list), collections.defaultdict(list)
    for s, insts in streams.items():
        for i, v in enumerate(insts):
            if name_of.get(v[7]) in REPLANT:
                mine_at[name_of[v[7]]].append((s, i, v))
    for rel in sorted(r for r in game.names if r.startswith("data/maps/") and r.endswith(".ipl")):
        area = rel.rsplit("/", 1)[1][:-4]
        for i, f in enumerate(text_instances(open(game.file(rel), encoding="latin1", newline="").read())):
            if len(f) == 11 and name_of.get(int(f[0])) in REPLANT:
                mine_at[name_of[int(f[0])]].append((area, i, spot(f)))
    for s, e in sorted(theirs.items()):
        m = re.fullmatch(r"(.+)_stream\d+\.ipl", s)
        for v in binary(read(ps2_img, e)) if m else ():
            theirs_at[ps2_ids.get(v[7])].append((m[1], v))
    for area, lines in sorted(ps2_texts.items()):
        for f in lines:
            if len(f) == 11:
                theirs_at[ps2_ids.get(int(f[0]))].append((area, spot(f)))
    here = lambda v, those: any(near(v, w, 0.05) for w in those)
    used, moved_lines = set(), collections.defaultdict(dict)
    for name in REPLANT:
        for area, v in theirs_at[name]:
            if v[8] & 255 not in (0, 13) or here(v, [p[2] for p in mine_at[name]]):
                continue
            if v[9] >= 0:
                raise SystemExit("%s has a LOD this script does not know" % name)
            free = [p for p in mine_at[name] if p[:2] not in used and near(v, p[2], 4.0) and p[2][9] < 0
                    and not here(p[2], [w for _, w in theirs_at[name]])]
            if not free:
                continue
            file, i, old = min(free, key=lambda p: sum((a - b) ** 2 for a, b in zip(p[2][:3], v[:3])))
            used.add((file, i))
            if file in streams:
                change[file][i] = v[:7] + (ids[name], old[8], -1)
            else:
                moved_lines[file][i] = (name, v)
            report.append(("tree moved", name, area, "%.3f %.3f %.3f" % v[:3]))
    known = collections.defaultdict(list)
    for s in streams:
        for v in streams[s]:
            known[name_of.get(v[7])].append(v)
    planted = 0
    for s, i, name in MISSING:
        insts = binary(read(ps2_img, theirs[s])) if s in theirs else []
        if i >= len(insts) or ps2_ids.get(insts[i][7]) != name or insts[i][9] >= 0:
            print("  %s: not at its place in this PS2 game, left alone" % name)
            continue
        v = insts[i]
        if here(v, known[name]):
            continue
        area = s.split("_stream")[0]
        stream = min((n for n in streams if n.startswith(area + "_stream") and streams[n]), key=lambda n: (
            sum(max(min(p[k] for p in streams[n]) - v[k], 0, v[k] - max(p[k] for p in streams[n])) for k in (0, 1)), n))
        add[stream].append(v[:7] + (ids[name], v[8], -1))
        planted += 1
        report.append(("tree added", name, stream, "%.3f %.3f %.3f" % v[:3]))
    print("trees at the PS2's places: %d moved, %d added" % (len(used), planted))
    folder = os.path.join(work, "ipl")
    os.makedirs(folder)
    for s in sorted(set(add) | set(change)):
        with open(os.path.join(folder, mine[s][0]), "wb") as f:
            f.write(with_instances(read(img, mine[s]), change[s], add[s]))
    for area in sorted(set(new_lines) | set(moved_lines)):
        lines = new_lines[area]
        rel, have = area_text(area)
        raw = open(game.file(rel), encoding="latin1", newline="").read()
        eol = "\r\n" if "\r\n" in raw else "\n"
        start = re.search(r"(?mi)^inst[ \t]*\r?$", raw).end()
        end = start + re.search(r"(?mi)^end[ \t]*\r?$", raw[start:]).start()
        raw = raw[:end] + "".join(", ".join(f) + eol for f in lines) + raw[end:]
        if moved_lines[area]:
            rows, on, i = raw.splitlines(True), False, 0
            for k, line in enumerate(rows):
                t = line.split("#")[0].strip()
                if t.lower() in ("inst", "end"):
                    on = t.lower() == "inst"
                elif on and t:
                    if i in moved_lines[area]:
                        name, v = moved_lines[area][i]
                        f = [x.strip() for x in t.split(",")]
                        rows[k] = ", ".join([str(ids[name]), name, f[2]] + ["%.10g" % x for x in v[:7]] + f[10:]) + line[len(line.rstrip("\r\n")):]
                    i += 1
            raw = "".join(rows)
        assert len(text_instances(raw)) == len(have) + len(lines)
        put(game.spelled(rel), raw.encode("latin1"))
    print("objects: %d placement(s) added, %d LOD(s) added, %d placement(s) linked to one" % (
        sum(map(len, add.values())), sum(map(len, new_lines.values())), sum(map(len, change.values()))))
    return folder


# ---- pictures
def png(path):
    """(w, h, RGBA bytes) of an 8-bit RGBA PNG as GTASAtool writes them (no Pillow: the patcher runs this script)"""
    d = open(path, "rb").read()
    pos, idat = 8, b""
    while pos < len(d):
        n = struct.unpack(">I", d[pos:pos + 4])[0]
        kind, body = d[pos + 4:pos + 8], d[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, colour = struct.unpack(">IIBB", body[:10])
            if depth != 8 or colour != 6:
                raise RuntimeError("unexpected PNG format: " + path)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    raw, stride = zlib.decompress(idat), w * 4
    res, prev = bytearray(), bytes(stride)
    low, high = int.from_bytes(b"\x7f" * stride, "big"), int.from_bytes(b"\x80" * stride, "big")
    for y in range(h):
        f, line = raw[y * (stride + 1)], raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)]
        if f == 1:                                       # each byte after the one 4 before it: a running sum of each channel
            line = bytearray(line)
            for c in range(4):
                line[c::4] = bytes(v & 255 for v in itertools.accumulate(line[c::4]))
        elif f == 2:                                     # plus the row above: the whole row at once, no carry from byte to byte
            p, q = int.from_bytes(line, "big"), int.from_bytes(prev, "big")
            line = (((p & low) + (q & low)) ^ ((p ^ q) & high)).to_bytes(stride, "big")
        elif f:
            line = bytearray(line)
            for c in range(4):
                a = d = 0                                # left, above left
                got = []
                for v, b in zip(line[c::4], prev[c::4]):
                    if f == 3:
                        a = (v + (a + b) // 2) & 255
                    else:
                        pa, pb, pc = abs(b - d), abs(a - d), abs(a + b - 2 * d)
                        a = (v + (a if pa <= pb and pa <= pc else b if pb <= pc else d)) & 255
                    d = b
                    got.append(a)
                line[c::4] = bytes(got)
        res += line
        prev = bytes(line)
    return w, h, bytes(res)


def difference(a, b):
    """0..255 between two pictures of any size, at the smaller width and height: the larger of the alpha-weighted colour mean and
    the alpha mean, as GTASAtool texdb compare --rows"""
    w, h = min(a[0], b[0]), min(a[1], b[1])
    def small(p):
        fx, fy, px, res = p[0] // w, p[1] // h, p[2], []
        for y in range(h):
            for x in range(w):
                s = [0, 0, 0, 0]
                for yy in range(y * fy, y * fy + fy):
                    for i in range((yy * p[0] + x * fx) * 4, (yy * p[0] + x * fx + fx) * 4, 4):
                        al = px[i + 3]
                        s[0] += px[i] * al
                        s[1] += px[i + 1] * al
                        s[2] += px[i + 2] * al
                        s[3] += al
                res.append([c / (255 * fx * fy) for c in s[:3]] + [s[3] / (fx * fy)])
        return res
    colour = alpha = 0
    for p, q in zip(small(a), small(b)):
        colour += sum(abs(p[c] - q[c]) for c in range(3))
        alpha += abs(p[3] - q[3])
    return max(colour / (3 * w * h), alpha / (w * h))


TEXTURE = re.compile(rb"\x06\0\0\0.{8}\x01\0\0\0\x04\0\0\0.{8}\x02\0\0\0(.{4}).{4}", re.S)       # a texture chunk up to its name


def save_png(path, w, h, data):
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    raw = b"".join(b"\0" + bytes(data[4 * w * y:4 * w * (y + 1)]) for y in range(h))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def fitted(drawing, colours, how):
    """the picture `drawing` with the average of `colours` (both as png() gives them), by one factor or one a channel; the
    averages are weighted by the alpha, and the factor makes up for what stops at 255"""
    def levels(p):                             # how much of each value there is, by channel
        out = []
        for c in range(3):
            n = [0] * 256
            for v, a in zip(p[2][c::4], p[2][3::4]):
                n[v] += a
            out.append(n)
        return out
    a, b = levels(drawing), levels(colours)
    mean = lambda n, k=1.0: sum(min(v * k, 255) * m for v, m in enumerate(n)) / max(sum(n), 1)
    weights = (.299, .587, .114)
    def factor(sets, wanted):
        low, high = 0.0, 16.0
        for _ in range(40):
            k = (low + high) / 2
            low, high = (k, high) if sum(w * mean(n, k) for w, n in sets) < wanted else (low, k)
        return (low + high) / 2
    if how == "light":
        k = [factor(list(zip(weights, a)), sum(w * mean(n) for w, n in zip(weights, b)))] * 3
    else:
        k = [factor([(1, a[c])], mean(b[c])) for c in range(3)]
    data = bytearray(drawing[2])
    for c in range(3):
        data[c::4] = data[c::4].translate(bytes(min(255, int(v * k[c] + .5)) for v in range(256)))
    return drawing[0], drawing[1], data


def leaves(drawing, colours):
    """`drawing` with its leaves in the colours of the leaves of `colours`, another drawing: the same mean and the same spread (the linear map
    between the two covariances); the wood keeps its colour. Leaf in the drawing: greener than red. In the original: neither orange nor grey."""
    ramp = lambda v, a, b: min(max((v - a) / (b - a), 0.0), 1.0)
    def mine(r, g, b):
        return ramp((g - r) / max(r, g, b, 1), .02, .08)
    def theirs(r, g, b):
        top = max(r, g, b, 1)
        return ramp((g - r) / top, -.12, -.06) * ramp((g - b) / top, .2, .3)
    three = range(3)
    def stats(p, leaf):
        n = collections.Counter(zip(p[2][0::4], p[2][1::4], p[2][2::4], p[2][3::4]))
        n = [(c[:3], leaf(*c[:3]) * c[3] * k) for c, k in n.items()]
        total = sum(w for _, w in n)
        mean = [sum(c[i] * w for c, w in n) / total for i in three]
        return mean, [[sum((c[i] - mean[i]) * (c[j] - mean[j]) * w for c, w in n) / total for j in three] for i in three]
    times = lambda a, b: [[sum(a[i][k] * b[k][j] for k in three) for j in three] for i in three]
    def inverse(m):
        c = [[m[(j + 1) % 3][(i + 1) % 3] * m[(j + 2) % 3][(i + 2) % 3] - m[(j + 1) % 3][(i + 2) % 3] * m[(j + 2) % 3][(i + 1) % 3] for j in three] for i in three]
        d = sum(m[0][k] * c[k][0] for k in three)
        return [[v / d for v in row] for row in c]
    (m, s), (n, t) = stats(drawing, mine), stats(colours, theirs)
    y, z = times(s, t), [[float(i == j) for j in three] for i in three]      # the square root of s x t (Denman and Beavers)
    for _ in range(40):
        iy, iz = inverse(y), inverse(z)
        y, z = [[(y[i][j] + iz[i][j]) / 2 for j in three] for i in three], [[(z[i][j] + iy[i][j]) / 2 for j in three] for i in three]
    k = times(inverse(s), y)
    data, known = bytearray(drawing[2]), {}
    for i in range(0, len(data), 4):
        c = tuple(data[i:i + 3])
        if c not in known:
            w = mine(*c)
            known[c] = bytes(int(c[a] * (1 - w) + min(max(n[a] + sum(k[a][b] * (c[b] - m[b]) for b in three), 0), 255) * w + .5) for a in three)
        data[i:i + 3] = known[c]
    return drawing[0], drawing[1], data


def matched(drawing, colours):
    """`drawing` in the colours of the smaller `colours`: new = 3x3 matrix x old + constant, least squares, weighted by the alpha"""
    (w, h, a), (sw, sh, b) = drawing, colours
    kx, ky = max(w // sw, 1), max(h // sh, 1)
    n = [[0.0] * 4 for _ in range(4)]
    right = [[0.0] * 3 for _ in range(4)]
    for y in range(min(sh, h // ky)):
        for x in range(min(sw, w // kx)):
            t, alpha = [0, 0, 0], 0
            for yy in range(y * ky, y * ky + ky):
                for i in range(4 * (yy * w + x * kx), 4 * (yy * w + x * kx + kx), 4):
                    t[0] += a[i]; t[1] += a[i + 1]; t[2] += a[i + 2]; alpha += a[i + 3]
            v = [q / (kx * ky) for q in t] + [1.0]
            i = 4 * (y * sw + x)
            m = min(alpha / (kx * ky), b[i + 3]) / 255
            for r in range(4):
                for c in range(4):
                    n[r][c] += m * v[r] * v[c]
                for c in range(3):
                    right[r][c] += m * v[r] * b[i + c]
    rows = [n[r] + right[r] for r in range(4)]         # Gauss-Jordan
    for r in range(4):
        best = max(range(r, 4), key=lambda q: abs(rows[q][r]))
        rows[r], rows[best] = rows[best], rows[r]
        if abs(rows[r][r]) < 1e-6:
            return drawing                             # a picture of one colour: nothing to learn a map from
        rows[r] = [q / rows[r][r] for q in rows[r]]
        for o in range(4):
            if o != r:
                rows[o] = [q - rows[o][r] * e for q, e in zip(rows[o], rows[r])]
    out = bytearray(a)
    for c in range(3):
        k = [rows[r][4 + c] for r in range(4)]
        out[c::4] = bytes(min(255, max(0, int(k[0] * r + k[1] * g + k[2] * u + k[3] + .5))) for r, g, u in zip(a[0::4], a[1::4], a[2::4]))
    return w, h, out


def painted(drawing, colours):
    """the grey `drawing` with the PS2's colours: around every pixel of the smaller picture (5x5) the PS2's colour = a x brightness + b,
    least squares; a and b are spread smoothly to the large picture's size"""
    (w, h, a), (sw, sh, q) = drawing, colours
    light = [.299 * r + .587 * g + .114 * u for r, g, u in zip(a[0::4], a[1::4], a[2::4])]
    xs = [(x * w // sw, max((x + 1) * w // sw, x * w // sw + 1)) for x in range(sw)]
    ys = [(y * h // sh, max((y + 1) * h // sh, y * h // sh + 1)) for y in range(sh)]
    small = [sum(sum(light[yy * w + x0:yy * w + x1]) for yy in range(y0, y1)) / ((x1 - x0) * (y1 - y0)) for y0, y1 in ys for x0, x1 in xs]

    def box(v, r):                                 # the mean of the (2r + 1)^2 pixels around each, the edge repeated
        def lines(v, n, m):                        # along the rows, and turned over
            out = [0.0] * (n * m)
            for y in range(m):
                line = v[y * n:(y + 1) * n]
                line = [line[0]] * r + line + [line[-1]] * r
                t = sum(line[:2 * r])
                for x in range(n):
                    t += line[x + 2 * r]
                    out[x * m + y] = t / (2 * r + 1)
                    t -= line[x]
            return out
        return lines(lines(v, sw, sh), sh, sw)

    mean = box(small, 2)
    spread = [m - n * n + 20.0 for m, n in zip(box([v * v for v in small], 2), mean)]
    fx = [min(max((x + .5) * sw / w - .5, 0), sw - 1.000001) for x in range(w)]
    fy = [min(max((y + .5) * sh / h - .5, 0), sh - 1.000001) for y in range(h)]
    out = bytearray(a)
    for c in range(3):
        colour = [float(v) for v in q[c::4]]
        average = box(colour, 2)
        k = [(m - n * t) / v for m, n, t, v in zip(box([p * t for p, t in zip(small, colour)], 2), mean, average, spread)]
        b = box([t - f * n for t, f, n in zip(average, k, mean)], 1)
        k = box(k, 1)
        new = bytearray(w * h)
        for y in range(h):
            y0 = int(fy[y]) * sw
            v = fy[y] - int(fy[y])
            for x in range(w):
                i = y0 + int(fx[x])
                u = fx[x] - int(fx[x])
                e = [(1 - v) * ((1 - u) * t[i] + u * t[i + 1]) + v * ((1 - u) * t[i + sw] + u * t[i + sw + 1]) for t in (k, b)]
                new[y * w + x] = min(255, max(0, int(e[0] * light[y * w + x] + e[1] + .5)))
        out[c::4] = new
    return w, h, out


def rows_of(txt):
    """{row: (affiliate or None, hassibling)}; case counts, the first row of a name wins (EBOOT 0x7ecc8)"""
    rows = {}
    for m in re.finditer(r'^\s*"([^"]+)"(.*)', open(txt, encoding="latin1").read(), re.M):
        a = re.search(r'"?affiliate=([^"\s]+)', m[2])
        rows.setdefault(m[1], (a and a[1], "hassibling=1" in m[2]))
    return rows


def shown(rows, name, txd):
    """the row whose picture the game shows for a texture of a TXD (EBOOT 0x81ef0)"""
    def entry(n):
        marked = False
        for _ in range(12):
            if n not in rows:
                break
            marked |= rows[n][1]
            if not rows[n][0]:
                return n, marked
            n = rows[n][0]
        return None, marked
    got, marked = entry(name)
    return marked and entry(name + "_" + txd)[0] or got


def pictures(db, ipls):
    before = len(report)
    ext = ("txt", "ps3.dat", "ps3.sz", "ps3.tmb", "ps3.toc")
    files = {e: game.file("texdb/%s/%s.%s" % (db, db, e)) for e in ext}
    txt, img = files["txt"], game.file("texdb/%s.img" % db)
    source = {"PS2": find(ps2_root, "MODELS/%s.IMG" % db), "PC": pc_root and find(pc_root, "models/%s.img" % db)}
    rows, here = rows_of(txt), entries(img)
    lost = [(t, x) for d, t, x in LOST if d == db]
    sharper = [q[1:] for q in SHARPER if q[0] == db]
    wrong, own = [q[1:] for q in WRONG if q[0] == db], [q[1:] for q in OWN if q[0] == db]
    fit = [q[1:] for q in FITTED if q[0] == db]
    bright = [(r, *w.split("/", 1)) for r, w in (x.strip().rsplit("=", 1) for x in BRIGHTNESS[db].split("|") if x.strip())]
    pic = {}
    def export(side, src, pairs, folder, key):
        """the pictures (TXD, texture) of a TXD archive; an older GTASAtool writes all pictures of those TXDs"""
        dest, txds = os.path.join(work, "pic", db, folder), sorted({t for t, _ in pairs})
        if ONLY and txds:
            lst = os.path.join(work, db + "_export.txt")
            with open(lst, "w", encoding="utf-8", newline="\n") as f:
                f.writelines("%s\t%s\n" % q for q in sorted(pairs))
            gt("txd", "export", src, dest, "--rows", lst)
        else:
            for i in range(0, len(txds), 200):
                gt("txd", "export", src, dest, *txds[i:i + 200])
        for d, _, fs in os.walk(dest):
            for f in fs:
                pic[(key, os.path.basename(d).lower(), os.path.splitext(f)[0].lower())] = os.path.join(d, f)
    for side in ("PS2", "PC"):
        if source[side]:
            export(side, source[side], {q[1:3] for q in PLANTS[db]} | set(lost) | {(t, x) for _, s, t, x in sharper if s == side} | {(t, x) for _, t, x in bright} | {q[1:3] for q in fit}, side, side)
    for at in sorted({q[1] for q in wrong}):
        export("PS2", find(ps2_root, "MODELS/%s.IMG" % at), {q[2:4] for q in wrong if q[1] == at}, "PS2_" + at, at)
    def far(src, todo):
        """{(TXD, texture, row): difference} of the pictures of a TXD archive and rows of the database; GTASAtool compares them, there are hundreds"""
        lst, res = os.path.join(work, db + "_rows.txt"), os.path.join(work, db + "_rows.csv")
        if not todo:
            return {}
        with open(lst, "w", encoding="utf-8", newline="\n") as f:
            f.writelines("%s\t%s\t%s\n" % q for q in sorted(set(todo)))
        if os.path.exists(res):
            os.remove(res)
        gt("texdb", "compare", txt, src, res, "--rows", lst)
        return {(q["txd"].lower(), q["texture"].lower(), q["database_name"]): float(q["difference"])
                for q in csv.DictReader(open(res, encoding="utf-8", errors="replace")) if q["difference"]}
    dims = lambda path: struct.unpack(">2I", open(path, "rb").read(24)[16:])
    area = lambda path: dims(path)[0] * dims(path)[1]
    # what each model of the lost ones asks for, as it spells it
    use = collections.defaultdict(lambda: collections.defaultdict(set))       # (TXD, texture) -> row -> (model, spelling)
    buried, theirs = set(BURIED.get(db, [])) | set(CARRY[db]), entries(source["PS2"])
    for t, x in lost:
        for m in models_of.get(t, ()):
            if m + ".dff" in here:
                body = read(source["PS2"], theirs[CARRY[db].get(m, (m,))[0] + ".dff"]) if m in buried else read(img, here[m + ".dff"])
                for k in TEXTURE.finditer(body):
                    n = body[k.end():k.end() + struct.unpack("<I", k[1])[0]].split(b"\0")[0].decode("latin1")
                    if n.lower() == x:
                        use[(t, x)][shown(rows, n, spelled[t])].add((m, n))
    fading = collections.defaultdict(set)                    # row -> (model, spelling), see FADING
    txd_of = {m: t for t, ms in models_of.items() for m in ms}
    for x, ms in FADING[db].items():
        for m in ms.split():
            if m + ".dff" not in here:
                continue
            body = read(source["PS2"], theirs[CARRY[db].get(m, (m,))[0] + ".dff"])
            asks = {body[k.end():k.end() + struct.unpack("<I", k[1])[0]].split(b"\0")[0].decode("latin1") for k in TEXTURE.finditer(body)}
            for n in [n for n in asks if n.lower() == x]:
                fading[shown(rows, n, spelled[txd_of[m]])].add((m, n))
    fading.pop(None, None)
    wanted = sorted({q[0] for q in PLANTS[db] if q[0] in rows} | {r for g in use.values() for r in g if r} | set(fading) | {r for r, _, _, _ in sharper if r in rows}
                    | {q[0] for q in wrong + own + bright + fit if q[0] in rows} | {q[1] for q in own if q[1] in rows})
    old = os.path.join(work, "old", db)
    for i in range(0, len(wanted), 200):
        gt("texdb", "export", txt, old, *wanted[i:i + 200])
    have = {os.path.splitext(f)[0]: os.path.join(d, f) for d, _, fs in os.walk(old) for f in fs}
    new, larger, renames = os.path.join(work, "new", db), os.path.join(work, "larger", db), collections.defaultdict(dict)
    own_names = collections.defaultdict(dict)  # the same for the models that come from the PS2
    os.makedirs(new)
    os.makedirs(larger)
    taken = {r.lower() for r in rows}
    apart = far(source["PS2"], [(t, x, row) for (t, x), g in use.items() for row in g if row])
    apart_pc = far(source["PC"], [(t, x, row) for (t, x), g in use.items() for row in g if row and ("PC", t, x) in pic]) if source["PC"] else {}
    for t, x in lost:
        src = pic.get(("PS2", t, x))
        if not src or not use[(t, x)]:
            print("  %s of %s: the game already has it under a name of its own, left alone" % (x, t))
            continue
        if (db, t, x) in LARGER_HERE:
            at, row = LARGER_HERE[(db, t, x)]
            folder = os.path.join(work, "here", x)
            gt("texdb", "export", game.file("texdb/%s/%s.txt" % (at, at)), folder, row)
            found = [os.path.join(d, f) for d, _, fs in os.walk(folder) for f in fs]
            if found and difference(png(src), png(found[0])) < SAME:
                src = found[0]
        mine, other = png(src), None if (db, t, x) in HOLES else pic.get(("PC", t, x))
        why = "PS2"
        for row, who in use[(t, x)].items():
            if row and apart.get((t, x, row), 255) < DIFFERENT:
                continue                       # the game shows the PS2 picture already
            if other:
                p = png(other)
                if apart_pc.get((t, x, row), 0) >= DIFFERENT:
                    src, why = other, "PC (it has one of its own here too)"
                elif p[0] * p[1] > mine[0] * mine[1] and difference(mine, p) < SAME:
                    src, why = other, "PC (same picture, larger)"
            k = 1
            while "%s_e%d" % (x[:LONGEST - 2 - len(str(k))], k) in taken:
                k += 1
            name = "%s_e%d" % (x[:LONGEST - 2 - len(str(k))], k)
            taken.add(name)
            shutil.copy(src, os.path.join(new, name + ".png"))
            for m, n in who:
                (own_names if m in buried else renames)[m][n] = name
            report.append(("texture", "%s (%s)" % (x, t), name, why))
    for side in ("PC", "PS2"):
        todo = [q for q in sharper if q[1] == side and q[0] in have and (side, q[2], q[3]) in pic]
        apart = far(source[side], [(t, x, row) for row, _, t, x in todo])
        for row, _, t, x in todo:
            src = pic[(side, t, x)]
            if area(src) > area(have[row]) and apart.get((t, x, row), 255) < SAME:
                shutil.copy(src, os.path.join(larger, row + ".png"))
                report.append(("sharper", row, "%dx%d -> %dx%d" % (dims(have[row]) + dims(src)), side))
    for row, t, x, how in PLANTS[db]:
        side = "PC" if ("PC", t, x) in pic else "PS2"
        if row in have and (side, t, x) in pic:
            drawing, colours = png(have[row]), png(pic[(side, t, x)])
            save_png(os.path.join(larger, row + ".png"), *(matched(drawing, colours) if how == "match" else leaves(drawing, colours) if how == "leaves" else fitted(drawing, colours, "colour")))
            report.append(("plant", row, "%dx%d in the colours of the original" % dims(have[row]), side))
    for at in sorted({q[1] for q in wrong}):
        todo = [q for q in wrong if q[1] == at and q[0] in have and (at, q[2], q[3]) in pic]
        apart = far(find(ps2_root, "MODELS/%s.IMG" % at), [(t, x, row) for row, _, t, x in todo])
        for row, _, t, x in todo:
            if apart.get((t, x, row), 255) >= DIFFERENT or area(pic[(at, t, x)]) > area(have[row]):
                shutil.copy(pic[(at, t, x)], os.path.join(larger, row + ".png"))
                report.append(("original", row, "%s of %s" % (x, t), "PS2"))
    for row, other in own:
        if row in have and other in have:
            shutil.copy(have[other], os.path.join(larger, row + ".png"))
            report.append(("original", row, "the picture of " + other, "PS3"))
    for side in ("PC", "PS2"):
        todo = [q for q in bright if q[0] in have and (side, q[1], q[2]) in pic and (side == "PC" or ("PC", q[1], q[2]) not in pic)]
        apart = far(source[side], [(t, x, row) for row, t, x in todo])
        for row, t, x in todo:
            src, d = pic[(side, t, x)], apart.get((t, x.lower(), row), 0)
            if area(src) >= area(have[row]) and 2 < d < 40:
                shutil.copy(src, os.path.join(larger, row + ".png"))
                report.append(("brightness", row, "%.1f" % d, side))
    for row, t, x, how in fit:
        if row in have and ("PS2", t, x) in pic:
            drawing, light = pic.get(("PC", t, x), have[row]), pic[("PS2", t, x)]
            if how == "ps3":
                drawing, light, how = have[row], pic.get(("PC", t, x), light), "light"
            save_png(os.path.join(larger, row + ".png"), *({"match": matched, "paint": painted}[how](png(drawing), png(light)) if how in ("match", "paint") else fitted(png(drawing), png(light), how)))
            report.append(("fitted", row, "the PS2's " + ("brightness" if how == "light" else "colours"), "PC" if ("PC", t, x) in pic else "PS3"))
    faded = set()
    for row, who in sorted(fading.items()):
        k = 1
        while "%s_e%d" % (row[:LONGEST - 2 - len(str(k))].lower(), k) in taken:
            k += 1
        name = "%s_e%d" % (row[:LONGEST - 2 - len(str(k))].lower(), k)
        taken.add(name)
        faded.add(name)
        now = os.path.join(larger, row + ".png")
        shutil.copy(now if os.path.isfile(now) else have[row], os.path.join(new, name + ".png"))
        for m, n in who:
            own_names[m].setdefault(n, name)
        report.append(("fading", row, name, "%d model(s)" % len({m for m, _ in who})))
    dbs, final = txt, None
    for verb, folder, opt in (("replace", larger, []), ("add", new, [])):
        fs = [os.path.join(folder, f) for f in sorted(os.listdir(folder))]
        if fs:
            final = os.path.join(work, "db_" + verb, db)
            made = final + "_made"
            gt("texdb", verb, dbs, made, folder, *opt, ok=(0,))        # the folder, not its files: 270 long paths are too much for one command (Windows error 206)
            os.makedirs(final, exist_ok=True)
            changed = {f[f.index("."):]: os.path.join(made, f) for f in os.listdir(made)}
            for e in ext:                      # a command writes only the files it changes
                name = os.path.basename(files[e])
                if "." + e in changed:
                    os.replace(changed["." + e], os.path.join(final, name))
                else:
                    same(os.path.join(os.path.dirname(dbs), name), os.path.join(final, name))
            dbs = os.path.join(final, os.path.basename(files["txt"]))
    # the PC's own data for every picture that is the same one, and no layer that only makes it darker
    if source["PC"]:
        lst = os.path.join(work, db + "_take.txt")
        marks = [l.split(" ", 1)[1] for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "enhmap_pictures.txt"), encoding="utf-8").read().splitlines() if l.startswith(db + " ")]
        ours = {q[1] for q in report[before:] if q[0] in ("original", "fitted", "plant")}
        with open(lst, "w", encoding="utf-8", newline="\n") as f:
            f.writelines(m + "\n" for m in [m for m in marks if m[1:] not in ours] + sorted("-" + r for r in ours))
        made = os.path.join(work, "take", db)
        print("%s: %s" % (db, gt("texdb", "take", dbs, source["PC"], made, "--rows", lst, ok=(0,)).stdout.splitlines()[0]))
        final = os.path.join(work, "db_take", db)
        os.makedirs(final, exist_ok=True)
        for e in ext:
            name = os.path.basename(files[e])
            at = os.path.join(made, name)
            if os.path.isfile(at):
                os.replace(at, os.path.join(final, name))
            else:
                same(os.path.join(os.path.dirname(dbs), name), os.path.join(final, name))
        dbs = os.path.join(final, os.path.basename(files["txt"]))
    if not final:
        final = os.path.dirname(txt)
    text = open(os.path.join(final, os.path.basename(files["txt"])), "rb").read()
    text, dark = re.subn(rb" hasdetail=14\b( detailtile=\d+)?", b"", text)
    soft = {q[2] for q in report[before:] if q[0] == "texture" and q[2].startswith(SOFT)}
    text, n = re.subn(rb'(?m)^(\s*"(?:%s)"[^\r\n]*?alphamode=\d)(?![^\r\n]*noalphatest)' % b"|".join(q.encode() for q in sorted(soft)), rb"\1 noalphatest=1", text) if soft else (text, 0)
    assert n == len(soft), "a shadow picture without its row"
    faded |= {q[2] for q in report[before:] if q[0] == "texture" and q[2].startswith(FAINT)}
    marked = {q for q in faded if re.search(rb'(?m)^\s*"%s"[^\r\n]* alphamode=2' % re.escape(q.encode()), text)}       # a picture with holes has the mark already
    if marked:
        text, n = re.subn(rb'(?m)^(\s*"(?:%s)"[^\r\n]*? alphamode=2)(?![^\r\n]*noalphatest)' % b"|".join(re.escape(q.encode()) for q in sorted(marked)), rb"\1 noalphatest=1", text)
        assert n == len(marked), "a faint picture without its row"
        faded -= marked
    text, n = re.subn(rb'(?m)^(\s*"(?:%s)"(?:(?! alphamode=)[^\r\n])*)(?=\r?$)' % b"|".join(re.escape(q.encode()) for q in sorted(faded)), rb"\1 alphamode=2 noalphatest=1", text) if faded else (text, 0)
    assert n == len(faded), "a fading layer without its row"
    if dark:
        report.append(("no dark layer", "%d textures" % dark, db, ""))
    final_text = text if dark or soft or faded or marked else None
    if True:
        crlf = b"\r\n" in open(txt, "rb").read()[:400]
        for e in ext:
            path = os.path.join(final, os.path.basename(files[e]))
            if e != "txt":                     # hundreds of megabytes: put there as they are
                if path != files[e] and not equal(path, files[e]):
                    dest = os.path.join(out, "texdb", db, "%s.%s" % (db, e))
                    os.makedirs(os.path.dirname(dest), exist_ok=True)
                    os.replace(path, dest)
                continue
            data = open(path, "rb").read()
            if e == "txt" and final_text is not None:
                data = final_text
            if e == "txt" and not crlf:
                data = data.replace(b"\r\n", b"\n")
            if data != open(files[e], "rb").read():
                put("texdb/%s/%s.%s" % (db, db, e), data)
    # models
    done = ipls or os.path.join(work, "dff_new", db)
    os.makedirs(done, exist_ok=True)
    if renames:
        raw = os.path.join(work, "dff", db)
        gt("img", "extract", img, raw, *sorted(m + ".dff" for m in renames))
        lst = os.path.join(work, db + "_renames.txt")
        jobs = [[os.path.join(raw, f), os.path.join(done, f)] + ["%s=%s" % p for p in sorted(renames[f[:-4].lower()].items())]
                for f in sorted(os.listdir(raw))]
        with open(lst, "w", encoding="utf-8", newline="\n") as f:
            f.writelines("\t".join(j) + "\n" for j in jobs)
        for job, line in zip(jobs, gt("dff", "rename-list", lst).stdout.splitlines()):
            if line.split("\t")[0] != "0":
                raise SystemExit("%s: %s" % (os.path.basename(job[0]), line))
    todo = [m for m in MODELS.get(db, []) if m + ".dff" in here]
    for src, folder, names in ((source["PS2"], "ps2dff", {CARRY[db].get(m, (m,))[0] for m in todo}), (img, "own_dff", set(todo))):       # all at once
        if todo:
            gt("img", "extract", src, os.path.join(work, folder), *sorted(n + ".dff" for n in names), ok=(0,))
    for m in MODELS.get(db, []):
        if m + ".dff" in here:
            raw = os.path.join(work, "ps2dff")
            n, materials = CARRY[db].get(m, (m, ()))
            model = os.path.join(raw, next(f for f in os.listdir(raw) if f.lower() == n + ".dff"))
            if materials:                      # only these, and the effects the game's own model of that name does not have
                whole, model = model, os.path.join(raw, m + "_part.dff")
                gt("dff", "convert", whole, model + ".pc", "pc", ok=(0,))
                own = read(img, here[n + ".dff"])
                with open(model, "wb") as f:
                    f.write(with_materials(open(model + ".pc", "rb").read(), materials, lambda p: own.find(struct.pack("<3f", *p)) < 0))
            gt("dff", "convert", model, os.path.join(done, here[m + ".dff"][0]), "mobile", ok=(0,))
            # a texture the game's own model already asks for under another name (texclash.py) keeps that name
            raw = os.path.join(work, "own_dff")
            def asked(path):
                body = open(path, "rb").read()
                return {body[k.end():k.end() + struct.unpack("<I", k[1])[0]].split(b"\0")[0].decode("latin1") for k in TEXTURE.finditer(body)}
            made = os.path.join(done, here[m + ".dff"][0])
            old = {re.sub(r"_[ce]\d+$", "", n).lower(): n for n in asked(os.path.join(raw, here[m + ".dff"][0])) if re.search(r"_[ce]\d+$", n)}
            old.update({n.lower(): v for n, v in own_names[m].items()})
            names = ["%s=%s" % (n, old[n.lower()]) for n in sorted(asked(made)) if n.lower() in old]
            if names:
                lst, renamed = os.path.join(work, "own_names.txt"), os.path.join(work, "own_renamed.dff")
                with open(lst, "w", encoding="utf-8", newline="\n") as f:
                    f.write("\t".join([made, renamed] + names) + "\n")
                line = gt("dff", "rename-list", lst).stdout.splitlines()[0]
                if line.split("\t")[0] != "0":
                    raise SystemExit("%s: %s" % (m, line))
                os.replace(renamed, made)
            report.append(("model", m, db + ".img", "PS2"))
    for change, names, what in ((with_movement, MOVING[db], "movement"), (with_effects, EFFECTS[db], "effects")):
        for m in names:
            if m + ".dff" in here:
                path = os.path.join(done, here[m + ".dff"][0])
                own = open(path, "rb").read() if os.path.isfile(path) else read(img, here[m + ".dff"])
                with open(path, "wb") as f:
                    f.write(change(own, read(source["PS2"], theirs[m + ".dff"])))
                report.append((what, m, db + ".img", "PS2"))
    if os.listdir(done):
        os.makedirs(os.path.join(out, "texdb"), exist_ok=True)
        gt("img", "replace", img, os.path.join(out, "texdb", db + ".img"), done, "--allow-structure-change", ok=(0,))
    if source["PC"]:                           # the texture positions, rounded and no longer cut off
        os.makedirs(os.path.join(out, "texdb"), exist_ok=True)
        made = os.path.join(out, "texdb", db + ".img")
        rounded = os.path.join(work, db + "_uv.img")
        print("%s: %s" % (db, " ".join(gt("img", "uv", made if os.path.isfile(made) else img, rounded, source["PC"], ok=(0,)).stdout.split())))
        os.replace(rounded, made)
    n = collections.Counter(q[0] for q in report[before:])
    print("%s: %d texture(s) of their own again in %d model(s), %d larger copies, %d original picture(s), %d at their brightness, %d fitted to the PS2, %d model(s)" % (
        db, n["texture"], len(renames), n["sharper"], n["original"], n["brightness"], n["fitted"], n["model"]))


pictures("gta3", objects())
pictures("gta_int", None)
with open(os.path.join(out, "enhmap.csv"), "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerows([("what", "name", "where", "source")] + report)
shutil.rmtree(work, ignore_errors=True)
