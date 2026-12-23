/* PS2 stream tracks (SPU2 ADPCM, 24000 Hz stereo) -> MP3 48000 Hz stereo, with the MP3 encoder that comes with Windows.
   adpcm2mp3 IN.PAK OUTDIR KBPS trim  < lines "number offset size"      (trim 1 = drop the digital silence at the end)
   adpcm2mp3 -d IN.mp3 OUT.raw                                          (decode with Windows, for checks)
   A track on the disc: 8000 bytes of beats, 8 x (bytes per channel, rate), channel count, then blocks. Block with 2
   channels: 64 KB L, 64 KB R, 4 KB empty (2026-12-23: missed at first, 0.3 s of wrong sound every 4.8 s). Block with 4
   channels: 2 KB bass L, 2 KB bass R (a 750 Hz copy of the bass for the radio's bass setting: patch_ps2audio.py makes it in the game), 64 KB L, 64 KB R.
   The first MP3 frame is an "Info" frame with the exact encoder delay and padding: mpg123 then plays exactly the
   samples of the disc, so loops and joints have no gap. Upsampling x2: the SPU2's own
   four point interpolation (2026-12-23, before that a 64 tap sinc), as the PS2 plays them. */
#include "tables.h"          /* GAUSS: ghidra/scripts/ps2audio, build.py gives the folder */
#include <windows.h>
#include <initguid.h>
#include <mfapi.h>
#include <mfidl.h>
#include <mfreadwrite.h>
#include <mferror.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#define CK(x) do{HRESULT h_=(x);if(FAILED(h_)){fprintf(stderr,"error %08lx line %d\n",(unsigned long)h_,__LINE__);exit(1);}}while(0)
#define ENC_DELAY 672          /* samples the Windows encoder adds, without the 529 of the decoder (measured: see README.md) */
typedef unsigned char u8; typedef short s16;

static int decode(wchar_t *in, wchar_t *out) {
    IMFSourceReader *r; IMFMediaType *t, *c; UINT32 sr = 0, ch = 0;
    CK(MFCreateSourceReaderFromURL(in, 0, &r)); CK(MFCreateMediaType(&t));
    t->lpVtbl->SetGUID(t, &MF_MT_MAJOR_TYPE, &MFMediaType_Audio); t->lpVtbl->SetGUID(t, &MF_MT_SUBTYPE, &MFAudioFormat_PCM);
    t->lpVtbl->SetUINT32(t, &MF_MT_AUDIO_BITS_PER_SAMPLE, 16);
    CK(r->lpVtbl->SetCurrentMediaType(r, MF_SOURCE_READER_FIRST_AUDIO_STREAM, 0, t));
    CK(r->lpVtbl->GetCurrentMediaType(r, MF_SOURCE_READER_FIRST_AUDIO_STREAM, &c));
    c->lpVtbl->GetUINT32(c, &MF_MT_AUDIO_SAMPLES_PER_SECOND, &sr); c->lpVtbl->GetUINT32(c, &MF_MT_AUDIO_NUM_CHANNELS, &ch);
    FILE *f = _wfopen(out, L"wb");
    for (;;) {
        DWORD fl = 0; IMFSample *s = 0;
        CK(r->lpVtbl->ReadSample(r, MF_SOURCE_READER_FIRST_AUDIO_STREAM, 0, 0, &fl, 0, &s));
        if (s) { IMFMediaBuffer *b; BYTE *p; DWORD l; CK(s->lpVtbl->ConvertToContiguousBuffer(s, &b)); b->lpVtbl->Lock(b, &p, 0, &l);
            fwrite(p, 1, l, f); b->lpVtbl->Unlock(b); b->lpVtbl->Release(b); s->lpVtbl->Release(s); }
        if (fl & MF_SOURCE_READERF_ENDOFSTREAM) break;
    }
    fclose(f); printf("%u %u\n", sr, ch); return 0;
}

