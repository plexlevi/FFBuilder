"""cmd_macros – FFmpeg parancssablon helyőrzők feloldása.

Támogatott tokenek:
    {input}              → idézett bemeneti fájl elérési útja
    {output}             → idézett kimeneti fájl elérési útja
    {output}.ext         → {output} feloldása, az .ext felülírja a formátumot
    {map_channel: <params>}  → minden hangcsatorna külön mono WAV-ba
                               (modern: -filter_complex channelsplit + -map)
    {map_streams: <params>}   → minden hangsáv külön fájlba, kiosztás megőrzésével
                               (kiterjesztés a -c:a értékéből automatikusan)
    {recode_audio: <params>}  → a videó összes hangsávját átkonvertálja, a videó érintetlen marad
                               pl. {recode_audio: -c:a aac -b:a 256k -ar 48000}
                               minden sávhoz explicit -map 0:a:N, nincs -c:v
    {compat_audio}            → minden hangsáv Apple/Chromecast-kompatibilissé tétele
                               aac_at (mac) / aac + AC3 surround, explicit -ac, disposition
    {compat_subs}             → feliratok mov_text-ként, per-sáv title + language metaadat
    {burn_subtitles}          → oldalsó .srt/.ass/.ssa/.vtt felirat beégetése (subtitles filter)
    {burn_timecode[:pos]}     → futó HH:MM:SS:FF timecode beégetése (drawtext; pos: top-left,
                                top-center, top-right, bottom-center, bottom-right)
    {watermark_image}         → vízjel PNG útvonala (~/Documents/FFBuilder/watermark.png vagy beépített)
    {bitrate}                 → a bemeneti videó eredeti bitrátája (pl. 4665k)
    {codec} / {codec:hevc} / {codec:av1} → GPU gyorsított encoder, ha elérhető, különben szoftveres
                                (libx264 / libx265 / libsvtav1); explicit encoder is megadható
"""

from __future__ import annotations

import json
import os
import platform as _platform
import re
import shlex
import subprocess
from collections import OrderedDict
from pathlib import Path


def quote_if_needed(value: str) -> str:
    """Idézőjelbe teszi az értéket, ha szóközt, idézőjelet vagy backslash-t tartalmaz."""
    if re.search(r'[\s"\'\\]', value):
        return '"' + value.replace('"', '\\"') + '"'
    return value


def ensure_overwrite_flag(command: str) -> str:
    """Biztosítja, hogy a parancs tartalmazza a ``-y`` kapcsolót.

    A kapcsolót a program neve után szúrja be, a parancs többi részét
    változatlanul hagyja. Ha már szerepel benne, nem duplikálja.
    """
    cmd = str(command or "")
    stripped = cmd.strip()
    if not stripped:
        return cmd

    try:
        tokens = shlex.split(stripped)
    except ValueError:
        return cmd
    if "-y" in tokens:
        return cmd

    length = len(cmd)
    index = 0
    while index < length and cmd[index].isspace():
        index += 1
    if index >= length:
        return cmd

    if cmd[index] in "\"'":
        quote = cmd[index]
        index += 1
        while index < length:
            char = cmd[index]
            if char == "\\" and index + 1 < length:
                index += 2
                continue
            if char == quote:
                index += 1
                break
            index += 1
    else:
        while index < length and not cmd[index].isspace():
            index += 1

    return cmd[:index] + " -y" + cmd[index:]


def replace_path(cmd: str, old_path: str, new_path: str) -> str:
    """Egy konkrét útvonal cseréje a parancsban (idézőjelezett és nyers alakban).

    A kézzel szerkesztett parancs megőrzésekor csak a bemeneti/kimeneti
    útvonalakat cseréljük le, a parancs többi része változatlan marad.
    """
    old_path = str(old_path or "")
    new_path = str(new_path or "")
    if not old_path or not new_path or old_path == new_path:
        return cmd

    quoted_new = quote_if_needed(new_path)
    quoted_old = quote_if_needed(old_path)

    # If the old path itself needs quoting, the command normally contains the
    # quoted token. Replace the whole token so we never produce ""path"".
    if quoted_old != old_path and quoted_old in cmd:
        return cmd.replace(quoted_old, quoted_new)

    replaced = False
    for quote in ('"', "'"):
        token = quote + old_path + quote
        if token in cmd:
            cmd = cmd.replace(token, quoted_new)
            replaced = True
    if replaced:
        return cmd

    return cmd.replace(old_path, quoted_new)


def expand_input(cmd: str, input_path: str) -> str:
    """`{input}` → idézett bemeneti útvonal. Ha üres, a token marad."""
    if input_path:
        return cmd.replace("{input}", quote_if_needed(input_path))
    return cmd


