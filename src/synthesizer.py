import os
import time
import wave
from google import genai
from google.genai import types
from pydub import AudioSegment

def synthesize_podcast(script: str, output_path: str) -> str:
    """把双人对话脚本合成 mp3 文件，返回音频文件的绝对路径。

    输入 script 格式示例：
        Speaker 1: 大家好，欢迎收听今日物理播客。
        Speaker 2: 今天我们来聊聊最新的几篇 arXiv 论文……
        Speaker 1: ……
    """
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", ""))

    model_id = os.environ.get("TTS_MODEL_ID", "gemini-2.5-flash-preview-tts")

    # Split the script into chunks.
    # To be safe, we split by empty lines or some simple logic.
    # We will split by paragraphs (empty lines) and group them up so that each chunk
    # is under 4000 bytes or has a max number of turns.

    paragraphs = [p.strip() for p in script.split("\n\n") if p.strip()]

    chunks = []
    current_chunk = []

    # Simple chunking logic: let's group up to 10 lines/paragraphs per chunk
    for p in paragraphs:
        current_chunk.append(p)
        if len(current_chunk) >= 10:
            chunks.append("\n\n".join(current_chunk))
            current_chunk = []

    if current_chunk:
        chunks.append("\n\n".join(current_chunk))

    if not chunks:
        # fallback for single line without \n\n
        if script.strip():
            chunks = [script.strip()]
        else:
            # Empty script
            raise ValueError("Script is empty")

    audio_segments = []

    for chunk in chunks:
        # Retry logic: max 3 retries (total 4 attempts), wait 1s, 2s, 4s
        max_retries = 3
        delays = [1, 2, 4]

        chunk_success = False
        last_exception = None

        for attempt in range(max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=model_id,
                    contents=chunk,
                    config=types.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types.SpeechConfig(
                            multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
                                speaker_voice_configs=[
                                    types.SpeakerVoiceConfig(
                                        speaker="Speaker 1",
                                        voice_config=types.VoiceConfig(
                                            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                                voice_name="Kore"
                                            )
                                        ),
                                    ),
                                    types.SpeakerVoiceConfig(
                                        speaker="Speaker 2",
                                        voice_config=types.VoiceConfig(
                                            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                                voice_name="Puck"
                                            )
                                        ),
                                    ),
                                ]
                            )
                        ),
                    ),
                )

                audio_data = response.candidates[0].content.parts[0].inline_data.data

                # Write to tmp wav
                tmp_wav = output_path.replace(".mp3", f"_tmp_{len(audio_segments)}.wav")
                with wave.open(tmp_wav, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)      # 16-bit = 2 bytes
                    wf.setframerate(24000)
                    wf.writeframes(audio_data)

                segment = AudioSegment.from_wav(tmp_wav)
                audio_segments.append(segment)

                os.remove(tmp_wav)

                chunk_success = True
                break

            except Exception as e:
                last_exception = e
                if attempt < max_retries:
                    time.sleep(delays[attempt])
                else:
                    break

        if not chunk_success:
            raise RuntimeError(f"Failed to synthesize chunk after retries. Reason: {str(last_exception)}")

    # Combine segments with 500ms silence
    if not audio_segments:
        raise RuntimeError("No audio generated.")

    final_audio = audio_segments[0]
    silence = AudioSegment.silent(duration=500)

    for segment in audio_segments[1:]:
        final_audio += silence + segment

    final_audio.export(output_path, format="mp3", bitrate="96k")

    return os.path.abspath(output_path)
