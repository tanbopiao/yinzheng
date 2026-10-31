#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
印证 · 推送作品到魔搭(ModelScope)数据湖 (push_to_modelscope.py)
================================================================
新建一个独立的作品数据集，并把整个仓库上传，返回网页链接。

⚠️ 安全说明：本脚本从环境变量 MODELSCOPE_API_TOKEN 读取凭据，
   切勿把 token 写在命令行参数或聊天中，以免泄露。

用法：
    # 1) 设置你的魔搭访问令牌（在 https://modelscope.cn/my/myaccesstoken 获取）
    export MODELSCOPE_API_TOKEN="ms-xxxxxxxx"

    # 2) 预检（不实际推送，仅检查 token 与目标）
    python3 scripts/push_to_modelscope.py --dry-run

    # 3) 正式推送
    python3 scripts/push_to_modelscope.py

可选参数：
    --dataset-name  数据集名（默认 yinzheng-verifiable-delivery-agent）
    --namespace     命名空间（默认用 token 对应的账号）
"""

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DATASET_NAME_DEFAULT = "yinzheng-verifiable-delivery-agent"   # 魔搭数据集名建议用英文/数字/连字符
CHINESE_NAME = "印证 · 交付确权智能体"
DESCRIPTION = (
    "国创赛2026 智能体(Agent)赛道参赛作品。封装 Ω-Brain 六阶自治内核，"
    "现场证明「规划→执行→自验证→确权」完整闭环；每次产出 sha256 哈希锁档、"
    "可被云端真值端点公开复验。含架构设计方案、技术报告、可运行的自治闭环 Demo"
    "（零依赖 Python 标准库）与 FastAPI 在线服务。"
)


def get_token() -> str:
    token = os.environ.get("MODELSCOPE_API_TOKEN", "").strip()
    if not token:
        print("✗ 未检测到 MODELSCOPE_API_TOKEN 环境变量。", file=sys.stderr)
        print("  请先在 https://modelscope.cn/my/myaccesstoken 获取令牌，然后：", file=sys.stderr)
        print('  export MODELSCOPE_API_TOKEN="ms-xxxxxxxx"', file=sys.stderr)
        sys.exit(2)
    return token


def main():
    ap = argparse.ArgumentParser(description="推送 yinzheng 到魔搭数据湖")
    ap.add_argument("--dataset-name", default=DATASET_NAME_DEFAULT)
    ap.add_argument("--namespace", default=None, help="默认用 token 对应账号")
    ap.add_argument("--dry-run", action="store_true", help="仅预检，不实际推送")
    ap.add_argument("--private", action="store_true", help="设为私有（默认公开）")
    args = ap.parse_args()

    token = get_token()

    from modelscope.hub.api import HubApi
    api = HubApi()

    print("▶ 校验令牌 ...")
    try:
        username, _ = api.login(token)
    except Exception as e:
        print(f"✗ 令牌校验失败: {e}", file=sys.stderr)
        sys.exit(3)
    namespace = args.namespace or username
    print(f"  ✓ 账号: {username}")

    repo_id = f"{namespace}/{args.dataset_name}"
    print(f"▶ 目标数据集: {repo_id}")
    print(f"  中文名: {CHINESE_NAME}")
    print(f"  可见性: {'私有' if args.private else '公开'}")

    # 待上传文件清单
    files = [p for p in ROOT.rglob("*")
             if p.is_file()
             and ".git" not in p.parts
             and "__pycache__" not in p.parts]
    print(f"  待上传文件: {len(files)} 个")

    if args.dry_run:
        print("\n[dry-run] 预检通过，未实际推送。去掉 --dry-run 即可正式上传。")
        print(f"[dry-run] 正式上传后将生成数据集主页：")
        print(f"          https://modelscope.cn/datasets/{repo_id}")
        return

    # 1) 创建数据集（已存在会报错，可捕获后继续上传）
    print("\n▶ 创建数据集 ...")
    try:
        api.create_dataset(
            dataset_name=args.dataset_name,
            namespace=namespace,
            chinese_name=CHINESE_NAME,
            license="Apache License 2.0",
            visibility=0 if args.private else 1,
            description=DESCRIPTION,
            token=token,
        )
        print("  ✓ 数据集已创建")
    except Exception as e:
        msg = str(e)
        if "already exist" in msg.lower() or "exist" in msg.lower():
            print(f"  ℹ 数据集已存在，直接上传: {msg[:120]}")
        else:
            print(f"✗ 创建失败: {msg}", file=sys.stderr)
            sys.exit(4)

    # 2) 上传文件夹
    print("\n▶ 上传作品文件 ...")
    try:
        api.upload_folder(
            repo_id=repo_id,
            folder_path=str(ROOT),
            commit_message="yinzheng 参赛作品提交（含架构方案/技术报告/可运行Demo/CI门禁）",
            token=token,
        )
        print("  ✓ 上传完成")
    except Exception as e:
        print(f"✗ 上传失败: {e}", file=sys.stderr)
        sys.exit(5)

    url = f"https://modelscope.cn/datasets/{repo_id}"
    print("\n" + "=" * 64)
    print(f"✅ 推送成功！作品数据集主页：")
    print(f"   {url}")
    print("=" * 64)
    print("可直接把上面链接作为作品在线入口提交。")


if __name__ == "__main__":
    main()
