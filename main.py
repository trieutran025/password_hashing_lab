from __future__ import annotations

import argparse
import json
from pathlib import Path

from password_hashing_lab.algorithms import DEFAULT_CONFIGS, PasswordHashingError, build_hasher
from password_hashing_lab.benchmark import generate_outputs
from password_hashing_lab.user_store import JsonUserStore

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "users.json"
DEFAULT_OUTPUT_DIR = BASE_DIR / "outputs"


def get_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Password Hashing Evaluation Lab")
    subparsers = parser.add_subparsers(dest="command", required=True)

    register = subparsers.add_parser("register", help="Tạo người dùng mẫu và lưu hash")
    register.add_argument("username")
    register.add_argument("password")
    register.add_argument("--algo", default="argon2id", choices=["pbkdf2", "bcrypt", "argon2id"])
    register.add_argument("--db", default=str(DEFAULT_DB_PATH))

    login = subparsers.add_parser("login", help="Xác thực người dùng")
    login.add_argument("username")
    login.add_argument("password")
    login.add_argument("--db", default=str(DEFAULT_DB_PATH))

    list_users = subparsers.add_parser("list-users", help="Liệt kê người dùng đã lưu")
    list_users.add_argument("--db", default=str(DEFAULT_DB_PATH))

    benchmark = subparsers.add_parser("benchmark", help="Chạy benchmark và sinh báo cáo đầu ra")
    benchmark.add_argument("--output", default=str(DEFAULT_OUTPUT_DIR))
    benchmark.add_argument("--repetitions", type=int, default=5)

    show = subparsers.add_parser("show-config", help="Hiển thị cấu hình mặc định")
    show.add_argument("--algo", choices=["pbkdf2", "bcrypt", "argon2id"], default=None)

    sample = subparsers.add_parser("sample-hash", help="Sinh thử một hash để kiểm tra nhanh")
    sample.add_argument("password")
    sample.add_argument("--algo", default="argon2id", choices=["pbkdf2", "bcrypt", "argon2id"])

    return parser



def command_register(args: argparse.Namespace) -> int:
    store = JsonUserStore(args.db)
    record = store.register(args.username, args.password, args.algo)
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return 0



def command_login(args: argparse.Namespace) -> int:
    store = JsonUserStore(args.db)
    result = store.authenticate(args.username, args.password)
    print(json.dumps(result.__dict__, ensure_ascii=False, indent=2))
    return 0 if result.ok else 1



def command_list_users(args: argparse.Namespace) -> int:
    store = JsonUserStore(args.db)
    print(json.dumps(store.list_users(), ensure_ascii=False, indent=2))
    return 0



def command_benchmark(args: argparse.Namespace) -> int:
    outputs = generate_outputs(args.output, repetitions=args.repetitions)
    print(json.dumps({key: str(path) for key, path in outputs.items()}, ensure_ascii=False, indent=2))
    return 0



def command_show_config(args: argparse.Namespace) -> int:
    if args.algo:
        payload = {args.algo: DEFAULT_CONFIGS[args.algo]}
    else:
        payload = DEFAULT_CONFIGS
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0



def command_sample_hash(args: argparse.Namespace) -> int:
    hasher = build_hasher(args.algo)
    payload = {
        "algorithm": hasher.info.display_name,
        "parameters": hasher.info.parameters,
        "hash": hasher.hash(args.password),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0



def main() -> int:
    parser = get_parser()
    args = parser.parse_args()
    try:
        if args.command == "register":
            return command_register(args)
        if args.command == "login":
            return command_login(args)
        if args.command == "list-users":
            return command_list_users(args)
        if args.command == "benchmark":
            return command_benchmark(args)
        if args.command == "show-config":
            return command_show_config(args)
        if args.command == "sample-hash":
            return command_sample_hash(args)
    except PasswordHashingError as exc:
        print(f"Lỗi: {exc}")
        return 1
    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
