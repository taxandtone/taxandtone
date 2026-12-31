import base64
import os
import subprocess
from pathlib import Path

from google import genai
from google.genai import types


def get_audio_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def _pcm_to_wav(pcm_path: Path, wav_path: Path, sample_rate: int = 24000) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "s16le",
            "-ar",
            str(sample_rate),
            "-ac",
            "1",
            "-i",
            str(pcm_path),
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=11",
            str(wav_path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def synthesize_voiceover(script_text: str, voice_name: str, out_wav: Path) -> float:
    """Single-shot Gemini TTS using Puck (male) or Aoede (female). Returns duration in seconds."""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY environment variable")

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    # Explicitly use v1beta so speech_config is supported by the Gemini API
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta"),
    )
    models = [
        "gemini-3.8-flash-tts",
        "gemini-3.8-flash-lite-tts",
        "gemini-2.5-flash-preview-tts",
    ]
    last_err = None

    for model in models:
        try:
            resp = client.models.generate_content(
                model=model,
                contents=script_text,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                voice_name=voice_name
                            )
                        )
                    ),
                ),
            )
            part = resp.candidates[0].content.parts[0]
            inline = part.inline_data
            raw_audio = inline.data
            if isinstance(raw_audio, str):
                raw_audio = base64.b64decode(raw_audio)

            mime = (inline.mime_type or "").lower()
            if "wav" in mime:
                raw_path = out_wav.with_suffix(".raw.wav")
                raw_path.write_bytes(raw_audio)
                subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-i",
                        str(raw_path),
                        "-af",
                        "loudnorm=I=-16:TP=-1.5:LRA=11",
                        str(out_wav),
                    ],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                raw_path.unlink(missing_ok=True)
            else:
                pcm_path = out_wav.with_suffix(".pcm")
                pcm_path.write_bytes(raw_audio)
                _pcm_to_wav(pcm_path, out_wav, sample_rate=24000)
                pcm_path.unlink(missing_ok=True)

            dur = get_audio_duration(out_wav)
            print(f"[TTS] Synthesized using {model} ({voice_name}): {dur:.2f}s")
            return dur
        except Exception as exc:
            print(f"[TTS] {model} failed: {exc}")
            last_err = exc

    raise RuntimeError(f"Gemini TTS failed for voice '{voice_name}': {last_err}")
