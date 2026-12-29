"""Runs inside the image of Home Assistant, with its own Wyoming integration as the client."""

import asyncio
import json
import sys
import time
from types import SimpleNamespace

from homeassistant.components import stt
from homeassistant.components.wyoming.data import WyomingService
from homeassistant.components.wyoming.stt import WyomingSttProvider

SECONDS = 5  # what the person's microphone keeps sending


async def microphone():
    for _ in range(int(SECONDS / 0.032)):
        yield b"\x01\x02" * 512
        await asyncio.sleep(0.032)


async def main() -> None:
    service = await WyomingService.create(sys.argv[1], int(sys.argv[2]))
    provider = WyomingSttProvider(SimpleNamespace(entry_id="x"), service)
    metadata = stt.SpeechMetadata(
        language="es-US",
        format=stt.AudioFormats.WAV,
        codec=stt.AudioCodecs.PCM,
        bit_rate=stt.AudioBitRates.BITRATE_16,
        sample_rate=stt.AudioSampleRates.SAMPLERATE_16000,
        channel=stt.AudioChannels.CHANNEL_MONO,
    )
    start = time.perf_counter()
    result = await provider.async_process_audio_stream(metadata, microphone())
    print(
        json.dumps(
            {
                "platforms": [str(platform) for platform in service.platforms],
                "accepted": provider.check_metadata(metadata),
                "raw_audio": not provider.audio_processing.prefers_noise_reduction_enabled,
                "text": result.text,
                "result": str(result.result),
                "seconds": time.perf_counter() - start,
            }
        )
    )


asyncio.run(main())
