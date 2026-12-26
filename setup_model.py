"""Install public checkpoints only. No remote model code is executed."""
from pathlib import Path
import hashlib
import json
import sys
from huggingface_hub import hf_hub_download

def check(path, item):
    if not path.is_file() or path.stat().st_size != item["size"]:
        return False
    if item.get("sha256"):
        with path.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == item["sha256"]
    blob = b"blob %d\0" % item["size"] + path.read_bytes()
    return hashlib.sha1(blob).hexdigest() == item["blob"]

def install(root, name):
    choices = json.loads(Path(__file__).with_name("models.json").read_text())
    if name not in choices:
        raise SystemExit("可用模型 " + " / ".join(choices))
    m = choices[name]
    dest = root.resolve() / "models" / name
    dest.mkdir(parents=True, exist_ok=True)
    for item in m["files"]:
        file = item["name"]
        if Path(file).name != file or file in {".",".."}:
            raise ValueError("非法文件名")
        target = dest / file
        if not check(target, item):
            if target.exists():
                raise SystemExit(f"{file} 与清单不一致，为保护原文件已停止。")
            print("正在下载", file, flush=True)
            hf_hub_download("mlx-community/" + name, file, revision=m["revision"],
                            token=False, local_dir=dest)
            if not check(target, item):
                raise SystemExit("文件校验未通过 " + file)
    stamp = m["revision"] + " " + str(sum(x["size"] for x in m["files"]))
    mark = dest / "verified.local"
    if not mark.exists() or mark.read_text() != stamp:
        mark.write_text(stamp)
    print(name, stamp)

if __name__ == "__main__":
    install(Path(sys.argv[1]), sys.argv[2])
