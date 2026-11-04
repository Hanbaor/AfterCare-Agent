"""Compose a captioned walkthrough from captured frames, service evidence and live browser footage."""

import json
import subprocess
import imageio_ffmpeg
from aftercare.config import ROOT

exe = imageio_ffmpeg.get_ffmpeg_exe()
here = ROOT / ".runtime/film"
subprocess.run(["node", "apps/web/tests/film.mjs"], check=True)
cards = json.loads((here / "cards.json").read_text())
clips = []


def convert(inputs, out):
    subprocess.run(
        [
            exe,
            "-loglevel",
            "error",
            "-y",
            *inputs,
            "-vf",
            "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=15",
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "3",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            str(out),
        ],
        check=True,
    )


for i, c in enumerate(cards):
    out = here / f"scene{i}.mp4"
    convert(
        [
            "-loop",
            "1",
            "-framerate",
            "2",
            "-i",
            str(here / c["file"]),
            "-t",
            str(c["seconds"] + 3),
        ],
        out,
    )
    clips.append(out)
    if i == 0:
        live = here / "live.mp4"
        convert(["-i", str(ROOT / ".runtime/videos/customer-demo.webm")], live)
        clips.append(live)
lst = here / "clips.txt"
lst.write_text("".join(f"file '{p.name}'\n" for p in clips))
out = ROOT / ".runtime/videos/AfterCare-demo.mp4"
subprocess.run(
    [
        exe,
        "-loglevel",
        "error",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(lst),
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        str(out),
    ],
    check=True,
)
print(out, imageio_ffmpeg.count_frames_and_secs(str(out)))
