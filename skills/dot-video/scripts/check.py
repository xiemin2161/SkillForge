"""Check a local exported video and fully decode its streams."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--size", help="例如 720x1280")
    parser.add_argument("--fps", type=Fraction)
    parser.add_argument("--duration", type=float, help="目标时长（秒），允许一帧误差")
    parser.add_argument("--audio", choices=("yes", "no"))
    args = parser.parse_args()
    if not args.file.is_file():
        parser.error("成片不存在")
    path = args.file.resolve()
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
    ]))
    video = next((stream for stream in probe["streams"]
                  if stream["codec_type"] == "video"), None)
    if not video:
        parser.error("缺少视频轨")
    audio = any(stream["codec_type"] == "audio" for stream in probe["streams"])
    size = f'{video["width"]}x{video["height"]}'
    fps = Fraction(video["avg_frame_rate"])
    duration = float(probe["format"]["duration"])
    if fps <= 0 or duration <= 0:
        parser.error("无效帧率或时长")
    if args.size and size != args.size:
        parser.error(f"实际尺寸 {size}")
    if args.fps is not None and fps != args.fps:
        parser.error(f"实际帧率 {fps}")
    if args.duration is not None and abs(duration - args.duration) > max(1 / float(fps), 0.05):
        parser.error(f"实际时长 {duration}")
    if args.audio is not None and audio != (args.audio == "yes"):
        parser.error("音轨状态与要求不符")
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path),
                    "-map", "0:v", "-map", "0:a?", "-f", "null", "-"], check=True)
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    print(json.dumps({"path": str(path), "size": size, "fps": str(fps), "duration": duration,
                      "video_codec": video["codec_name"], "audio": audio,
                      "bytes": path.stat().st_size, "sha256": digest.hexdigest(),
                      "decode": "pass"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
