"""Exercise the distributable with fictional messages and no WeChat account."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ZIP = Path(sys.argv[1])
DAY = "2026-01-02"
GROUP = "合成验收群"
GROUP_ID = "demo-mac-smoke"
STAMP = int(datetime(2026, 1, 2, 14, 30, tzinfo=timezone(timedelta(hours=8))).timestamp())
MESSAGE = {
    "local_id": 1, "time": DAY + " 14:30", "timestamp": STAMP, "sender": "演示成员",
    "sender_username": "demo-member", "type": "文本", "content": "今天确定下周演示范围。",
}
SESSION = {"chat": GROUP, "username": GROUP_ID, "is_group": True, "timestamp": STAMP}
DAYS = {"report_date": DAY, "previous_date": "2026-01-01", "timezone": "Asia/Shanghai",
        "collected_at": DAY + "T18:00:00+08:00", "groups_in_index": 1,
        "conversations": [{"session": SESSION, "messages": [MESSAGE]}]}


def run(script, *args, ok=True):
    result = subprocess.run([sys.executable, str(script), *map(str, args)], check=ok,
                            text=True, encoding="utf8", capture_output=True,
                            env={**os.environ, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    return result


with tempfile.TemporaryDirectory() as temp:
    temp = Path(temp)
    package = temp / "delivery"
    with zipfile.ZipFile(ZIP) as z:
        assert z.testzip() is None
        z.extractall(package)
    install_dir = temp / "skills"
    run(package / "install_skill.py", "--skills-dir", install_dir)
    retry = run(package / "install_skill.py", "--skills-dir", install_dir, ok=False)
    assert retry.returncode == 1 and "未覆盖" in retry.stderr
    scripts = install_dir / "wechat-group-daily/scripts"
    work = temp / "work"
    work.mkdir()
    input_file = work / "messages.json"

    if sys.platform == "darwin":
        fixture = temp / "wx-fixture"
        mock = {
            "sessions": {"sessions": [SESSION]},
            "history": {"is_group": True, "username": GROUP_ID, "messages": [MESSAGE],
                        "meta": {"status": "windowed", "unknown_shards": []}},
        }
        fixture.write_text("#!/usr/bin/env python3\nimport json, sys\n"
                           + "print(json.dumps(" + repr(mock) + "[sys.argv[1]]))\n", encoding="utf8")
        fixture.chmod(0o755)
        run(package / "check_mac.py", GROUP, "--date", DAY, "--wx", fixture)
        run(scripts / "collect.py", "--date", DAY, "--work-dir", work, "--chat", GROUP, "--wx", fixture)
        collected = json.loads(input_file.read_text(encoding="utf8"))
        assert len(collected["conversations"][0]["messages"]) == 1
    else:
        input_file.write_text(json.dumps(DAYS), encoding="utf8")

    draft = work / "draft.json"
    run(scripts / "prepare.py", "--input", input_file, "--output", draft)
    report = json.loads(draft.read_text(encoding="utf8"))
    reference = {"groupId": GROUP_ID, "localId": 1, "time": MESSAGE["time"]}
    report["overview"] = ["这是通过虚构数据生成的测试日报。"]
    report["groups"][0].update(
        summary="确定演示范围", intro="按约定准备演示。",
        topics=[{"title": "确定演示范围", "text": "下周开始演示。", "sources": [reference]}],
    )
    draft.write_text(json.dumps(report), encoding="utf8")
    output = work / "output"
    status = json.loads(run(scripts / "render.py", "--archive", input_file, "--draft", draft,
                            "--output-dir", output, "--no-avatars").stdout)
    assert status["messages"] == 1 and status["groups"] == 1
    html = Path(status["html"]).read_text(encoding="utf8")
    data = json.loads(re.search(r'id="dailyData">(.*?)</script>', html, re.S)[1])
    assert data["date"] == DAY and not data.get("demo")
    assert data["groups"][0]["topics"][0]["sources"][0]["text"] == MESSAGE["content"]
    assert "确定演示范围" in Path(status["markdown"]).read_text(encoding="utf8")
    print("PASS: package installation, duplicate refusal, synthetic HTML and Markdown.")
    if sys.platform == "darwin":
        print("PASS: macOS diagnostic and collection using a fake wx executable.")
