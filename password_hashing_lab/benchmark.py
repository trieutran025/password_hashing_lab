from __future__ import annotations

import json
import os
import resource
import time
from dataclasses import dataclass
from multiprocessing import Pipe, Process
from pathlib import Path
from typing import Any, Dict, Iterable, List

import matplotlib.pyplot as plt
import pandas as pd
import psutil

from password_hashing_lab.algorithms import build_hasher


PASSWORD_SAMPLES = [
    ("short_basic", "P@ssw0rd"),
    ("medium_mix", "Dnang2026!BaoMat"),
    ("long_phrase", "CorrectHorseBatteryStaple2026!"),
    ("longer_random", "Q7v#9Lm!2Zx@4Nd$8Pa%1Rt^6Ks*3Wy"),
    ("near_bcrypt_limit", "A1!b2@C3#d4$E5%f6^G7&h8*J9(k0)L1+m2"),
]

DEFAULT_CASES = [
    {
        "algorithm": "pbkdf2",
        "label": "PBKDF2-HMAC-SHA256",
        "parameters": {"iterations": 600_000, "hash_name": "sha256", "salt_len": 16, "dklen": 32},
    },
    {
        "algorithm": "bcrypt",
        "label": "bcrypt",
        "parameters": {"rounds": 12},
    },
    {
        "algorithm": "argon2id",
        "label": "Argon2id",
        "parameters": {"memory_cost": 19_456, "time_cost": 2, "parallelism": 1, "hash_len": 32, "salt_len": 16},
    },
]

TUNING_CASES = [
    {"algorithm": "pbkdf2", "label": "PBKDF2 200k", "parameters": {"iterations": 200_000, "hash_name": "sha256", "salt_len": 16, "dklen": 32}},
    {"algorithm": "pbkdf2", "label": "PBKDF2 400k", "parameters": {"iterations": 400_000, "hash_name": "sha256", "salt_len": 16, "dklen": 32}},
    {"algorithm": "pbkdf2", "label": "PBKDF2 600k", "parameters": {"iterations": 600_000, "hash_name": "sha256", "salt_len": 16, "dklen": 32}},
    {"algorithm": "bcrypt", "label": "bcrypt 10", "parameters": {"rounds": 10}},
    {"algorithm": "bcrypt", "label": "bcrypt 12", "parameters": {"rounds": 12}},
    {"algorithm": "bcrypt", "label": "bcrypt 14", "parameters": {"rounds": 14}},
    {"algorithm": "argon2id", "label": "Argon2id 9MiB t4", "parameters": {"memory_cost": 9_216, "time_cost": 4, "parallelism": 1, "hash_len": 32, "salt_len": 16}},
    {"algorithm": "argon2id", "label": "Argon2id 19MiB t2", "parameters": {"memory_cost": 19_456, "time_cost": 2, "parallelism": 1, "hash_len": 32, "salt_len": 16}},
    {"algorithm": "argon2id", "label": "Argon2id 46MiB t1", "parameters": {"memory_cost": 47_104, "time_cost": 1, "parallelism": 1, "hash_len": 32, "salt_len": 16}},
]


@dataclass
class BenchmarkPayload:
    algorithm: str
    label: str
    parameters: Dict[str, Any]
    password_label: str
    password: str
    repetition: int


def _worker(payload: BenchmarkPayload, conn) -> None:
    try:
        hasher = build_hasher(payload.algorithm, **payload.parameters)
        process = psutil.Process(os.getpid())
        baseline_rss_kb = process.memory_info().rss // 1024
        start_hash = time.perf_counter_ns()
        encoded_hash = hasher.hash(payload.password)
        end_hash = time.perf_counter_ns()
        start_verify = time.perf_counter_ns()
        verified = hasher.verify(payload.password, encoded_hash)
        end_verify = time.perf_counter_ns()
        maxrss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        conn.send(
            {
                "algorithm": payload.algorithm,
                "label": payload.label,
                "parameters": json.dumps(payload.parameters, ensure_ascii=False),
                "password_label": payload.password_label,
                "password_length": len(payload.password),
                "repetition": payload.repetition,
                "hash_ms": round((end_hash - start_hash) / 1_000_000, 3),
                "verify_ms": round((end_verify - start_verify) / 1_000_000, 3),
                "peak_rss_kb": int(max(0, maxrss_kb - baseline_rss_kb)),
                "hash_length": len(encoded_hash),
                "verified": bool(verified),
            }
        )
    except Exception as exc:
        conn.send({
            "algorithm": payload.algorithm,
            "label": payload.label,
            "parameters": json.dumps(payload.parameters, ensure_ascii=False),
            "password_label": payload.password_label,
            "password_length": len(payload.password),
            "repetition": payload.repetition,
            "error": str(exc),
        })
    finally:
        conn.close()



