"""Weekly demo and regression check using invented groups and messages only."""
import argparse
from contextlib import redirect_stdout
from datetime import datetime, timezone, timedelta
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "wechat-group-daily" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import collect
from prepare import build

TZ = timezone(timedelta(hours=8))
GROUP = "青禾周报演示群"
GROUP_ID = "demo-weekly"


def message(number, local, sender, text):
    t = datetime.fromisoformat(local).replace(tzinfo=TZ)
    return {
        "local_id": number, "time": t.strftime("%Y-%m-%d %H:%M"), "timestamp": int(t.timestamp()),
        "type": "文本", "sender": sender, "sender_username": "demo-" + sender,
        "content": text,
    }


MESSAGES = [
    message(1, "2026-11-30 23:59:59", "林青", "这条早于周报范围。"),
    message(2, "2026-12-01 00:00:00", "林青", "先测短片的两种开头，每次只改第一屏。"),
    message(3, "2026-12-03 09:12", "程禾", "样片字幕已对齐，第二段口型要再试一次。"),
    message(4, "2026-12-03 09:37", "林青", "准备记录曝光和新观众占比。"),
    message(5, "2026-12-06 20:15", "周木", "采集窗口铺满了，明天先做一次短测。"),
    message(6, "2026-12-07 23:59:59", "程禾", "两种开头各保留一份，下次按同时间段试发。"),
    message(7, "2026-12-08 00:00:00", "周木", "这条晚于周报范围。"),
]
SESSION = {"chat": GROUP, "username": GROUP_ID, "is_group": True, "timestamp": MESSAGES[-1]["timestamp"]}


def fake_wx(args, **kwargs):
    if args[1] == "sessions":
        data = {"sessions": [SESSION], "meta": {}}
    else:
        assert args[1:3] == ["history", GROUP_ID], args
        data = {
            "username": GROUP_ID, "messages": MESSAGES,
            "meta": {"status": "windowed", "unknown_shards": []},
        }
    for m in data.get("messages", []):
        assert m["sender_username"].startswith("demo-")
    kwargs["stdout"].write(json.dumps(data).encode("utf8"))
    return SimpleNamespace(returncode=0)


def collect_fixture(folder, flags):
    with patch.object(collect.shutil, "which", return_value=sys.executable), \
         patch.object(collect.subprocess, "run", side_effect=fake_wx), redirect_stdout(io.StringIO()):
        collect.main(["--chat", GROUP, "--work-dir", str(folder), *flags])
    file = folder / "messages.json"
    data = json.loads(file.read_text(encoding="utf8"))
    data["demo"] = True
    file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
    return file, data


def write_editorial(file, data):
    def refs(*ids):
        lookup = {m["local_id"]: m for m in data["conversations"][0]["messages"]}
        return [{"groupId": GROUP_ID, "localId": i, "time": lookup[i]["time"]} for i in ids]

    def card(title, content, *ids):
        return {"title": title, "text": content, "kind": "演示讨论", "sources": refs(*ids)}

    report = build(data)
    g = report["groups"][0]
    if "period" in report:
        topics = [
            card("同题材的两个开头，按同一口径测试", "下轮只改第一屏，记录曝光和新观众占比。", 2, 4, 6),
            card("字幕已对齐，口型还要复测", "短片第二段仍需单独生成验证。", 3),
            card("试播前先确认采集画面", "画面已铺满，计划先做短测再开播。", 5),
        ]
        g["openQuestions"] = [
            card("开播前试录一轮", "确认采集画面铺满，并检查回放时的声音。", 5),
        ]
        g["portraits"] = [
            {"senderId": "demo-林青", "role": "设计发布测试", "contributions": [
                {"text": "提出每次只改开头，并记录新观众占比。", "sources": refs(2, 4)}]},
            {"senderId": "demo-程禾", "role": "样片复测", "contributions": [
                {"text": "反馈字幕已对齐，第二段口型待复测。", "sources": refs(3)}]},
        ]
    else:
        topics = [card("保留两个开头", "下次按同时间段试发。", 6)]
    g.update(summary="对照测试短片开头、口型与直播采集。", intro="这是一份完全虚构的样片周报。",
             featureHeadline="从样片修改到第一次试发", topics=topics)
    report.update(overview=[g["intro"]], highlights=topics, followups=topics[:1])
    file.write_text(json.dumps(report, ensure_ascii=False), encoding="utf8")


def render(archive, draft, target, *extra):
    p = subprocess.run([sys.executable, str(SCRIPTS / "render.py"), "--archive", str(archive),
                        "--draft", str(draft), "--output-dir", str(target), "--no-avatars", *extra],
                        text=True, encoding="utf8", capture_output=True, check=False,
                        env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    if p.returncode:
        raise RuntimeError(p.stderr or p.stdout)
    return json.loads(p.stdout)


def png_shape(path):
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--demo-dir", type=Path, help="Write the synthetic HTML and PNGs to the public demo folder")
    p.add_argument("--skip-images", action="store_true")
    args = p.parse_args()
    if args.demo_dir and args.skip_images:
        p.error("Publishing the demo requires images")

    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        week_file, week = collect_fixture(folder / "week", ["--start-date", "2026-12-01", "--end-date", "2026-12-07"])
        assert [m["local_id"] for m in week["conversations"][0]["messages"]] == list(range(2, 7))
        draft = folder / "weekly-draft.json"
        write_editorial(draft, week)
        status = render(week_file, draft, folder/"weekly-output", *(["--no-long-images"] if args.skip_images else []))
        assert status["messages"] == 5 and status["groups"] == 1
        html = Path(status["html"]).read_text(encoding="utf8")
        payload = html.split('id="dailyData">',1)[1].split("</script>",1)[0]
        data = json.loads(payload)
        assert data["demo"] is True and data["localAvatars"] == {}
        assert [d["count"] for d in data["period"]["days"]] == [1, 0, 2, 0, 0, 1, 1]
        assert data["groups"][0]["topics"][0]["sources"][-1]["time"] == "2026-12-07 23:59"
        assert " / 消息 " not in Path(status["markdown"]).read_text(encoding="utf8")
        assert "这条早于" not in html and "这条晚于" not in html
        images = [Path(f) for f in status["long_images"]]
        assert len(images) == (0 if args.skip_images else 2)
        for image in images:
            w, h = png_shape(image)
            assert w >= 900 and h >= 450

        daily_file, daily = collect_fixture(folder / "daily", ["--date", "2026-12-07"])
        assert "report_start" not in daily
        draft = folder / "daily-draft.json"
        write_editorial(draft, daily)
        one = render(daily_file, draft, folder/"daily-output")
        assert one["messages"] == 1 and one["long_images"] == []
        assert " / 消息 6" in Path(one["markdown"]).read_text(encoding="utf8")

        if args.demo_dir:
            args.demo_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(status["html"], args.demo_dir/"weekly.html")
            for image, name in zip(images, ("weekly-essence.png", "weekly-portraits.png"), strict=True):
                shutil.copyfile(image, args.demo_dir/name)
    print("PASS: date boundaries, weekly output, share images and legacy daily output.")


if __name__ == "__main__":
    main()
