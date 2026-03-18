from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from password_hashing_lab.algorithms import PasswordHashingError, build_hasher


@dataclass
class AuthResult:
    username: str
    algorithm: str
    ok: bool
    needs_rehash: bool
    message: str


class JsonUserStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self._write({})

    def _read(self) -> Dict[str, Any]:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, payload: Dict[str, Any]) -> None:
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def register(self, username: str, password: str, algorithm: str) -> Dict[str, Any]:
        data = self._read()
        if username in data:
            raise PasswordHashingError(f"Người dùng '{username}' đã tồn tại.")
        hasher = build_hasher(algorithm)
        encoded_hash = hasher.hash(password)
        record = {
            "username": username,
            "algorithm": hasher.info.key,
            "password_hash": encoded_hash,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "parameters": hasher.info.parameters,
        }
        data[username] = record
        self._write(data)
        return record

    def authenticate(self, username: str, password: str) -> AuthResult:
        data = self._read()
        record = data.get(username)
        if not record:
            return AuthResult(username=username, algorithm="unknown", ok=False, needs_rehash=False, message="Không tìm thấy người dùng.")
        hasher = build_hasher(record["algorithm"])
        ok = hasher.verify(password, record["password_hash"])
        if not ok:
            return AuthResult(
                username=username,
                algorithm=record["algorithm"],
                ok=False,
                needs_rehash=False,
                message="Mật khẩu không đúng.",
            )
        needs_rehash = hasher.needs_rehash(record["password_hash"])
        return AuthResult(
            username=username,
            algorithm=record["algorithm"],
            ok=True,
            needs_rehash=needs_rehash,
            message="Đăng nhập thành công." + (" Nên thực hiện rehash." if needs_rehash else ""),
        )

    def get_user(self, username: str) -> Optional[Dict[str, Any]]:
        return self._read().get(username)

    def list_users(self) -> Dict[str, Any]:
        return self._read()
