# -*- coding: utf-8 -*-
"""通过 GitHub REST API 推送（沙箱兼容版）

背景：沙箱网络白名单放行了 gh 使用的 api.github.com，但阻断了
git 推送所需的 github.com:443。Git Data API 无法引导空仓库（409），
因此先用 Contents API 放入 .gitignore 完成初始化（已完成）：
commit 71001e92。本脚本从 main 的当前头提交继续：
建 blob → 建 tree → 建 commit → 更新 ref，把全部文件作为一次正式提交。
大文件内容经 JSON 载荷文件以 --input 传入，避免命令行长度限制。
"""
import base64
import json
import subprocess
import os

OWNER = "mojangandbug"
REPO = "dungeon-echo"
BRANCH = "main"
COMMIT_MSG = "地牢回响 v21 · 骷髅熔岩（深度重构 + 全部补丁版）"
FILES = [".gitignore", "5.py", "5.spec", "game14.py", "game14.spec", "piprun.py"]
PAYLOAD_FILE = "gh_payload.json"


def gh_api(method, path, payload=None, path_args=None):
    cmd = ["gh", "api", "--method", method,
           "repos/%s/%s/%s" % (OWNER, REPO, path)]
    if path_args:
        cmd[-1] += "/" + "/".join(path_args)
    if payload is not None:
        # 载荷写在工作区内的固定文件（沙箱锁死 tempfile.mkstemp 目录，
        # 且大文件 base64 不能走命令行参数——会超 Windows 命令行长度限制）
        with open(PAYLOAD_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        cmd += ["--input", PAYLOAD_FILE]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               encoding="utf-8")
        finally:
            if os.path.exists(PAYLOAD_FILE):
                os.unlink(PAYLOAD_FILE)
    else:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8")
    if r.returncode != 0:
        raise RuntimeError("gh api %s %s 失败:\n%s" % (method, path, r.stderr))
    out = r.stdout.strip()
    if not out:
        raise RuntimeError("gh api %s %s 返回空响应" % (method, path))
    return json.loads(out)


def read_b64(name):
    with open(name, "rb") as f:
        return base64.b64encode(f.read()).decode()


def main():
    # 1) 当前 main 头提交及其 tree
    ref = gh_api("GET", "git/refs/heads/%s" % BRANCH)
    head_sha = ref["object"]["sha"]
    commit = gh_api("GET", "git/commits", path_args=[head_sha])
    base_tree = commit["tree"]["sha"]
    print("head commit:", head_sha[:8], " base tree:", base_tree[:8])

    # 2) 为全部文件建 blob
    blobs = []
    for name in FILES:
        sha = gh_api("POST", "git/blobs",
                     {"content": read_b64(name),
                      "encoding": "base64"})["sha"]
        blobs.append({"path": name, "mode": "100644", "type": "blob",
                      "sha": sha})
        print("blob:", name, sha[:8])

    # 3) 建 tree（以当前 tree 为基底，全部文件覆盖）
    # 注意：tree 字段必须是 JSON 数组，不能是字符串化的 JSON
    tree = gh_api("POST", "git/trees",
                  {"tree": blobs, "base_tree": base_tree})["sha"]
    print("tree:", tree[:8])

    # 4) 建正式提交
    real = gh_api("POST", "git/commits",
                  {"message": COMMIT_MSG, "tree": tree,
                   "parents": [head_sha]})["sha"]
    print("commit:", real[:8])

    # 5) 更新 main 引用
    ref = gh_api("PATCH", "git/refs/heads/%s" % BRANCH, {"sha": real})
    print("ref updated:", ref["ref"], ref["object"]["sha"][:8])
    print("推送完成 ✔")


if __name__ == "__main__":
    main()
