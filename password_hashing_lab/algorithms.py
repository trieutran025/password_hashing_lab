from __future__ import annotations

import base64
import hashlib
import hmac
import os
from dataclasses import dataclass
from typing import Any, Dict

import bcrypt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError


class PasswordHashingError(ValueError):
    """Raised when hashing or verification parameters are invalid."""


@dataclass(frozen=True)
class AlgorithmInfo:
    key: str
    display_name: str
    parameters: Dict[str, Any]
    notes: str = ""


class BaseHasher:
    info: AlgorithmInfo

    def hash(self, password: str) -> str:
        raise NotImplementedError

    def verify(self, password: str, encoded_hash: str) -> bool:
        raise NotImplementedError

    def needs_rehash(self, encoded_hash: str) -> bool:
        return False

    def describe(self) -> str:
        return ", ".join(f"{key}={value}" for key, value in self.info.parameters.items())


class PBKDF2Hasher(BaseHasher):
    def __init__(
        self,
        iterations: int = 600_000,
        hash_name: str = "sha256",
        salt_len: int = 16,
        dklen: int = 32,
    ) -> None:
        self.iterations = iterations
        self.hash_name = hash_name
        self.salt_len = salt_len
        self.dklen = dklen
        self.info = AlgorithmInfo(
            key="pbkdf2",
            display_name="PBKDF2-HMAC-SHA256",
            parameters={
                "iterations": self.iterations,
                "salt_len": self.salt_len,
                "dklen": self.dklen,
            },
            notes="Phù hợp khi cần tính tương thích cao hoặc môi trường yêu cầu FIPS.",
        )

    def _derive(self, password: str, salt: bytes) -> bytes:
        return hashlib.pbkdf2_hmac(
            self.hash_name,
            password.encode("utf-8"),
            salt,
            self.iterations,
            self.dklen,
        )

    def hash(self, password: str) -> str:
        salt = os.urandom(self.salt_len)
        digest = self._derive(password, salt)
        salt_b64 = base64.urlsafe_b64encode(salt).decode("ascii")
        digest_b64 = base64.urlsafe_b64encode(digest).decode("ascii")
        return f"pbkdf2_{self.hash_name}${self.iterations}${salt_b64}${digest_b64}"

    def verify(self, password: str, encoded_hash: str) -> bool:
        try:
            prefix, iterations, salt_b64, digest_b64 = encoded_hash.split("$")
            hash_name = prefix.replace("pbkdf2_", "", 1)
            salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
            expected = base64.urlsafe_b64decode(digest_b64.encode("ascii"))
        except Exception as exc:
            raise PasswordHashingError(f"Chuỗi PBKDF2 không hợp lệ: {exc}") from exc
        candidate = hashlib.pbkdf2_hmac(
            hash_name,
            password.encode("utf-8"),
            salt,
            int(iterations),
            len(expected),
        )
        return hmac.compare_digest(candidate, expected)

    def needs_rehash(self, encoded_hash: str) -> bool:
        try:
            prefix, iterations, _, digest_b64 = encoded_hash.split("$")
            hash_name = prefix.replace("pbkdf2_", "", 1)
            digest = base64.urlsafe_b64decode(digest_b64.encode("ascii"))
        except Exception:
            return True
        return (
            hash_name != self.hash_name
            or int(iterations) != self.iterations
            or len(digest) != self.dklen
        )


class BcryptHasher(BaseHasher):
    def __init__(self, rounds: int = 12) -> None:
        self.rounds = rounds
        self.info = AlgorithmInfo(
            key="bcrypt",
            display_name="bcrypt",
            parameters={"rounds": self.rounds},
            notes="Thích hợp cho hệ thống cũ; cần chú ý giới hạn đầu vào 72 byte.",
        )

    @staticmethod
    def _to_bytes(password: str) -> bytes:
        password_bytes = password.encode("utf-8")
        if len(password_bytes) > 72:
            raise PasswordHashingError(
                "bcrypt chỉ hỗ trợ mật khẩu tối đa 72 byte UTF-8. "
                "Hãy dùng Argon2id hoặc PBKDF2 cho mật khẩu dài hơn."
            )
        return password_bytes

    def hash(self, password: str) -> str:
        password_bytes = self._to_bytes(password)
        return bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=self.rounds)).decode("ascii")

    def verify(self, password: str, encoded_hash: str) -> bool:
        password_bytes = self._to_bytes(password)
        try:
            return bcrypt.checkpw(password_bytes, encoded_hash.encode("ascii"))
        except ValueError as exc:
            raise PasswordHashingError(f"Chuỗi bcrypt không hợp lệ: {exc}") from exc

    def needs_rehash(self, encoded_hash: str) -> bool:
        try:
            parts = encoded_hash.split("$")
            if len(parts) < 3:
                return True
            rounds = int(parts[2])
            version = parts[1]
        except Exception:
            return True
        return rounds != self.rounds or version not in {"2b", "2a", "2y"}


class Argon2idHasher(BaseHasher):
    def __init__(
        self,
        memory_cost: int = 19_456,
        time_cost: int = 2,
        parallelism: int = 1,
        hash_len: int = 32,
        salt_len: int = 16,
    ) -> None:
        self.memory_cost = memory_cost
        self.time_cost = time_cost
        self.parallelism = parallelism
        self.hash_len = hash_len
        self.salt_len = salt_len
        self.ph = PasswordHasher(
            time_cost=self.time_cost,
            memory_cost=self.memory_cost,
            parallelism=self.parallelism,
            hash_len=self.hash_len,
            salt_len=self.salt_len,
            type=Type.ID,
        )
        self.info = AlgorithmInfo(
            key="argon2id",
            display_name="Argon2id",
            parameters={
                "memory_cost_kib": self.memory_cost,
                "time_cost": self.time_cost,
                "parallelism": self.parallelism,
                "hash_len": self.hash_len,
                "salt_len": self.salt_len,
            },
            notes="Thuật toán hiện đại, nhấn mạnh khả năng chống dò tìm nhờ đặc tính memory-hard.",
        )

    def hash(self, password: str) -> str:
        return self.ph.hash(password)

    def verify(self, password: str, encoded_hash: str) -> bool:
        try:
            return self.ph.verify(encoded_hash, password)
        except VerifyMismatchError:
            return False
        except (InvalidHashError, VerificationError) as exc:
            raise PasswordHashingError(f"Chuỗi Argon2id không hợp lệ: {exc}") from exc

    def needs_rehash(self, encoded_hash: str) -> bool:
        try:
            return self.ph.check_needs_rehash(encoded_hash)
        except Exception:
            return True


DEFAULT_CONFIGS: Dict[str, Dict[str, Any]] = {
    "pbkdf2": {"iterations": 600_000, "hash_name": "sha256", "salt_len": 16, "dklen": 32},
    "bcrypt": {"rounds": 12},
    "argon2id": {
        "memory_cost": 19_456,
        "time_cost": 2,
        "parallelism": 1,
        "hash_len": 32,
        "salt_len": 16,
    },
}


def build_hasher(algorithm: str, **overrides: Any) -> BaseHasher:
    normalized = algorithm.lower()
    config = {**DEFAULT_CONFIGS.get(normalized, {}), **overrides}
    if normalized == "pbkdf2":
        return PBKDF2Hasher(**config)
    if normalized == "bcrypt":
        return BcryptHasher(**config)
    if normalized in {"argon2", "argon2id"}:
        return Argon2idHasher(**config)
    raise PasswordHashingError(f"Thuật toán không được hỗ trợ: {algorithm}")
