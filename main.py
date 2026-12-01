import asyncio
import os
import tempfile
import time

import edge_tts
import numpy as np
import pygame
import requests
import sounddevice as sd
import soundfile as sf

from faster_whisper import WhisperModel

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "qwen3:4b"

# tiny / base / small / medium / large-v3
WHISPER_MODEL = "small"

SAMPLE_RATE = 16000
BLOCK_DURATION = 0.1
SILENCE_DURATION = 1.3
MAX_RECORD_TIME = 30

UZ_VOICE_MALE = "uz-UZ-MadinaNeural"
UZ_VOICE_FEMALE = "uz-UZ-MadinaNeural"

EN_VOICE_MALE = "en-US-GuyNeural"
EN_VOICE_FEMALE = "en-US-JennyNeural"

print("Whisper yuklanmoqda...")

whisper = WhisperModel(
    WHISPER_MODEL,
    device="cpu",
    compute_type="int8"
)

print("Whisper tayyor.")


def beep():
    try:
        import winsound

        winsound.Beep(900, 150)
    except Exception:
        pass


def record_audio(filename):
    block_size = int(SAMPLE_RATE * BLOCK_DURATION)
    print("\nAtrof shovqinnini tekshiryapman...")

    ambient = sd.rec(
        int(SAMPLE_RATE * 0.5),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="float32"
    )

    sd.wait()

    ambient_rms = np.sqrt(
        np.mean(np.square(ambient))
    )

    threshold = max(
        0.008,
        ambient_rms * 2.5
    )

    print("Gapiring...")
    beep()

    frames = []

    has_speech = False
    silence_time = 0

    start_time = time.time()
    with sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            blocksize=block_size,
    ) as stream:

        while True:
            data, overflowed = stream.read(block_size)
            frames.append(data.copy())

            rms = np.sqrt(
                np.mean(
                    np.square(data)
                )
            )

            if rms > threshold:
                has_speech = True
                silence_time = 0
            elif has_speech:
                silence_time += BLOCK_DURATION

            if (has_speech and silence_time >= SILENCE_DURATION):
                break

            if time.time() - start_time > MAX_RECORD_TIME:
                break
    if not frames:
        return False

    audio = np.concatenate(frames, axis=0)

    sf.write(filename, audio, SAMPLE_RATE)

    print("Ovoz yozib olindi !")
    return has_speech


def speech_to_text(filename):
    print("Ovoz anqilandi...")

    segments, info = whisper.transcribe(
        filename,
        beam_size=5,
        vad_filter=True
    )

    text = " ".join(
        segment.text.strip()
        for segment in segments
    ).strip()
    language = info.language
    return text, language


SYSTEM_PROMPT = """
You are a bilingual voice AI assistant.

The user can speak Uzbek or English.

Rules:

1. If the user speaks Uzbek, answer in natural Uzbek using Latin script.
2. If the user speaks English, answer in English.
3. Do not unnecessarily switch languages.
4. Be friendly and conversational.
5. Your response will be converted into speech.
6. Do not use Markdown formatting.
7. Avoid *, #, tables and code fences unless absolutely necessary.
8. Keep normal conversational answers relatively concise.
9. Understand informal Uzbek speech.
10. Uzbek may contain Russian or English technical words.
"""

conversation = [
    {
        "role": "system",
        "content": SYSTEM_PROMPT
    }
]


def ask_ai(text):
    conversation.append(
        {
            "role": "user",
            "content": text
        }
    )

    if len(conversation) > 15:
        system_message = conversation[0]

        recent_messages = conversation[-12:]

        conversation.clear()

        conversation.append(system_message)

        conversation.extend(recent_messages)

    payload = {
        "model": OLLAMA_MODEL,

        "messages": conversation,

        "stream": False,

        "think": False,

        "options": {
            "temperature": 0.6
        }
    }

    try:

        response = requests.post(
            OLLAMA_URL,
            json=payload,
            timeout=300
        )

        response.raise_for_status()

        data = response.json()

        answer = data[
            "message"
        ][
            "content"
        ].strip()

        conversation.append(
            {
                "role": "assistant",
                "content": answer
            }
        )

        return answer

    except requests.exceptions.ConnectionError:

        return (
            "Ollama bilan bog'lana olmadim. "
            "Ollama ishlayotganini tekshiring."
        )

    except Exception as error:

        print("Ollama error:", error)

        return "AI javob yaratishda xatolik yuz berdi."


pygame.mixer.init()


async def text_to_speech(text, language):
    if language == "uz":
        voice = UZ_VOICE_MALE

    else:
        voice = EN_VOICE_MALE

    temp_file = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".mp3"
    )

    filename = temp_file.name

    temp_file.close()

    try:

        communicate = edge_tts.Communicate(
            text=text,
            voice=voice,
            rate="+0%"
        )

        await communicate.save(filename)

        pygame.mixer.music.load(filename)

        pygame.mixer.music.play()

        while pygame.mixer.music.get_busy():
            await asyncio.sleep(0.1)

        pygame.mixer.music.unload()

    finally:

        try:
            os.remove(filename)

        except PermissionError:
            pass


def main():
    print()
    print("==============================")
    print("       VOICE AI")
    print("==============================")
    print("Uzbek 🇺🇿 / English 🇬🇧")
    print()
    print("Enter bosing va gapiring.")
    print("'chiqish' yoki 'exit' desangiz dastur yopiladi.")
    print("==============================")

    while True:

        input("\n▶ Gapirish uchun ENTER bosing...")

        temp_audio = tempfile.NamedTemporaryFile(
            delete=False,
            suffix=".wav"
        )

        audio_filename = temp_audio.name

        temp_audio.close()

        try:

            success = record_audio(
                audio_filename
            )

            if not success:
                print("Ovoz aniqlanmadi.")

                continue

            text, language = speech_to_text(
                audio_filename
            )

            if not text:
                print("Gap tushunilmadi.")

                continue

            print()
            print(
                f"Siz [{language}]: {text}"
            )

            command = (
                text
                .lower()
                .strip()
            )

            if command in [
                "exit",
                "quit",
                "chiqish",
                "dasturni yop",
                "to'xta",
                "to‘xta",
            ]:
                print("Xayr! 👋")

                break

            print("\n🧠 AI o'ylayapti...")

            answer = ask_ai(
                text
            )

            print(
                f"\nAI: {answer}"
            )

            asyncio.run(
                text_to_speech(
                    answer,
                    language
                )
            )

        except KeyboardInterrupt:

            print("\nDastur to'xtatildi.")

            break

        except Exception as error:

            print(
                "\nXatolik:",
                error
            )

        finally:

            try:
                os.remove(
                    audio_filename
                )

            except Exception:
                pass


if __name__ == "__main__":
    main()
