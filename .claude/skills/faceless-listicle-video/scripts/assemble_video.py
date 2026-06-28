#!/usr/bin/env python3
"""Assemble the final video from rendered slides + per-beat voiceover audio.

Each beat becomes a clip whose duration equals its narration audio length
(hard cuts, no transitions). Video-media beats overlay the clip into the center
box over the rendered slide frame. All clips are concatenated and the narration
is muxed in.

Usage:
    python3 assemble_video.py episodes/<slug>/episode.json [--music path.mp3]

Expects:
    episodes/<slug>/slides/slide_000.png ...        (from render_slides.py)
    episodes/<slug>/slides_manifest.json
    episodes/<slug>/audio/beat_000.mp3 ...          (from voiceover step)

Output:
    episodes/<slug>/output/final.mp4
"""
import json
import os
import shlex
import subprocess
import sys

W, H = 1920, 1080
BOX = {"x": 480, "y": 160, "w": 960, "h": 720}
FPS = 30


def run(cmd):
    print("+", " ".join(shlex.quote(c) for c in cmd))
    subprocess.run(cmd, check=True)


def duration(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path,
    ])
    return float(out.strip())


def main():
    if len(sys.argv) < 2:
        sys.exit("usage: assemble_video.py episodes/<slug>/episode.json [--music m.mp3]")
    ep_path = sys.argv[1]
    music = None
    if "--music" in sys.argv:
        music = sys.argv[sys.argv.index("--music") + 1]

    base = os.path.dirname(os.path.abspath(ep_path))
    manifest = json.load(open(os.path.join(base, "slides_manifest.json")))
    audio_dir = os.path.join(base, "audio")
    work = os.path.join(base, "work")
    out_dir = os.path.join(base, "output")
    os.makedirs(work, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    clips = []
    for m in manifest:
        i = m["index"]
        slide = m["slide"]
        audio = os.path.join(audio_dir, f"beat_{i:03d}.mp3")
        if not os.path.exists(audio):
            sys.exit(f"missing audio: {audio} (generate voiceover per beat first)")
        dur = duration(audio)
        clip = os.path.join(work, f"clip_{i:03d}.mp4")

        if m.get("has_video") and m.get("media"):
            video_src = os.path.join(base, m["media"][0])
            # Loop slide as bg for `dur`; overlay the clip scaled into the box.
            vf = (
                f"[0:v]scale={W}:{H},setsar=1[bg];"
                f"[1:v]scale={BOX['w']}:{BOX['h']}:force_original_aspect_ratio=decrease,"
                f"pad={BOX['w']}:{BOX['h']}:(ow-iw)/2:(oh-ih)/2:color=white[fg];"
                f"[bg][fg]overlay={BOX['x']}:{BOX['y']}:shortest=0[v]"
            )
            run([
                "ffmpeg", "-y", "-loop", "1", "-i", slide,
                "-stream_loop", "-1", "-i", video_src,
                "-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo",
                "-filter_complex", vf, "-map", "[v]", "-map", "2:a",
                "-t", f"{dur:.3f}", "-r", str(FPS),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                clip,
            ])
        else:
            run([
                "ffmpeg", "-y", "-loop", "1", "-i", slide,
                "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                "-t", f"{dur:.3f}", "-r", str(FPS),
                "-vf", f"scale={W}:{H},setsar=1",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
                clip,
            ])
        clips.append((clip, audio))

    # Concat the (silent/placeholder-audio) video clips.
    concat_list = os.path.join(work, "concat.txt")
    with open(concat_list, "w") as f:
        for clip, _ in clips:
            f.write(f"file '{os.path.abspath(clip)}'\n")
    silent_video = os.path.join(work, "video_only.mp4")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list,
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", silent_video])

    # Concat the narration audio in beat order.
    a_list = os.path.join(work, "audio.txt")
    with open(a_list, "w") as f:
        for _, audio in clips:
            f.write(f"file '{os.path.abspath(audio)}'\n")
    voice = os.path.join(work, "voice.mp3")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", a_list,
         "-c", "copy", voice])

    final = os.path.join(out_dir, "final.mp4")
    if music:
        # Duck a quiet music bed under the voiceover.
        run([
            "ffmpeg", "-y", "-i", silent_video, "-i", voice,
            "-stream_loop", "-1", "-i", music,
            "-filter_complex",
            "[2:a]volume=0.12[m];[1:a][m]amix=inputs=2:duration=first[a]",
            "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-shortest", final,
        ])
    else:
        run([
            "ffmpeg", "-y", "-i", silent_video, "-i", voice,
            "-map", "0:v", "-map", "1:a",
            "-c:v", "copy", "-c:a", "aac", "-shortest", final,
        ])

    print(f"\n✅ {final}")


if __name__ == "__main__":
    main()
