"""Master the lesson and check the actual AAC stream before rendering the pictures."""
import math
from pathlib import Path
import re
import subprocess
import sys
import wave


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-y", *args],
                          capture_output=True, text=True, check=True).stderr


def measured(track):
    report = ffmpeg("-i", str(track), "-af", "ebur128=peak=true", "-f", "null", "-")
    summary = report.rsplit("Summary:", 1)[1]
    loudness = float(re.search(r"I:\s+([-\d.]+) LUFS", summary)[1])
    peak = float(re.search(r"Peak:\s+([-\d.]+) dBFS", summary)[1])
    return loudness, peak


def master(work, *, exact_hold=False):
    # Work from PCM on each pass so gain corrections never stack AAC encodes.
    pcm = work / "normalized.wav"
    ffmpeg("-i", str(work / "voice.wav"), "-af", "loudnorm=I=-16:TP=-2.5:LRA=8",
           "-ar", "48000", "-c:a", "pcm_s24le", str(pcm))
    track = work / "master.m4a"
    tail_filter = ''
    if exact_hold:
        with wave.open(str(work/'voice.wav'),'rb') as source:
            samples,rate = source.getnframes(),source.getframerate()
            guard = rate//8
            source.setpos(samples - 2*rate - guard)
            if any(source.readframes(2*rate + guard)):
                raise ValueError('混音的片尾静音区含有语音')
            duration = samples*48000//rate
        # At 48 kHz a two-second hold is exactly 96,000 samples. Cut only within
        # the verified 125 ms zero guard, before AAC window overlap can reach it.
        tail_filter = f',atrim=end_sample={duration-96000-2048},apad=whole_len={duration},atrim=end_sample={duration}'
    gain, ceiling = 0.0, -2.5
    for _ in range(4):
        limit = math.pow(10, ceiling / 20)
        filters = (f"volume={gain:.3f}dB,aresample=192000,"
                   f"alimiter=limit={limit:.6f}:level=false:latency=true,aresample=48000")
        # A 1 kHz movie clock rounds a 24 fps boundary to milliseconds, which can
        # discard the last samples on decoders that honor an MP4 edit list.
        clock = ["-movie_timescale", "48000"] if exact_hold else []
        ffmpeg("-i", str(pcm), "-af", filters+tail_filter, "-c:a", "aac", "-b:a", "160k", *clock, str(track))
        loudness, peak = measured(track)
        print(f"Encoded lesson audio: {loudness} LUFS, {peak} dBTP", flush=True)
        if -16.7 <= loudness <= -15.3 and peak <= -1.0:
            ffmpeg("-i", str(track), "-c:a", "pcm_s24le", str(work / "master.wav"))
            return
        gain += -16.0 - loudness
        if peak > -1.0:
            ceiling -= peak + 1.7
    raise ValueError(f"Encoded lesson audio still out of range: {loudness} LUFS, {peak} dBTP")


if __name__ == "__main__":
    master(Path(sys.argv[1]), exact_hold="--exact-hold" in sys.argv[2:])
