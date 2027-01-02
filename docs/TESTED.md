# What is tested and what is not

[Português](TESTED.pt-BR.md)

Written from the patches themselves. "Works" and "Approved" mean that a person saw it in the game. "Being tested" means that it runs, or was only checked by calculation, and that nobody has confirmed the result. Most tests were made in RPCS3, not on a real PS3.

## Known problems with many patches together

- In RPCS3 the game can be slow with many patches on: the emulator runs the patches' own code in its slow mode. A real PS3 has no such mode, but its speed with all patches is not measured.
- The patch for 16:9 pictures has numbers for 16:9 only. On a 4:3 television the view is too wide on foot and in vehicles, and objects show too far away.
- First cutscene with all PS2 patches: a dark V in the police car's headlight and a thin bright frame around it, palms a little too orange, one palm more in view, and a traffic light without its lit lamp.
- "PS2 resolution" is not published yet: it needs a new version of the program.

## Patches

| Patch | Version | State | Tests and known problems |
|---|---|---|---|
| PS2 mission difficulty | 1.0.0 | Being tested | Tested: the game starts and the first cutscene plays with it, in RPCS3.<br>Not tested: the changed missions themselves: nobody has played them yet.<br>Not tested: this version on a real PS3.<br>Known problem: not every mission is as on the PS2 yet (for example Just Business, Interdiction, Freefall, Blood Ring).<br>Harder than the PS3's: less time, less health, fewer gifts.<br>8-Track with 12 cars may cost some speed on the console.<br>Needs your PS2 game folder in Game folders. |
| Trainer | 1.1.1 | Being tested | Tried in the game by phoonsz up to 1.0.0. Not tested: opening with L3 + R3, the new invincible of 1.1.1, and the menu on a real PS3. 2k tests it.<br>Missions started from the menu count in your story, in any order: use a saved game of its own.<br>Menu texts are English in every language.<br>Trophies may come sooner than you like. |
| PS2 medals, cards and arcade games | 1.3.0 | Being tested | Tested: runs in RPCS3, in phoonsz's test game. Whether it looks as on the PS2 is not confirmed yet.<br>Not tested: this version on a real PS3.<br>The radar's icons and ring are not in it: choose "PS2 radar icons" for them.<br>Needs your PS2 game folder and GTASAtool 1.4.3 or newer in Game folders. |
| PS2 game data | 1.0.1 | Being tested | Being checked: the files are read right, but phoonsz has not confirmed in the game that every value behaves as on the PS2.<br>Needs your PS2 game folder in Settings. |
| PS2 cutscene characters and CJ | 1.1.0 | Being tested | Tested: runs in RPCS3, in phoonsz's test game. Whether it looks as on the PS2 is not confirmed yet.<br>Not tested: this version on a real PS3.<br>Known problem: the police car of the first cutscene still differs a little: a dark V in the headlight and a thin bright frame around it.<br>Less detail than the PS3's own models and clothes: that is how the PS2 looks.<br>Needs your PS2 game folder and GTASAtool 1.4.3 or newer in Game folders. |
| PS2 map | 1.5.0 | Being tested | Tested: 1.2.0 in RPCS3 (confirmed), 1.4.0 runs there. Every model compared with the PS2's files: same shapes, colours and drawing order.<br>Not tested: 1.5.0 in the game, and this version on a real PS3.<br>Known problem: red and black signs are white and the text of many signs is too small without the patch Colour and lines of sign texts.<br>Known problem: in the first cutscene the palms are a little more orange than on the PS2, one palm more is in view, and the traffic light's lamp is not lit.<br>Far surfaces shimmer a little when the camera moves, as on the PS2.<br>Needs your PS2 game folder and GTASAtool 1.4.3 or newer in Game folders.<br>Water, neon and scrolling signs move only with the patch UV animations on buildings.<br>Cannot be used with Textures with the same name or Enhanced map: they change the same files.<br>The build takes several minutes, and the game loads slowly on a console. |
| Enhanced map | 1.8.0 | Being tested | Tested: phoonsz played 1.7.1 in RPCS3 and approved it.<br>Not tested: what 1.8.0 changed (the Pleasure Domes, the cargo plane, a metal sheet, shower glass). 2k tests it.<br>Not tested: on a real PS3.<br>Needs your PS2 game folder. A PC game is optional, but the cleaner textures and the right texture positions come from it.<br>Cannot be used with PS2 map: that one replaces the whole map. |
| PS2 jump and climb (no auto climb) | 1.2.0 | Works | Tested in RPCS3 only, not on a console. |
| PS2 mist around lamps | 1.0.0 | Works | Tested in RPCS3 only, not on a console. |
| PS2 stealth kill while standing | 1.0.0 | Works | Tested in RPCS3 only, not on a console. |
| Steady low clouds | 1.0.1 | Works | On the PS2 these clouds follow the player. |
| PS2 zoom when the aim locks on | 1.0.0 | Works | Tested in RPCS3 only, not on a console.<br>The zoom needs the patches Widescreen and PS2 aiming; without them only the camera's movement changes. |
| PS2 health | 1.0.0 | Works | A save made without this patch can start with more health than the PS2 allows; the extra goes away as CJ is hurt. |
| Sprint with two-handed weapons (Liberty City Stories) | 1.0.0 | Works | San Andreas on the PS2 does not do this.<br>Needs your own Liberty City Stories (PS2) game folder.<br>Copy EBOOT.BIN, mods/anim/ped.ifp and mods/texdb/gta3.img to the console together: with the EBOOT.BIN alone the game stops. |
| PS2 scenes back in the missions | 1.0.0 | Works | Not tested: on a real PS3.<br>Not every changed mission was played to its end.<br>The three scenes the makers switched off are not in the PS2's game either.<br>Life's a Beach asks for 4000 points, as on the PS2: harder than the PS3's 2500. |
| Two players: choose the character, rampages alone | 1.1.0 | Works | Not on the PS2: rampages for one player, the choice of the character in them, the way out with Select.<br>The EBOOT.BIN and the mods folder belong together: copy both to the console.<br>The new texts are in English only. |
| Cut lines: missions, dates, telephone | 1.0.0 | Works | The PS2 game does not play these lines either.<br>Not tested: on a real PS3.<br>Not every line was heard in the game yet.<br>English voices and texts.<br>The three telephone calls need the patch PS2 shop menus. |
| PS2 radar icons | 1.1.0 | Works | Tested in RPCS3 only, not on a console.<br>The icons (16x16) and the ring (32x32) are small pictures and look blocky or blurred: that is how the PS2 has them.<br>Needs your PS2 game folder and GTASAtool 1.4.3 or newer in Game folders. |
| PS2 start: films and last save | 1.3.0 | Works | Saves made in a slot before this patch are not known as the last one: the first start loads the autosave. |
| PS2 propeller blur | 1.1.0 | Works | The Stuntplane's PS3 model has no blur texture on its propeller, so it can look different from the PS2.<br>Tested in RPCS3 only, not on a console. |
| Clouds of Vice City | 1.7.1 | Works | San Andreas on the PS2 does not do this.<br>No big clouds in fog and sandstorm.<br>The reddish light on the clouds needs your own Vice City (PS2) game folder. |
| Sharp radar at speed | 1.0.1 | Works | Tested in RPCS3 only, not on a console. |
| Sprint with a bat | 1.0.0 | Works | San Andreas on the PS2 does not do this.<br>Tested in RPCS3 only, not on a console. |
| Pyramid without flicker | 1.0.0 | Works | Tested in RPCS3 only, not on a console.<br>Other places that flicker from far away are not changed. |
| Rifle over the shoulder | 1.0.0 | Works | Tested in RPCS3 only, not on a console. |
| Walk while aiming the sniper | 1.0.0 | Works | San Andreas on the PS2 does not do this.<br>Tested in RPCS3 only, not on a console. |
| Room for more map objects | 1.0.0 | Works | Uses a little more memory.<br>Tested in RPCS3 only, not on a console. |
| No pop-in from the air | 1.2.0 | Works | Not as on the PS2, on purpose.<br>1.1.0 was tested in RPCS3 and on a real PS3, 1.2.0 in RPCS3 only.<br>From the air there is more to draw than before; the frame rate on a real PS3 was not measured. |
| Trees from far away | 1.14.0 | Works | Not as on the PS2, on purpose.<br>From straight above the far trees look flat.<br>1.0.0 was tested on a real PS3, 1.14.0 in RPCS3 only.<br>More trees are drawn whole, and at night from the air more of the map: the frame rate on a real PS3 is not measured.<br>Needs your own PS2 and PS3 game folders.<br>When the game gets slow, some far things fade out to make it faster. |
| Crosshair in Catalyst | 1.0.0 | Works | Tested in RPCS3 only, not on a console.<br>Only Catalyst: in the other missions the crosshair comes from the weapon, and nothing changes there. |
| PS2 clouds from above | 1.0.0 | Works | More to draw when you fly through the clouds.<br>Tested in RPCS3 only, not on a console. |
| PS2 distance fog | 1.0.0 | Works | At the sides of the picture you see a little further into the haze than before.<br>Tested in RPCS3 only, not on a console. |
| Closed joints of the map | 1.0.0 | Works | Not as on the PS2, which has the same gaps.<br>About 2 % of the joints stay open: there a flap would be seen.<br>The map's models get 5 % larger (gta3.img grows by 14 MB); the frame rate on a real PS3 is not measured.<br>Models of the PS2 map stay as they are.<br>Puts a copy of gta3.img (300 MB) in mods.<br>Tested in RPCS3 only, not on a console. |
| City lights from far away | 1.1.3 | Approved | San Andreas on the PS2 does not do this.<br>A light can show through a hill or house that is too far away to be drawn.<br>Needs your own PS2 game folder. |
| Mods folder | 1.0.0 | Approved | A large mods folder makes loading slower.<br>Files are replaced whole; adding a model to an .img also needs a rebuilt MINFO.BIN. |
| Model list for the mods folder (MINFO) | 1.0.0 | Approved | Needs GTASAtool (chosen in Game folders) and the game folder. |
| Controls: Definitive and Classic | 3.6.0 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: this version on a real PS3.<br>Known problem: Definitive differs from the Definitive Edition in three places: changing the target and the sniper zoom are on L1/R1 (there: the sticks), the helicopter's searchlight on L3 (there: d-pad Up).<br>Known problem: Classic: the magnet is on d-pad Left/Right; the dance minigame quits with Select.<br>No weapon wheel, radio wheel or radar zoom: this game has none. L1/R1 step through weapons, d-pad Right goes to the next station. |
| PS2 movement: sticks, swimming, bicycle | 2.1.0 | Approved | Tested: in RPCS3, with the BMX correction.<br>Not tested: this version on a real PS3.<br>Known problem: the PS2's camera tilt with the left stick pushed all the way in a car is not included. |
| PS2 planes in the sky | 1.0.0 | Approved | Tested in RPCS3 only, not on a console. |
| PS2 aiming: lock-on, crosshairs, zoom | 1.3.0 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: on a real PS3. |
| Shots hit the crosshair | 1.0.0 | Approved | - |
| PS2 widescreen and sky | 1.1.0 | Approved | Tested in RPCS3 only, not on a console.<br>Aiming and first person show a narrower view than before, as in PCSX2.<br>Made for 16:9 TVs. |
| Aircraft camera and Hydra | 1.9.0 | Approved | Hydra radio moves to d-pad Left/Right.<br>Not yet confirmed on a console. |
| PS2 cinematic camera | 1.1.0 | Approved | Tested in RPCS3 only, not on a console.<br>Russian and Japanese keep the game's own help text, which names the camera button. |
| PS2 vehicle handling: gears and boats | 1.2.0 | Approved | Tested in RPCS3 only, not on a console. |
| Player skin | 1.1.0 | Approved | While a skin is set, CJ's clothes and body changes are not shown. |
| PS2 parachute animations | 1.2.0 | Approved | Tested in RPCS3 only, not on a console.<br>Needs your PS2 game and puts a copy of gta3.img (270 MB) in mods. |
| PS2 gym effort | 1.0.0 | Approved | Needs your PS2 game.<br>Not tested on a console. |
| Drowned CJ keeps his pose | 1.0.0 | Approved | The PS2 game does not do this; leave it off for the game exactly as it was. |
| PS2 sound | 1.3.0 | Approved | 1.1.0 ran on a PS3, with clicks and gaps; the fix (1.2.1) is checked by calculation, not heard on a PS3 yet.<br>The stock sound files are mono: for stereo add the patches PS2 sound files and PS2 radio songs.<br>1.3.0 is tested in RPCS3 only. |
| PS2 sound files | 1.0.0 | Approved | Tested in RPCS3 only, not on a console.<br>Needs your PS2 game folder and 4 GB free; it puts 2.9 GB in mods.<br>The radio stations are not included: they keep this version's mono sound.<br>Windows N editions need Microsoft's Media Feature Pack (MP3 encoder). |
| PS2 radio songs | 1.2.0 | Approved | Tested in RPCS3 only, not on a console.<br>Needs your PS2 game folder: without it the radio stays as in this version, with silence in place of the lost songs.<br>Takes about 2 GB more in the game folder, and 4 GB free while it is made. |
| PS2 loading screen | 1.6.2 | Approved | The PS2 always takes 38 seconds and shows six pictures.<br>The new pictures and the new length are not seen on a real PS3 yet. |
| PS2 HUD | 1.1.5 | Approved | - |
| PS2 script menus | 1.0.0 | Approved | Needs your PS2 game (scripts and pictures are taken from it).<br>Cesar's lowrider mission keeps the PS3's script. A second pad cannot play pool: the PS3's scripts read only the first one.<br>The flying school asks for the PS2's times, which are harder.<br>Not tested on a console. |
| PS2 pause menu | 1.5.2 | Approved | Gallery photos cannot be copied to a PC, no picture position and no Dolby: the PS3 version does not have them.<br>The menu and the photo gallery (1.4.1) ran on a PS3; the new place of the photos (1.4.2) ran in RPCS3 only; saving and loading without the console's windows are not confirmed there yet. Back up your saves first.<br>While there are photos, a game without this patch (or with 1.4.1) cannot read the settings and starts with the defaults: delete all photos in the Gallery before you turn it off. Your saves are not affected.<br>The photo fix of 1.5.1 is not confirmed on a real PS3 yet. |
| No mobile touch icons | 1.0.0 | Approved | Driving school, video poker and inside-track betting screens keep their menu buttons.<br>Not yet confirmed on a console. |
| PS2 colour filter | 1.1.0 | Works | colorcycle.dat stops having any effect, so mods that edit it do nothing.<br>1.1.0 is tested in RPCS3 only. |
| PS2 brightness | 1.1.0 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: this version on a real PS3.<br>The brightness slider changes less than before, as on the PS2. |
| PS2 transparency | 1.1.0 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: this version on a real PS3.<br>Those objects are drawn twice: 15 to 40% more work for the graphics chip where there are many plants. |
| PS2 building light | 1.1.1 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: this version on a real PS3.<br>Transparent pixels can still differ by one colour step: the PS3's hardware rounds when it blends.<br>Water, neon and scrolling signs need the patch UV animations on buildings.<br>Replaces mods/PS3Cache.dat: another mod that changes the shaders cannot be used with it. |
| PS2 ped light | 1.2.2 | Approved | Tested: weapons and objects are right on a real PS3 (diechrist).<br>Replaces mods/PS3Cache.dat: another mod that changes the shaders cannot be used with it. |
| CJ's light with a weapon in hand | 1.0.0 | Approved | - |
| Weapons behind grass | 1.0.0 | Approved | - |
| PS2 point lights | 1.0.2 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: this version on a real PS3.<br>Replaces mods/PS3Cache.dat: another mod that changes the shaders cannot be used with it. |
| PS2 shadows | 1.0.3 | Approved | Tested in RPCS3 only, not on a console. |
| PS2 cars | 2.8.1 | Approved | Tested: phoonsz played this version in RPCS3 and confirmed it.<br>Not tested: the light of scaled wheels and the tuning parts in the game; and this version on a real PS3.<br>Known problem: the police car of the first cutscene still differs a little: a dark V in the headlight and a thin bright frame around it.<br>In fog, reflections can differ from the PS2 by a tiny amount.<br>Replaces mods/PS3Cache.dat: another mod that changes the shaders cannot be used with it. |
| Glass of vehicles from every side | 1.1.0 | Approved | 1.1.0 is tested in RPCS3 only. |
| PS2 faces and bodies | 1.2.0 | Approved | Tested in RPCS3 only, not on a console. |
| PS2 sun: glare and dimming | 1.3.0 | Approved | Tested: phoonsz played this version in RPCS3 and confirmed it.<br>Not tested: on a real PS3.<br>If you know the PC version, a glow drawn over objects may look odd.<br>The picture gets darker when the sun is in view (as intended). |
| PS2 moon phases | 1.0.0 | Approved | Not yet confirmed on a console. |
| PS2 weather effects | 1.2.0 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: this version on a real PS3. |
| PS2 rain grain | 1.0.0 | Approved | Tested in RPCS3 only, not yet on a console. |
| PS2 sea without the square | 1.2.0 | Approved | Tested in RPCS3 only, not on a console.<br>Aiming and first person show a narrower view than before, as in PCSX2.<br>Made for 16:9 TVs. |
| Post effects | 1.1.0 | Approved | Some extra GPU work while an effect is on screen. |
| PS2 bloom | 1.3.1 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: on a real PS3.<br>Known problem: in strong orange light, parts that are already white get up to a tenth less glow than on the PS2.<br>Heavy: about six full screens of extra work each frame; can lower the frame rate. |
| PS2 soft picture | 1.1.0 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: on a real PS3.<br>The picture looks less sharp. That is the PS2, but not everyone likes it. |
| PS2 grain | 1.1.0 | Approved | - |
| PS2 goggles | 1.0.2 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: on a real PS3. |
| PS2 heat shimmer | 1.0.2 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: on a real PS3. |
| PS2 draw distance | 1.2.0 | Approved | Tested: 1.0.0 (confirmed); 1.1.0 runs in RPCS3 together with the PS2 map; 1.2.0 (tall buildings) in RPCS3.<br>Not tested: this version on a real PS3.<br>Known problem: single objects can still appear a little nearer or farther than on the PS2: the PS3 counts their distance with other numbers.<br>It only matches the PS2 with your PS2 timecyc.dat in mods. |
| Colour and lines of sign texts | 1.1.0 | Approved | Tested: phoonsz played this version in RPCS3 and confirmed it.<br>Not tested: on a real PS3. |
| PS2 light on buildings | 1.3.0 | Approved | Tested: phoonsz played this version in RPCS3 and approved it.<br>Not tested: this version on a real PS3.<br>Needs your PS2 game folder and GTASAtool 1.4.2 or newer in Game folders. |
| Textures with the same name | 1.3.1 | Approved | Tested: phoonsz played this version in RPCS3 and confirmed it.<br>Not tested: on a real PS3.<br>Adds about 50 textures to the game's texture files. |
| UV animations on buildings | 1.0.0 | Approved | Replaces mods/PS3Cache.dat (made together with the other shader patches when they are on).<br>Tested in RPCS3 only, not yet on a console. |
| PS2 grass table | 1.1.0 | Approved | Does nothing visible alone. |
| PS2 grass | 2.1.0 | Approved | Tested on a real PS3 by diechrist (2.1.0).<br>Known problem: with a single blade card in front of you, looking toward distant grass, the far grass can look as if it stood in front of the ground next to it.<br>Costs a lot of GPU: use it together with GPU tiled memory and Lighter woods and clouds.<br>Needs grass models and textures in mods; the program makes them from your own games with your gtatool. |
| Grass memory | 1.0.0 | Approved | - |
| No more slowdown in busy streets | 1.0.0 | Approved | No difference in an emulator.<br>Thick grass (the woods near Whetstone) can still fall to 23-27 frames a second. |
| Less work for every draw | 1.0.0 | Approved | A small gain: alone it is hardly felt.<br>No difference in an emulator. |
| No full stop in thick grass | 1.0.0 | Approved | Alone it does not bring the thickest woods to 30 frames a second: the graphics chip itself is the limit there. |
| Nothing is painted for empty points | 1.0.0 | Approved | Alone the gain is small; together with Lighter woods and clouds the woods run well. |
| PS2 frame pacing | 1.1.0 | Approved | Does not make a slow scene faster: where the game cannot keep 30 fps it still drops.<br>A picture that is ready early waits up to one refresh more.<br>Tested in RPCS3 only, not on a console. |
| Lighter woods and clouds | 1.2.3 | Approved | Not the same picture to the last point: small steps of two points at the edges in front of high clouds.<br>No difference in speed in most emulators.<br>The versions since 1.1.0 (no outline around people in thick grass) are tested in RPCS3 only; that may cost the graphics chip about 3 ms in the woods. |
| Glow and colours with less work | 1.0.0 | Approved | - |
| GPU tiled memory | 1.5.1 | Approved | Uses somewhat more video memory. |
| Block game updates | 1.0.0 | Approved | Needs your PS3 game folder: it changes PARAM.SFO there (the original is kept). |