static u8 *mp3; static size_t mp3n, mp3cap;
static void take(IMFTransform *e, DWORD outsize) {
    for (;;) {
        MFT_OUTPUT_DATA_BUFFER o = {0}; DWORD st; IMFMediaBuffer *b; IMFSample *s; BYTE *p; DWORD l;
        CK(MFCreateSample(&s)); CK(MFCreateMemoryBuffer(outsize, &b)); s->lpVtbl->AddBuffer(s, b); o.pSample = s;
        HRESULT h = e->lpVtbl->ProcessOutput(e, 0, 1, &o, &st);
        if (h == MF_E_TRANSFORM_NEED_MORE_INPUT) { b->lpVtbl->Release(b); s->lpVtbl->Release(s); return; }
        CK(h); b->lpVtbl->Lock(b, &p, 0, &l);
        if (mp3n + l > mp3cap) { mp3cap = (mp3n + l) * 2; mp3 = realloc(mp3, mp3cap); }
        memcpy(mp3 + mp3n, p, l); mp3n += l; b->lpVtbl->Unlock(b); b->lpVtbl->Release(b); s->lpVtbl->Release(s);
    }
}

/* pcm: n stereo samples at 48000 Hz -> mp3/mp3n, whole frames */
static void encode(const s16 *pcm, size_t n, int kbps) {
    MFT_REGISTER_TYPE_INFO oi = {MFMediaType_Audio, MFAudioFormat_MP3}; IMFActivate **act; UINT32 na; IMFTransform *e; IMFMediaType *t = 0, *in;
    CK(MFTEnumEx(MFT_CATEGORY_AUDIO_ENCODER, MFT_ENUM_FLAG_ALL, 0, &oi, &act, &na)); if (!na) { fprintf(stderr, "no MP3 encoder\n"); exit(1); }
    CK(act[0]->lpVtbl->ActivateObject(act[0], &IID_IMFTransform, (void **)&e));
    CK(MFCreateMediaType(&t)); t->lpVtbl->SetGUID(t, &MF_MT_MAJOR_TYPE, &MFMediaType_Audio); t->lpVtbl->SetGUID(t, &MF_MT_SUBTYPE, &MFAudioFormat_MP3);
    t->lpVtbl->SetUINT32(t, &MF_MT_AUDIO_NUM_CHANNELS, 2); t->lpVtbl->SetUINT32(t, &MF_MT_AUDIO_SAMPLES_PER_SECOND, 48000);
    t->lpVtbl->SetUINT32(t, &MF_MT_AUDIO_AVG_BYTES_PER_SECOND, kbps * 125);
    IMFMediaType *q; int ok = 0;
    for (DWORD i = 0; SUCCEEDED(e->lpVtbl->GetOutputAvailableType(e, 0, i, &q)); i++) {
        UINT32 r = 0, c = 0, a = 0; q->lpVtbl->GetUINT32(q, &MF_MT_AUDIO_SAMPLES_PER_SECOND, &r); q->lpVtbl->GetUINT32(q, &MF_MT_AUDIO_NUM_CHANNELS, &c);
        q->lpVtbl->GetUINT32(q, &MF_MT_AUDIO_AVG_BYTES_PER_SECOND, &a);
        if (r == 48000 && c == 2 && a == (UINT32)kbps * 125) { CK(e->lpVtbl->SetOutputType(e, 0, q, 0)); ok = 1; break; }
        q->lpVtbl->Release(q);
    }
    if (!ok) { fprintf(stderr, "the encoder has no 48000 Hz stereo at %d kbps\n", kbps); exit(1); }
    CK(MFCreateMediaType(&in)); in->lpVtbl->SetGUID(in, &MF_MT_MAJOR_TYPE, &MFMediaType_Audio); in->lpVtbl->SetGUID(in, &MF_MT_SUBTYPE, &MFAudioFormat_PCM);
    in->lpVtbl->SetUINT32(in, &MF_MT_AUDIO_BITS_PER_SAMPLE, 16); in->lpVtbl->SetUINT32(in, &MF_MT_AUDIO_NUM_CHANNELS, 2);
    in->lpVtbl->SetUINT32(in, &MF_MT_AUDIO_SAMPLES_PER_SECOND, 48000); in->lpVtbl->SetUINT32(in, &MF_MT_AUDIO_BLOCK_ALIGNMENT, 4);
    in->lpVtbl->SetUINT32(in, &MF_MT_AUDIO_AVG_BYTES_PER_SECOND, 192000);
    CK(e->lpVtbl->SetInputType(e, 0, in, 0));
    MFT_OUTPUT_STREAM_INFO si; CK(e->lpVtbl->GetOutputStreamInfo(e, 0, &si)); DWORD os = si.cbSize < 8192 ? 8192 : si.cbSize;
    e->lpVtbl->ProcessMessage(e, MFT_MESSAGE_NOTIFY_BEGIN_STREAMING, 0); mp3n = 0;
    for (size_t i = 0; i < n;) {
        size_t k = n - i > 1152 ? 1152 : n - i; IMFSample *s; IMFMediaBuffer *b; BYTE *p;
        CK(MFCreateSample(&s)); CK(MFCreateMemoryBuffer(k * 4, &b)); b->lpVtbl->Lock(b, &p, 0, 0); memcpy(p, pcm + 2 * i, k * 4); b->lpVtbl->Unlock(b);
        b->lpVtbl->SetCurrentLength(b, k * 4); s->lpVtbl->AddBuffer(s, b); s->lpVtbl->SetSampleTime(s, (LONGLONG)i * 10000000 / 48000);
        s->lpVtbl->SetSampleDuration(s, (LONGLONG)k * 10000000 / 48000);
        HRESULT h; while ((h = e->lpVtbl->ProcessInput(e, 0, s, 0)) == MF_E_NOTACCEPTING) take(e, os);
        CK(h); take(e, os); b->lpVtbl->Release(b); s->lpVtbl->Release(s); i += k;
    }
    e->lpVtbl->ProcessMessage(e, MFT_MESSAGE_COMMAND_DRAIN, 0); take(e, os);
    e->lpVtbl->Release(e); in->lpVtbl->Release(in); q->lpVtbl->Release(q); t->lpVtbl->Release(t);
    for (UINT32 i = 0; i < na; i++) act[i]->lpVtbl->Release(act[i]);
    CoTaskMemFree(act);
}