def _run_payload(payload: BenchmarkPayload) -> Dict[str, Any]:
    parent_conn, child_conn = Pipe(duplex=False)
    process = Process(target=_worker, args=(payload, child_conn))
    process.start()
    result = parent_conn.recv()
    process.join()
    if process.exitcode not in {0, None}:
        raise RuntimeError(f"Tiến trình benchmark thất bại với exit code {process.exitcode}: {result}")
    if "error" in result:
        raise RuntimeError(f"Benchmark lỗi: {result['error']}")
    return result



def run_default_suite(repetitions: int = 5) -> pd.DataFrame:
    rows: List[Dict[str, Any]] = []
    for case in DEFAULT_CASES:
        for password_label, password in PASSWORD_SAMPLES:
            for repetition in range(1, repetitions + 1):
                payload = BenchmarkPayload(
                    algorithm=case["algorithm"],
                    label=case["label"],
                    parameters=case["parameters"],
                    password_label=password_label,
                    password=password,
                    repetition=repetition,
                )
                rows.append(_run_payload(payload))
    return pd.DataFrame(rows)



def run_tuning_suite(repetitions: int = 3) -> pd.DataFrame:
    standard_password = "DanhGiaBaoMat2026!Demo"
    rows: List[Dict[str, Any]] = []
    for case in TUNING_CASES:
        for repetition in range(1, repetitions + 1):
            payload = BenchmarkPayload(
                algorithm=case["algorithm"],
                label=case["label"],
                parameters=case["parameters"],
                password_label="standard_password",
                password=standard_password,
                repetition=repetition,
            )
            rows.append(_run_payload(payload))
    return pd.DataFrame(rows)



def summarize_default(df: pd.DataFrame) -> pd.DataFrame:
    grouped = (
        df.groupby(["algorithm", "label", "parameters"], as_index=False)
        .agg(
            avg_hash_ms=("hash_ms", "mean"),
            avg_verify_ms=("verify_ms", "mean"),
            avg_peak_rss_kb=("peak_rss_kb", "mean"),
            avg_hash_length=("hash_length", "mean"),
            success_rate=("verified", "mean"),
            min_hash_ms=("hash_ms", "min"),
            max_hash_ms=("hash_ms", "max"),
        )
    )
    grouped["avg_peak_rss_mb"] = grouped["avg_peak_rss_kb"] / 1024
    grouped["success_rate"] = (grouped["success_rate"] * 100).round(1)
    grouped["avg_hash_ms"] = grouped["avg_hash_ms"].round(3)
    grouped["avg_verify_ms"] = grouped["avg_verify_ms"].round(3)
    grouped["avg_peak_rss_mb"] = grouped["avg_peak_rss_mb"].round(3)
    grouped["avg_hash_length"] = grouped["avg_hash_length"].round(1)
    grouped["min_hash_ms"] = grouped["min_hash_ms"].round(3)
    grouped["max_hash_ms"] = grouped["max_hash_ms"].round(3)
    return grouped.sort_values(by="avg_hash_ms", ascending=True).reset_index(drop=True)



def summarize_tuning(df: pd.DataFrame) -> pd.DataFrame:
    grouped = (
        df.groupby(["algorithm", "label", "parameters"], as_index=False)
        .agg(
            avg_hash_ms=("hash_ms", "mean"),
            avg_verify_ms=("verify_ms", "mean"),
            avg_peak_rss_kb=("peak_rss_kb", "mean"),
        )
    )
    grouped["avg_hash_ms"] = grouped["avg_hash_ms"].round(3)
    grouped["avg_verify_ms"] = grouped["avg_verify_ms"].round(3)
    grouped["avg_peak_rss_mb"] = (grouped["avg_peak_rss_kb"] / 1024).round(3)
    return grouped



def _save_bar_chart(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    output_path: Path,
    y_label: str,
) -> None:
    plt.figure(figsize=(8.4, 4.8))
    plt.bar(df[x_col], df[y_col])
    plt.title(title)
    plt.ylabel(y_label)
    plt.xticks(rotation=15)
    plt.tight_layout()
    plt.savefig(output_path, dpi=220)
    plt.close()



def _save_group_chart(df: pd.DataFrame, output_path: Path) -> None:
    ordered = df.copy()
    ordered["sort_key"] = ordered["algorithm"].map({"pbkdf2": 0, "bcrypt": 1, "argon2id": 2})
    ordered = ordered.sort_values(["sort_key", "avg_hash_ms", "label"])
    plt.figure(figsize=(9, 5.4))
    plt.bar(ordered["label"], ordered["avg_hash_ms"])
    plt.title("Ảnh hưởng của tham số cấu hình đến thời gian băm")
    plt.ylabel("Thời gian băm trung bình (ms)")
    plt.xticks(rotation=25, ha="right")
    plt.tight_layout()
    plt.savefig(output_path, dpi=220)
    plt.close()



