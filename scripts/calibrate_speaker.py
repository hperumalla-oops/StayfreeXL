"""Print speaker-similarity scores for a folder of WAVs, to tune the doctor/patient thresholds.

Usage:
    python scripts/calibrate_speaker.py path/to/wavs [--enroll doctor1.wav doctor2.wav doctor3.wav]

Name files by speaker prefix (e.g. doctor_01.wav, patient_03.wav). Without --enroll, every file whose
name starts with "doctor" is averaged into the enrolled profile.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.providers.speaker import OnnxSpeakerVerifier, average_embeddings  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--enroll", nargs="*", default=None)
    args = ap.parse_args()
    s = get_settings()
    v = OnnxSpeakerVerifier(s.speaker_model_file)
    files = sorted(Path(args.folder).glob("*.wav"))
    enroll = [Path(p) for p in args.enroll] if args.enroll else [f for f in files if f.name.lower().startswith("doctor")][:3]
    if not enroll:
        sys.exit("No enrollment clips (pass --enroll or name files doctor_*.wav)")
    profile = average_embeddings([e for e in (v.embed(p.read_bytes()) for p in enroll) if e])
    print(f"enrolled from: {[p.name for p in enroll]}")
    print(f"thresholds: doctor >= {s.SPEAKER_DOCTOR_THRESHOLD}, patient <= {s.SPEAKER_PATIENT_THRESHOLD}\n")
    by_group: dict[str, list[float]] = {}
    for f in files:
        emb = v.embed(f.read_bytes())
        if emb is None:
            print(f"{f.name:40s}  (too short)")
            continue
        sim = v.similarity(emb, profile)
        label = "doctor" if sim >= s.SPEAKER_DOCTOR_THRESHOLD else "patient" if sim <= s.SPEAKER_PATIENT_THRESHOLD else "unknown"
        group = f.name.split("_")[0].lower()
        by_group.setdefault(group, []).append(sim)
        print(f"{f.name:40s}  sim={sim:+.3f}  -> {label}")
    print()
    for g, vals in by_group.items():
        print(f"{g:10s} n={len(vals):3d} min={min(vals):+.3f} mean={sum(vals) / len(vals):+.3f} max={max(vals):+.3f}")


if __name__ == "__main__":
    main()