static void adpcm(const u8 *b, size_t bytes, int *st, float *o) {
    static const int F[5][2] = {{0, 0}, {60, 0}, {115, -52}, {98, -55}, {122, -60}}; int s1 = st[0], s2 = st[1];
    for (size_t i = 0; i + 16 <= bytes; i += 16) {
        int p = b[i] >> 4, sh = b[i] & 15; if (p > 4) p = 0; if (sh > 12) sh = 9;
        for (int j = 0; j < 28; j++) {
            int x = b[i + 2 + j / 2] >> (j & 1 ? 4 : 0) & 15; if (x > 7) x -= 16;
            int v = ((x << 12) >> sh) + ((s1 * F[p][0] + s2 * F[p][1] + 32) >> 6);
            v = v < -32768 ? -32768 : v > 32767 ? 32767 : v; *o++ = v; s2 = s1; s1 = v;
        }
    }
    st[0] = s1; st[1] = s2;
}

static void be32(u8 *p, unsigned v) { p[0] = v >> 24; p[1] = v >> 16; p[2] = v >> 8; p[3] = v; }
static s16 clip(double v) { v = floor(v + .5); return v < -32768 ? -32768 : v > 32767 ? 32767 : (s16)v; }

int wmain(int a, wchar_t **v) {
    CoInitializeEx(0, 0); CK(MFStartup(MF_VERSION, 0));
    if (a == 4 && !wcscmp(v[1], L"-d")) return decode(v[2], v[3]);
    if (a != 5) { fprintf(stderr, "see the source\n"); return 2; }
    int kbps = _wtoi(v[3]), trim = _wtoi(v[4]), num; long long off, size; FILE *f = _wfopen(v[1], L"rb");
    while (scanf("%d %lld %lld", &num, &off, &size) == 3) {
        size += 8068;                                                  /* the table counts the blocks only */
        u8 *d = malloc(size); _fseeki64(f, off, SEEK_SET); if (fread(d, 1, size, f) != (size_t)size) { fprintf(stderr, "short read %d\n", num); return 1; }
        unsigned *e = (unsigned *)(d + 8000); int nc = e[16] & 0xFFFF; unsigned len = e[2 * nc - 2], rate = e[2 * nc - 1];
        size_t bass = nc == 4 ? 4096 : 0, blk = 135168, n = 0;     /* 2 channels: 4 KB of nothing at the end of each block */
        if ((nc != 2 && nc != 4) || rate != 24000) { fprintf(stderr, "track %d: %d channels %u Hz\n", num, nc, rate); return 1; }
        float *c[2] = {calloc(len / 16 * 28 + 64, 4), calloc(len / 16 * 28 + 64, 4)}; int st[2][2] = {{0}};
        for (size_t p = 8068, done = 0; done < len; p += blk) {
            size_t k = len - done > 65536 ? 65536 : len - done; k &= ~(size_t)15;
            if (!k || p + bass + 65536 + k > (size_t)size) { fprintf(stderr, "track %d: cut at %zu of %u\n", num, done, len); return 1; }
            for (int q = 0; q < 2; q++) adpcm(d + p + bass + 65536 * q, k, st[q], c[q] + n);
            n += k / 16 * 28; done += k;
        }
        if (trim) while (n > 24000 && c[0][n - 1] == 0 && c[1][n - 1] == 0) n--;
        size_t total = 2 * n, feed = (total + 5 * 1152) / 1152 * 1152; s16 *pcm = calloc(feed, 4);
        for (int q = 0; q < 2; q++) for (size_t i = 0; i < n; i++) {
            /* 24000 -> 48000 Hz as the SPU2 does it: its four point interpolation at 0 and at half a sample */
            float x0 = i ? c[q][i - 1] : 0, *x = c[q] + i;
            for (int k = 0; k < 256; k += 128) pcm[4 * i + k / 64 + q] = clip(GAUSS[255 - k] * x0 + GAUSS[511 - k] * x[0] + GAUSS[256 + k] * x[1] + GAUSS[k] * x[2]);
        }
        encode(pcm, feed, kbps);
        unsigned fs = 144000u * kbps / 48000, frames = mp3n / fs; long pad = (long)frames * 1152 - ENC_DELAY - (long)total;
        if (mp3n % fs || mp3[0] != 0xFF || (mp3[1] & 0xFE) != 0xFA) { fprintf(stderr, "track %d: unexpected frames %02x%02x %zu\n", num, mp3[0], mp3[1], mp3n); return 1; }
        while (pad >= 4096 - 1152) { frames--; pad -= 1152; }        /* whole frames of silence */
        if (pad < 529) { fprintf(stderr, "track %d: padding %ld\n", num, pad); return 1; }
        u8 *x = calloc(fs, 1); memcpy(x, mp3, 4); x[2] &= ~2; x[1] |= 1; u8 *p = x + 36; memcpy(p, "Info", 4); be32(p + 4, 15); be32(p + 8, frames);
        be32(p + 12, fs * (frames + 1)); for (int i = 0; i < 100; i++) p[16 + i] = i * 256 / 100; be32(p + 116, 0); memcpy(p + 120, "LAME3.100", 9); p[129] = 1;
        p[139] = 0; p[140] = kbps > 255 ? 255 : kbps; p[141] = ENC_DELAY >> 4; p[142] = (ENC_DELAY & 15) << 4 | pad >> 8; p[143] = pad;
        wchar_t nm[600]; swprintf(nm, 600, L"%ls/Track_%03d.mp3", v[2], num); FILE *g = _wfopen(nm, L"wb"); if (!g) return 1;
        fwrite(x, 1, fs, g); fwrite(mp3, 1, (size_t)fs * frames, g); fclose(g);
        printf("%d %zu %u %ld\n", num, total, frames, pad); fflush(stdout); free(x); free(pcm); free(c[0]); free(c[1]); free(d);
    }
    return 0;
}