def expand_output(cmd: str, output_path: str, fallback_fmt: str = "mp4") -> str:
    """`{output}[.ext]` → idézett kimeneti útvonal, vagy `{output}.<fallback_fmt>`.

    Ha az output_path üres, a token megmarad a fallback formátummal kiegészítve,
    hogy a parancs-előnézetben látható legyen a várható kiterjesztés.
    """
    if output_path:
        quoted = quote_if_needed(output_path)
        # Use a callable replacement so backslashes in Windows paths are not
        # interpreted as regex replacement escapes (e.g. \\U -> bad escape).
        return re.sub(r"\{output\}(\.\w+)?", lambda _match: quoted, cmd)
    return re.sub(r"\{output\}(\.\w+)?", f"{{output}}.{fallback_fmt}", cmd)


# Csatornaszám → standard FFmpeg layout név fallback (ha ffprobe nem adja meg)
_CHANNEL_COUNT_TO_LAYOUT: dict[int, str] = {
    1: "mono",
    2: "stereo",
    3: "2.1",
    4: "4.0",
    5: "5.0",
    6: "5.1",
    7: "6.1",
    8: "7.1",
}


_STREAM_CACHE: "OrderedDict[tuple[str, int, int], list[dict]]" = OrderedDict()
_STREAM_CACHE_LIMIT = 64