def create_dashboard(summary_df: pd.DataFrame, tuning_df: pd.DataFrame, output_dir: Path) -> Path:
    html = f"""
<!DOCTYPE html>
<html lang=\"vi\">
<head>
  <meta charset=\"utf-8\" />
  <title>Password Hashing Evaluation Lab</title>
  <style>
    body {{ font-family: Arial, sans-serif; margin: 32px; color: #222; }}
    h1, h2 {{ color: #0b3d91; }}
    .meta {{ background: #f5f7fb; padding: 16px; border-radius: 10px; margin-bottom: 20px; }}
    table {{ border-collapse: collapse; width: 100%; margin: 16px 0 28px; }}
    th, td {{ border: 1px solid #d6dbe4; padding: 10px; text-align: left; }}
    th {{ background: #eef3ff; }}
    img {{ max-width: 100%; border: 1px solid #d6dbe4; border-radius: 8px; margin: 12px 0 24px; }}
    .note {{ font-size: 14px; color: #555; }}
  </style>
</head>
<body>
  <h1>Password Hashing Evaluation Lab</h1>
  <div class=\"meta\">
    <p><strong>Mục tiêu:</strong> minh họa lưu trữ mật khẩu an toàn và so sánh PBKDF2, bcrypt, Argon2id.</p>
    <p><strong>Đầu ra:</strong> bảng benchmark tổng hợp, biểu đồ trực quan và dữ liệu chi tiết để đưa vào báo cáo khóa luận.</p>
  </div>
  <h2>1. Kết quả benchmark mặc định</h2>
  {summary_df.to_html(index=False)}
  <img src=\"hash_time.png\" alt=\"Biểu đồ thời gian băm\" />
  <img src=\"verify_time.png\" alt=\"Biểu đồ thời gian xác thực\" />
  <img src=\"memory_usage.png\" alt=\"Biểu đồ bộ nhớ\" />
  <h2>2. Độ nhạy theo tham số</h2>
  {tuning_df.to_html(index=False)}
  <img src=\"tuning_hash_time.png\" alt=\"Biểu đồ tuning\" />
  <p class=\"note\">Lưu ý: số liệu phụ thuộc cấu hình phần cứng và thư viện đang dùng. Vì vậy kết quả được xem là số liệu minh họa cho mô hình thực nghiệm.</p>
</body>
</html>
"""
    output_path = output_dir / "dashboard.html"
    output_path.write_text(html, encoding="utf-8")
    return output_path



def generate_outputs(output_dir: str | Path, repetitions: int = 5) -> Dict[str, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    detail_df = run_default_suite(repetitions=repetitions)
    summary_df = summarize_default(detail_df)
    tuning_df = summarize_tuning(run_tuning_suite(repetitions=3))

    detail_path = out / "benchmark_detail.csv"
    summary_path = out / "benchmark_summary.csv"
    tuning_path = out / "benchmark_tuning.csv"
    detail_df.to_csv(detail_path, index=False)
    summary_df.to_csv(summary_path, index=False)
    tuning_df.to_csv(tuning_path, index=False)

    hash_chart = out / "hash_time.png"
    verify_chart = out / "verify_time.png"
    memory_chart = out / "memory_usage.png"
    tuning_chart = out / "tuning_hash_time.png"
    _save_bar_chart(summary_df, "label", "avg_hash_ms", "Thời gian băm trung bình theo thuật toán", hash_chart, "Thời gian băm trung bình (ms)")
    _save_bar_chart(summary_df, "label", "avg_verify_ms", "Thời gian xác thực trung bình theo thuật toán", verify_chart, "Thời gian xác thực trung bình (ms)")
    _save_bar_chart(summary_df, "label", "avg_peak_rss_mb", "Bộ nhớ tăng thêm trung bình (MB)", memory_chart, "Bộ nhớ tăng thêm trung bình (MB)")
    _save_group_chart(tuning_df, tuning_chart)

    dashboard_path = create_dashboard(summary_df, tuning_df, out)

    return {
        "detail_csv": detail_path,
        "summary_csv": summary_path,
        "tuning_csv": tuning_path,
        "hash_chart": hash_chart,
        "verify_chart": verify_chart,
        "memory_chart": memory_chart,
        "tuning_chart": tuning_chart,
        "dashboard": dashboard_path,
    }
