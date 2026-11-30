# make_test_files.py
import os
import sys

CHUNK_SIZE = 65536  # 64 KB chunks so large files never sit in RAM


def make_test_file(filepath, size_bytes):
    os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
    remaining = size_bytes
    with open(filepath, "wb") as f:
        while remaining > 0:
            chunk_len = min(CHUNK_SIZE, remaining)
            f.write(os.urandom(chunk_len))
            remaining -= chunk_len
    print(f"Created {filepath} ({size_bytes} bytes / {size_bytes / (1024 * 1024):.2f} MiB)")


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "test_files"
    # Default suite: 25 MiB (cloud-safe), plus 500 MiB and 2 GiB when --full is passed
    targets = [
        ("test_1mb.bin", 1 * 1024 * 1024),
        ("test_10mb.bin", 10 * 1024 * 1024),
        ("test_50mb.bin", 50 * 1024 * 1024),
    ]
    if "--full" in sys.argv:
        targets.extend([
            ("test_500mb.bin", 500 * 1024 * 1024),
            ("test_2gb.bin", 2 * 1024 * 1024 * 1024),
        ])

    for name, size in targets:
        make_test_file(os.path.join(out_dir, name), size)


if __name__ == "__main__":
    main()