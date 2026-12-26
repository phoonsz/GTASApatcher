/* env1Frame = RotX 33, then RotY -33, then RotZ 66 (PS2 v1.03 INIT.NM file offsets 0xfb90, 0xfbd0, 0xfbe8; also in
   2C6BE434). SkyGfx has 50 for the last one: wrong. The numbers are the frame the PS2 built (RAM 0xc6b2d0, inverse 0x864630) */
static const float R[3][3] = {
  {0.341118127f, 0.766163647f, 0.544638991f},
  {-0.886814594f, 0.0701316893f, 0.456772715f},
  {0.311766207f, -0.638807237f, 0.703368366f}
};