def _probe_streams(input_path: str, ffprobe_bin: str) -> list[dict]:
    """Cached ffprobe stream list for *input_path* (keyed by path, mtime, size).

    Template macro expansion runs on every command-preview refresh (including
    each keystroke in the output path field), so spawning ffprobe each time is
    unnecessarily expensive.
    """
    if not input_path or not ffprobe_bin:
        return []
    cache_key: tuple[str, int, int] | None = None
    try:
        st = os.stat(input_path)
        cache_key = (input_path, int(st.st_mtime_ns), int(st.st_size))
        cached = _STREAM_CACHE.get(cache_key)
        if cached is not None:
            _STREAM_CACHE.move_to_end(cache_key)
            return cached
    except OSError:
        pass

    try:
        result = subprocess.run(
            [
                ffprobe_bin,
                "-v", "error",
                "-print_format", "json",
                "-show_entries",
                "stream=index,codec_type,codec_name,channels,channel_layout,"
                "sample_rate,sample_fmt,bits_per_sample,bits_per_raw_sample,bit_rate:"
                "stream_tags=language,title",
                input_path,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        if result.returncode != 0:
            return []
        payload = json.loads(result.stdout or "{}")
        streams = [
            s for s in payload.get("streams", []) if isinstance(s, dict)
        ]
    except Exception:
        return []

    if cache_key is not None:
        _STREAM_CACHE[cache_key] = streams
        _STREAM_CACHE.move_to_end(cache_key)
        while len(_STREAM_CACHE) > _STREAM_CACHE_LIMIT:
            _STREAM_CACHE.popitem(last=False)
    return streams


def get_audio_channels(input_path: str, ffprobe_bin: str) -> list[tuple[int, int, str, str]]:
    """Visszaadja a bemeneti fájl hangsávjait: (audio_idx, csatornaszám, channel_layout, codec_name)."""
    try:
        streams: list[tuple[int, int, str, str]] = []
        # audio_idx = audio-relatív sorrend (0, 1, 2, …) — ez kell a filter_complex [0:a:N]-hez,
        # NEM a globális stream index, amit ffprobe az "index" mezőben ad vissza.
        audio_streams = [
            s for s in _probe_streams(input_path, ffprobe_bin)
            if str(s.get("codec_type", "")) == "audio"
        ]
        for audio_idx, stream in enumerate(audio_streams):
            num_channels = int(stream.get("channels", 1) or 1)
            layout = str(stream.get("channel_layout", "") or "").strip()
            if not layout:
                layout = _CHANNEL_COUNT_TO_LAYOUT.get(num_channels, f"{num_channels}c")
            codec_name = str(stream.get("codec_name", "") or "").strip().lower()
            streams.append((audio_idx, num_channels, layout, codec_name))
        return streams
    except Exception:
        return []


def expand_map_channel(cmd: str, input_path: str, ffprobe_bin: str) -> str:
    """`{map_channel: <extra>}` → -filter_complex channelsplit + -map per csatorna.

    A deprecated -map_channel modern kiváltója.

    Példa: `{map_channel: -c:a pcm_s24le -ar 48000}` (1 stereo stream):
        -filter_complex "[0:a:0]channelsplit=channel_layout=stereo[a0c0][a0c1]"
        -map "[a0c0]" -c:a pcm_s24le -ar 48000 "audio1.wav"
        -map "[a0c1]" -c:a pcm_s24le -ar 48000 "audio2.wav"
    """
    def _replace(match: re.Match) -> str:
        extra_params = match.group(1).strip()
        if not input_path:
            return match.group(0)

        streams = get_audio_channels(input_path, ffprobe_bin)
        if not streams:
            return ""

        p = Path(input_path)
        stem = p.stem or "audio"
        directory = p.parent

        filter_parts: list[str] = []
        output_tags: list[str] = []
        for stream_idx, nb_channels, layout, _codec in streams:
            tags = [f"a{stream_idx}c{i}" for i in range(nb_channels)]
            tags_str = "".join(f"[{t}]" for t in tags)
            filter_parts.append(
                f"[0:a:{stream_idx}]channelsplit=channel_layout={layout}{tags_str}"
            )
            output_tags.extend(tags)

        filter_complex = ";".join(filter_parts)
        chunks: list[str] = [f'-filter_complex "{filter_complex}"']

        for n, tag in enumerate(output_tags, start=1):
            out_file = quote_if_needed(str(directory / f"{stem}_audio{n}.wav"))
            part = f'-map "[{tag}]"'
            if extra_params:
                part += f" {extra_params}"
            part += f" {out_file}"
            chunks.append(part)

        return " ".join(chunks)

    return re.sub(r"\{map_channel\s*:\s*([^}]+)\}", _replace, cmd)


# Codec neve → kimeneti fájlkiterjesztés
_CODEC_TO_EXT: dict[str, str] = {
    "aac": "aac",
    "libfdk_aac": "aac",
    "libmp3lame": "mp3",
    "mp3": "mp3",
    "ac3": "ac3",
    "eac3": "eac3",
    "flac": "flac",
    "libopus": "opus",
    "opus": "opus",
    "libvorbis": "ogg",
    "dts": "dts",
    "truehd": "thd",
    "copy": "mka",
}


def _ext_from_params(extra_params: str) -> str:
    """A -c:a értékéből meghatározza a kimeneti fájlkiterjesztést."""
    m = re.search(r'-c:a\s+(\S+)', extra_params)
    if m:
        codec = m.group(1).lower()
        if codec.startswith("pcm_"):
            return "wav"
        return _CODEC_TO_EXT.get(codec, "aac")
    return "aac"


def expand_map_streams(cmd: str, input_path: str, ffprobe_bin: str) -> str:
    """`{map_streams: <extra>}` → -map per audio streamenként, külön fájlba.

    A csatornakiosztást megőrzi; codec és egyéb paraméterek az extra részből.
    A kimeneti fájlkiterjesztést a -c:a értékéből automatikusan határozza meg.

    Példa: `{map_streams: -c:a aac -b:a 256k -ar 48000}` (2 stream esetén):
        -map 0:a:0 -c:a aac -b:a 256k -ar 48000 "film_audio1.aac"
        -map 0:a:1 -c:a aac -b:a 256k -ar 48000 "film_audio2.aac"
    """
    def _replace(match: re.Match) -> str:
        extra_params = match.group(1).strip()
        if not input_path:
            return match.group(0)

        streams = get_audio_channels(input_path, ffprobe_bin)
        if not streams:
            return ""

        p = Path(input_path)
        stem = p.stem or "audio"
        directory = p.parent
        ext = _ext_from_params(extra_params)

        chunks: list[str] = []
        for audio_idx, _nb_channels, _layout, _codec in streams:
            out_file = quote_if_needed(str(directory / f"{stem}_audio{audio_idx + 1}.{ext}"))
            part = f"-map 0:a:{audio_idx}"
            if extra_params:
                part += f" {extra_params}"
            part += f" {out_file}"
            chunks.append(part)

        return " ".join(chunks)

    return re.sub(r"\{map_streams\s*:\s*([^}]+)\}", _replace, cmd)


def expand_recode_audio(cmd: str, input_path: str, ffprobe_bin: str) -> str:
    """`{recode_audio: <extra>}` → minden hangsávhoz explicit -map 0:a:N + a megadott paraméterek.

    Nem ad hozzá videó-kódolót; a sablon kezeli a videót.

    Példa: `{recode_audio: -c:a aac -b:a 256k -ar 48000}` (2 hangsáv esetén):
        -map 0:a:0 -c:a:0 aac -b:a 256k -ar 48000 -map 0:a:1 -c:a:1 aac -b:a 256k -ar 48000
    """
    def _replace(match: re.Match) -> str:
        extra_params = match.group(1).strip()
        if not input_path:
            # Ha nincs input fájl (előnézet mód), egyszerű -map 0:a marad
            return f"-map 0:a {extra_params}".strip()

        streams = get_audio_channels(input_path, ffprobe_bin)
        if not streams:
            return f"-map 0:a {extra_params}".strip()

        # Extra paraméterekből a -c:a értéket kiemeljük, a többi paraméter közös marad
        # Minden sávhoz: -map 0:a:N -c:a:N <codec> <tobb_param>
        # A -c:a <codec> részt per-stream indexelésre alakítjuk, a többi átmarad.
        codec_match = re.search(r'-c:a\s+(\S+)', extra_params)
        if codec_match:
            codec = codec_match.group(1)
            other_params = re.sub(r'-c:a\s+\S+', '', extra_params).strip()
        else:
            codec = None
            other_params = extra_params

        chunks: list[str] = []
        for audio_idx, _nb_channels, _layout, _codec in streams:
            part = f"-map 0:a:{audio_idx}"
            if codec:
                part += f" -c:a:{audio_idx} {codec}"
            if other_params:
                part += f" {other_params}"
            chunks.append(part)

        return " ".join(chunks)

    return re.sub(r"\{recode_audio\s*:\s*([^}]+)\}", _replace, cmd)


# macOS: natív AudioToolbox AAC encoder (jobb Apple-kompatibilitás); egyéb: libavcodec aac
_AAC_CODEC = "aac_at" if _platform.system() == "Darwin" else "aac"

# Codecs that are natively compatible with Apple devices and Chromecast
_COMPAT_COPY_CODECS: frozenset[str] = frozenset({"aac", "ac3", "eac3", "mp3"})
# Surround codecs not Apple/Chromecast compatible → stereo downmix only
_SURROUND_DOWNMIX_ONLY_CODECS: frozenset[str] = frozenset({"dts", "dca", "truehd", "mlp"})
# Surround channel count → display label
_SURROUND_LABELS: dict[int, str] = {6: "5.1", 7: "6.1", 8: "7.1", 5: "5.0", 4: "4.0"}
# ISO 639-2/B language code → display name
_LANG_NAMES: dict[str, str] = {
    "hun": "Hungarian", "eng": "English", "ger": "German", "deu": "German",
    "fra": "French",   "fre": "French",  "spa": "Spanish", "ita": "Italian",
    "jpn": "Japanese", "kor": "Korean",  "rus": "Russian", "por": "Portuguese",
    "pol": "Polish",   "cze": "Czech",   "ces": "Czech",   "slk": "Slovak",
    "rom": "Romanian", "ron": "Romanian","hrv": "Croatian","srp": "Serbian",
    "bul": "Bulgarian","ukr": "Ukrainian","zho": "Chinese","chi": "Chinese",
    "ara": "Arabic",   "tur": "Turkish", "nld": "Dutch",   "swe": "Swedish",
    "nor": "Norwegian","dan": "Danish",  "fin": "Finnish", "gre": "Greek",
}


def _lang_display(code: str) -> str:
    return _LANG_NAMES.get(code.lower(), code) if code else ""


def _clean_stream_title(title: str) -> str:
    """Eltávolítja a codec/bitrate utótagot a stream-title-ből.
    Pl. 'Commentary with James Cameron DD 2.0 @ 224 kbps' → 'Commentary with James Cameron'
    """
    cleaned = re.sub(
        r'\s+(?:DD|DTS|AC3|AAC|MP3|EAC3|TrueHD|Atmos)\s+[\d.]+(?:\s*@\s*\d+\s*kbps)?$',
        "", title, flags=re.IGNORECASE
    ).strip()
    cleaned = re.sub(r'\s+@\s*\d+\s*kbps$', "", cleaned, flags=re.IGNORECASE).strip()
    return cleaned if cleaned else title


def _compat_label(lang: str, title: str, suffix: str) -> str:
    """Generál egy emberi olvashatóságú stream-title-t.

    Prioritás: ha van language → nyelv neve + suffix
               ha van title de nincs lang → megtisztított title (suffix nélkül, már egyedi)
               különben → csak suffix
    """
    if lang and lang not in ("und", ""):
        base = _lang_display(lang)
        return f"{base} ({suffix})" if base else suffix
    if title:
        return _clean_stream_title(title)
    return suffix


def _get_compat_streams(input_path: str, ffprobe_bin: str) -> list[dict]:
    """ffprobe által lekérdezi az összes hangsáv részleteit a compat_audio tokenhez."""
    try:
        streams: list[dict] = []
        audio_streams = [
            s for s in _probe_streams(input_path, ffprobe_bin)
            if str(s.get("codec_type", "")) == "audio"
        ]
        for audio_idx, s in enumerate(audio_streams):
            tags = s.get("tags", {}) or {}
            lang = str(tags.get("language", "") or "").strip()
            title = str(tags.get("title", "") or "").strip()
            channels = int(s.get("channels", 2) or 2)
            layout = str(s.get("channel_layout", "") or "").strip()
            if not layout:
                layout = _CHANNEL_COUNT_TO_LAYOUT.get(channels, f"{channels}c")
            codec = str(s.get("codec_name", "") or "").strip().lower()
            streams.append({
                "audio_idx": audio_idx,
                "codec": codec,
                "channels": channels,
                "layout": layout,
                "lang": lang,
                "title": title,
            })
        return streams
    except Exception:
        return []


def expand_compat_audio(cmd: str, input_path: str, ffprobe_bin: str) -> str:
    """`{compat_audio}` → minden hangsáv Apple/Chromecast-kompatibilis formátumra.

    Surround stream (>2ch):
      1. Szteó AAC downmix (_AAC_CODEC, -ac 2, 256k) — iOS default
      2. Surround AC3 re-encode (ac3, -ac min(ch,6), 448k) — minden surround forráshoz
    Szteó/mono: _AAC_CODEC, -ac 2, 256k
    Csak az első sáv kap default dispositiont; nincs copy, dplii, alternate_group.
    """
    def _replace(match: re.Match) -> str:
        if not input_path:
            return match.group(0)

        streams = _get_compat_streams(input_path, ffprobe_bin)
        if not streams:
            return ""

        # 1. pass: kimeneti sávok leírójának összeállítása
        out_streams: list[dict] = []
        for s in streams:
            in_idx = s["audio_idx"]
            channels = s["channels"]
            lang = s["lang"]
            title = s["title"]
            is_surround = channels > 2

            if is_surround:
                surround_label = _SURROUND_LABELS.get(channels, f"{channels}ch")
                # 1. Szteó AAC downmix
                out_streams.append({
                    "in_idx": in_idx, "codec": _AAC_CODEC,
                    "ac": 2, "bitrate": "256k",
                    "title": _compat_label(lang, title, "Stereo"),
                    "lang": lang,
                })
                # 2. Surround AC3 — mindig re-encode (copy kerülendő: hibás fejlécet örököl)
                out_streams.append({
                    "in_idx": in_idx, "codec": "ac3",
                    "ac": min(channels, 6), "bitrate": "448k",
                    "title": _compat_label(lang, title, surround_label),
                    "lang": lang,
                })
            else:
                out_streams.append({
                    "in_idx": in_idx, "codec": _AAC_CODEC,
                    "ac": 2, "bitrate": "256k",
                    "title": _compat_label(lang, title, "Stereo"),
                    "lang": lang,
                })

        # 2. pass: dup title-ök számozása
        title_seen: dict[str, int] = {}
        for os_ in out_streams:
            title_seen[os_["title"]] = title_seen.get(os_["title"], 0) + 1
        title_counter: dict[str, int] = {}
        for os_ in out_streams:
            t = os_["title"]
            if title_seen[t] > 1:
                title_counter[t] = title_counter.get(t, 0) + 1
                os_["title"] = f"{t} {title_counter[t]}"

        # 3. pass: ffmpeg chunk-ok generálása
        chunks: list[str] = []
        for out_idx, os_ in enumerate(out_streams):
            safe_title = os_["title"].replace('"', "'")
            lang = os_["lang"]
            # Csak az első sáv kap default-ot — több default összezavarja a QuickTime-ot
            disp = "default" if out_idx == 0 else "0"
            part = f"-map 0:a:{os_['in_idx']} -c:a:{out_idx} {os_['codec']}"
            part += f" -b:a:{out_idx} {os_['bitrate']}"
            part += f" -ac:a:{out_idx} {os_['ac']}"
            part += f" -disposition:a:{out_idx} {disp}"
            part += f' -metadata:s:a:{out_idx} title="{safe_title}"'
            if lang and lang not in ("und", ""):
                part += f" -metadata:s:a:{out_idx} language={lang}"
            chunks.append(part)

        return " ".join(chunks)

    return re.sub(r"\{compat_audio\}", _replace, cmd)


def expand_compat_subs(cmd: str, input_path: str, ffprobe_bin: str) -> str:
    """`{compat_subs}` → minden feliratsáv mov_text-ként, per-sáv title + language metaadat.

    Titanic példa (hun, eng felirat):
        -map 0:s:0 -c:s:0 mov_text -metadata:s:s:0 title="Hungarian" -metadata:s:s:0 language=hun
        -map 0:s:1 -c:s:1 mov_text -metadata:s:s:1 title="English"   -metadata:s:s:1 language=eng
    """
    def _replace(match: re.Match) -> str:
        if not input_path:
            return match.group(0)
        try:
            subs = [
                s for s in _probe_streams(input_path, ffprobe_bin)
                if str(s.get("codec_type", "")) == "subtitle"
            ]
        except Exception:
            return ""

        if not subs:
            return ""

        chunks: list[str] = []
        for sub_idx, s in enumerate(subs):
            tags = s.get("tags", {}) or {}
            lang = str(tags.get("language", "") or "").strip()
            title = str(tags.get("title", "") or "").strip()
            if lang and lang not in ("und", ""):
                display = _lang_display(lang) or lang
            elif title:
                display = title
            else:
                display = f"Subtitle {sub_idx + 1}"
            safe = display.replace('"', "'")
            part = f"-map 0:s:{sub_idx} -c:s:{sub_idx} mov_text"
            part += f' -metadata:s:s:{sub_idx} title="{safe}"'
            if lang and lang not in ("und", ""):
                part += f" -metadata:s:s:{sub_idx} language={lang}"
            chunks.append(part)

        return " ".join(chunks)

    return re.sub(r"\{compat_subs\}", _replace, cmd)



def _find_sidecar_subtitle(input_path: str) -> Path | None:
    if not input_path:
        return None
    src = Path(input_path)
    stem_lower = src.stem.lower()
    parent = src.parent
    try:
        for candidate in sorted(parent.iterdir()):
            if not candidate.is_file():
                continue
            if candidate.stem.lower() == stem_lower and candidate.suffix.lower() in (
                ".srt", ".ass", ".ssa", ".vtt", ".sub",
            ):
                return candidate
    except OSError:
        pass
    for ext in (".srt", ".ass", ".ssa", ".vtt", ".sub"):
        candidate = src.with_suffix(ext)
        if candidate.exists():
            return candidate
    return None


def _escape_filter_path(path: str) -> str:
    return (
        str(path)
        .replace("\\", "/")
        .replace(":", "\\:")
        .replace("'", "\\'")
    )


def expand_burn_subtitles(cmd: str, input_path: str) -> str:
    """Replace `{burn_subtitles}` with a subtitles filter for a sidecar file.

    If no sidecar subtitle (.srt/.ass/.ssa/.vtt/.sub with the same stem) is
    found, the token expands to an empty string so the video is processed
    without burned-in subtitles.
    """
    if "{burn_subtitles}" not in cmd:
        return cmd

    def _replace(_match: re.Match) -> str:
        subtitle = _find_sidecar_subtitle(input_path)
        if subtitle is None:
            return ""
        escaped = _escape_filter_path(str(subtitle))
        return f"-vf \"subtitles='{escaped}'\""

    return re.sub(r"\{burn_subtitles\}", _replace, cmd)


def watermark_image_path() -> Path:
    """Return the user watermark override or the bundled default watermark."""
    override = Path.home() / "Documents" / "FFBuilder" / "watermark.png"
    if override.is_file():
        return override
    return Path(__file__).resolve().parents[2] / "assets" / "watermark.png"



_PROBE_TC_CACHE: "OrderedDict[tuple[str, int, int], tuple[str, str]]" = OrderedDict()
_PROBE_TC_CACHE_LIMIT = 64


def _probe_timecode_info(input_path: str, ffprobe_bin: str) -> tuple[str, str]:
    """Return (frame_rate_rational, start_timecode) for the first video stream."""
    default = ("25/1", "00:00:00:00")
    if not input_path or not ffprobe_bin:
        return default
    cache_key: tuple[str, int, int] | None = None
    try:
        st = os.stat(input_path)
        cache_key = (input_path, int(st.st_mtime_ns), int(st.st_size))
        cached = _PROBE_TC_CACHE.get(cache_key)
        if cached is not None:
            _PROBE_TC_CACHE.move_to_end(cache_key)
            return cached
    except OSError:
        pass
    fps = "25/1"
    timecode = "00:00:00:00"
    try:
        result = subprocess.run(
            [
                ffprobe_bin,
                "-v", "error",
                "-select_streams", "v:0",
                "-show_entries",
                "stream=r_frame_rate,avg_frame_rate:stream_tags=timecode:format_tags=timecode",
                "-of", "json",
                input_path,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        if result.returncode == 0:
            payload = json.loads(result.stdout or "{}")
            streams = payload.get("streams") or []
            stream = streams[0] if streams and isinstance(streams[0], dict) else {}
            for key in ("avg_frame_rate", "r_frame_rate"):
                value = str(stream.get(key, "") or "").strip()
                if re.fullmatch(r"\d+/\d+", value) and not value.startswith("0/"):
                    num, den = value.split("/", 1)
                    if int(den) > 0 and int(num) > 0:
                        fps = value
                        break
            def _tag_value(tags) -> str:
                for key, value in (tags or {}).items():
                    if str(key).lower() == "timecode":
                        return str(value or "")
                return ""

            stream_tc = _tag_value(stream.get("tags"))
            fmt_tc = _tag_value((payload.get("format") or {}).get("tags"))
            tc_value = str(stream_tc or fmt_tc or "").strip()
            if re.fullmatch(r"\d{2}:\d{2}:\d{2}[:;.]\d{2}", tc_value):
                timecode = tc_value.replace(".", ":")
    except Exception:
        pass
    if cache_key is not None:
        _PROBE_TC_CACHE[cache_key] = (fps, timecode)
        _PROBE_TC_CACHE.move_to_end(cache_key)
        while len(_PROBE_TC_CACHE) > _PROBE_TC_CACHE_LIMIT:
            _PROBE_TC_CACHE.popitem(last=False)
    return fps, timecode


def _bundled_timecode_font() -> Path:
    return Path(__file__).resolve().parents[2] / "assets" / "Tuffy-Regular.ttf"


def expand_burn_timecode(cmd: str, input_path: str, ffprobe_bin: str) -> str:
    """Replace ``{burn_timecode[:position]}`` with a drawtext timecode filter."""
    pattern = re.compile(r"\{burn_timecode(?:\s*:\s*([^}]+))?\}")
    if not pattern.search(cmd):
        return cmd

    fps, timecode = _probe_timecode_info(input_path, ffprobe_bin)
    font_path = _bundled_timecode_font()
    font_part = (
        f"fontfile='{_escape_filter_path(str(font_path))}'"
        if font_path.is_file()
        else "font='Sans'"
    )
    tc_escaped = timecode.replace(":", "\\:").replace(";", "\\;")

    def _replace(match: re.Match) -> str:
        position = str(match.group(1) or "top-center").strip().lower()
        if position in ("top-left", "topleft"):
            x_expr, y_expr = "24", "24"
        elif position in ("top-right", "topright"):
            x_expr, y_expr = "w-text_w-24", "24"
        elif position in ("top-center", "topcenter"):
            x_expr, y_expr = "(w-text_w)/2", "24"
        elif position in ("bottom-right", "bottomright"):
            x_expr, y_expr = "w-text_w-24", "h-text_h-36"
        else:
            x_expr, y_expr = "(w-text_w)/2", "h-text_h-36"
        drawtext = (
            f"drawtext={font_part}:timecode='{tc_escaped}':r={fps}"
            ":fontsize=48:fontcolor=white"
            ":box=1:boxcolor=black@0.3:boxborderw=10:fix_bounds=1"
            f":x={x_expr}:y={y_expr}"
        )
        return f"-vf \"{drawtext}\""

    return pattern.sub(_replace, cmd)

def expand_watermark_image(cmd: str) -> str:
    """Replace `{watermark_image}` with the quoted watermark PNG path."""
    if "{watermark_image}" not in cmd:
        return cmd
    quoted = quote_if_needed(str(watermark_image_path()))
    return cmd.replace("{watermark_image}", quoted)


_PROBE_BITRATE_CACHE: "OrderedDict[tuple[str, int, int], str]" = OrderedDict()
_PROBE_BITRATE_CACHE_LIMIT = 64
_CODEC_MAP_CACHE: dict[tuple[str, float], dict[str, str]] = {}
_SOFTWARE_CODEC_MAP = {"h264": "libx264", "hevc": "libx265", "av1": "libsvtav1"}


def _probe_video_bitrate(input_path: str, ffprobe_bin: str) -> str:
    """Return the source video bitrate as an FFmpeg value (e.g. ``4665k``)."""
    fallback = "5000k"
    if not input_path or not ffprobe_bin:
        return fallback
    cache_key: tuple[str, int, int] | None = None
    try:
        st = os.stat(input_path)
        cache_key = (input_path, int(st.st_mtime_ns), int(st.st_size))
        cached = _PROBE_BITRATE_CACHE.get(cache_key)
        if cached is not None:
            _PROBE_BITRATE_CACHE.move_to_end(cache_key)
            return cached
    except OSError:
        pass

    bps: float | None = None
    try:
        result = subprocess.run(
            [
                ffprobe_bin,
                "-v", "error",
                "-show_entries",
                "stream=codec_type,bit_rate:format=bit_rate,size,duration",
                "-of", "json",
                input_path,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=15,
        )
        if result.returncode == 0:
            payload = json.loads(result.stdout or "{}")
            streams = payload.get("streams") or []
            video_rates: list[float] = []
            audio_rates: list[float] = []
            for stream in streams:
                if not isinstance(stream, dict):
                    continue
                raw = str(stream.get("bit_rate", "") or "").strip()
                if not raw.isdigit():
                    continue
                value = float(raw)
                if value <= 0:
                    continue
                if str(stream.get("codec_type", "")).lower() == "video":
                    video_rates.append(value)
                elif str(stream.get("codec_type", "")).lower() == "audio":
                    audio_rates.append(value)
            if video_rates:
                bps = video_rates[0]
            else:
                fmt = payload.get("format") or {}
                fmt_rate = str(fmt.get("bit_rate", "") or "").strip()
                if fmt_rate.isdigit() and float(fmt_rate) > 0:
                    total = float(fmt_rate)
                    if audio_rates:
                        total = max(1.0, total - sum(audio_rates))
                    bps = total
                else:
                    size_raw = str(fmt.get("size", "") or "").strip()
                    dur_raw = str(fmt.get("duration", "") or "").strip()
                    try:
                        size_val = float(size_raw)
                        dur_val = float(dur_raw)
                        if size_val > 0 and dur_val > 0:
                            bps = max(1.0, (size_val * 8.0) / dur_val - sum(audio_rates))
                    except ValueError:
                        pass
    except Exception:
        bps = None

    if bps is None or bps <= 0:
        value_text = fallback
    else:
        value_text = f"{max(100, int(round(bps / 1000.0)))}k"

    if cache_key is not None:
        _PROBE_BITRATE_CACHE[cache_key] = value_text
        _PROBE_BITRATE_CACHE.move_to_end(cache_key)
        while len(_PROBE_BITRATE_CACHE) > _PROBE_BITRATE_CACHE_LIMIT:
            _PROBE_BITRATE_CACHE.popitem(last=False)
    return value_text


def invalidate_bitrate_cache(input_path: str = "") -> None:
    """Drop cached bitrate values for *input_path* (or all files if empty)."""
    path = str(input_path or "")
    if not path:
        _PROBE_BITRATE_CACHE.clear()
        return
    for key in [key for key in _PROBE_BITRATE_CACHE if key[0] == path]:
        _PROBE_BITRATE_CACHE.pop(key, None)


def expand_bitrate(cmd: str, input_path: str, ffprobe_bin: str) -> str:
    """Replace ``{bitrate}`` with the source video bitrate (e.g. ``4665k``)."""
    if "{bitrate}" not in cmd:
        return cmd
    return cmd.replace("{bitrate}", _probe_video_bitrate(input_path, ffprobe_bin))


def _detect_hardware_codecs(ffmpeg_bin: str) -> dict[str, str]:
    """Return codec mapping using available GPU encoders with CPU fallback."""
    mapping = dict(_SOFTWARE_CODEC_MAP)
    if not ffmpeg_bin or not os.path.isfile(ffmpeg_bin):
        return mapping
    try:
        from app.services.media.hardware_detector import (
            HardwareDetector,
            _get_available_encoders,
        )

        profile = HardwareDetector(ffmpeg_path=ffmpeg_bin).detect(probe_encoders=False)
        available = _get_available_encoders(ffmpeg_bin)
    except Exception:
        return mapping
    if not available:
        return mapping

    allowed_hwaccels = {"videotoolbox", "cuda", "qsv", "d3d11va"}
    for option in profile.all_options:
        if option.hwaccel not in allowed_hwaccels:
            continue
        used = False
        if option.encoder_h264 and option.encoder_h264 in available:
            mapping["h264"] = option.encoder_h264
            used = True
        if option.encoder_hevc and option.encoder_hevc in available:
            mapping["hevc"] = option.encoder_hevc
            used = True
        if option.encoder_av1 and option.encoder_av1 in available:
            mapping["av1"] = option.encoder_av1
            used = True
        if used:
            break
    return mapping


def _codec_mapping(ffmpeg_bin: str = "") -> dict[str, str]:
    binary = str(ffmpeg_bin or "").strip()
    if not binary:
        try:
            from app.services.ffmpeg.manager import find_binaries

            binary = find_binaries()[0] or ""
        except Exception:
            binary = ""
    if not binary:
        binary = shutil.which("ffmpeg") or ""
    if not binary:
        return dict(_SOFTWARE_CODEC_MAP)
    try:
        mtime = os.path.getmtime(binary)
    except OSError:
        mtime = 0.0
    key = (binary, mtime)
    cached = _CODEC_MAP_CACHE.get(key)
    if cached is not None:
        return dict(cached)
    mapping = _detect_hardware_codecs(binary)
    _CODEC_MAP_CACHE[key] = dict(mapping)
    return dict(mapping)


def expand_codec(cmd: str, ffmpeg_bin: str = "") -> str:
    """Replace ``{codec}`` / ``{codec:hevc}`` / ``{codec:av1}`` placeholders."""
    pattern = re.compile(r"\{codec(?:\s*:\s*([^}]+))?\}")
    if not pattern.search(cmd):
        return cmd
    mapping = _codec_mapping(ffmpeg_bin)
    explicit = {
        "libx264", "libx265", "libsvtav1", "libaom-av1", "libvpx-vp9",
        "prores_ks", "dnxhd", "mpeg2video", "copy", "gif", "mjpeg",
        "png", "bmp", "tiff", "webp",
    }
    aliases = {
        "h264": "h264", "avc": "h264", "x264": "h264", "h.264": "h264",
        "hevc": "hevc", "h265": "hevc", "h.265": "hevc", "x265": "hevc",
        "av1": "av1", "svtav1": "av1",
    }

    def _replace(match: re.Match) -> str:
        spec = str(match.group(1) or "h264").strip().lower()
        if spec in explicit:
            return spec
        if spec == "vp9":
            return "libvpx-vp9"
        if spec in ("prores", "prores_ks"):
            return "prores_ks"
        if spec in ("cpu", "software", "sw"):
            return "libx264"
        target = aliases.get(spec)
        if target:
            return mapping.get(target, _SOFTWARE_CODEC_MAP[target])
        return mapping.get("h264", "libx264")

    return pattern.sub(_replace, cmd)

def expand_runtime(
    cmd: str,
    input_path: str,
    *,
    ffprobe_bin: str = "",
    ffmpeg_bin: str = "",
) -> str:
    """Resolve run-time placeholders (``{bitrate}``, ``{codec}``) for a command.

    Used for manually edited / Visual-editor commands that contain variables but
    may be executed directly or queued without going through ``expand_all``.
    """
    cmd = expand_bitrate(cmd, input_path, ffprobe_bin)
    cmd = expand_codec(cmd, ffmpeg_bin)
    return cmd


def expand_all(
    cmd: str,
    *,
    input_path: str = "",
    output_path: str = "",
    fallback_fmt: str = "mp4",
    ffprobe_bin: str = "",
    ffmpeg_bin: str = "",
) -> str:
    """Minden sablon-tokent felold a helyes sorrendben."""
    cmd = expand_input(cmd, input_path)
    cmd = expand_output(cmd, output_path, fallback_fmt)
    cmd = expand_map_channel(cmd, input_path, ffprobe_bin)
    cmd = expand_map_streams(cmd, input_path, ffprobe_bin)
    cmd = expand_recode_audio(cmd, input_path, ffprobe_bin)
    cmd = expand_compat_audio(cmd, input_path, ffprobe_bin)
    cmd = expand_compat_subs(cmd, input_path, ffprobe_bin)
    cmd = expand_burn_subtitles(cmd, input_path)
    cmd = expand_burn_timecode(cmd, input_path, ffprobe_bin)
    cmd = expand_watermark_image(cmd)
    cmd = expand_bitrate(cmd, input_path, ffprobe_bin)
    cmd = expand_codec(cmd, ffmpeg_bin)
    return ensure_overwrite_flag(cmd)
