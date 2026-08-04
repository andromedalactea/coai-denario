"""IAU404 symposium corpus loading for Denario / open-coscientist idea runs.

Splits ``00_COMBINED_PLAYLIST.md`` into individual talks and embeds **N random
videos** (default 2) into the research goal so the LLM sees compact symposium
grounding (not a filesystem path and not a huge transcript dump).

Open-coscientist still owns literature search/analysis; this corpus is the
meeting-grounding context for hypothesis *inspiration*.
"""

from __future__ import annotations

import json
import os
import random
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import REPO_DIR

_DEFAULT_PROMPTS_DIR = REPO_DIR / "develop-eggs" / "prompts"
DEFAULT_PROMPT_FILE = _DEFAULT_PROMPTS_DIR / "technosignatures_iaus404.md"
DEFAULT_CONTEXT_FILE = _DEFAULT_PROMPTS_DIR / "00_COMBINED_PLAYLIST.md"
CONTEXT_PLACEHOLDER = "{{CONTEXT_FILE}}"

# Default: how many talks are drawn at random per run.
# Override with IAU404_NUM_VIDEOS (legacy alias: IAU404_MAX_VIDEOS).
DEFAULT_MAX_VIDEOS = 2

# Truncate any single talk longer than this (chars) so one outlier cannot
# re-bloat the research goal. Override with IAU404_MAX_CHARS_PER_VIDEO.
DEFAULT_MAX_CHARS_PER_VIDEO = 24_000  # ≈6k tokens

# Legacy env IAU404_CONTEXT_CHUNKS is ignored for sampling size; kept only so
# older scripts that set it do not crash. Prefer IAU404_MAX_VIDEOS.

_VIDEO_SPLIT_RE = re.compile(r"(?=^# (?!IAU Symposium).+$)", re.MULTILINE)
_TITLE_RE = re.compile(r"^# (.+)$", re.MULTILINE)


@dataclass
class ContextChunk:
    """One small slice of IAU404 talk transcripts (N randomly drawn videos)."""

    index: int
    num_chunks: int
    video_start: int
    video_end: int  # exclusive
    titles: list[str]
    text: str
    char_count: int = 0
    video_indices: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.char_count = len(self.text)
        if not self.video_indices:
            self.video_indices = list(range(self.video_start, self.video_end))


@dataclass
class LoadedIau404Goal:
    """Research goal ready for Denario ``set_data_description`` / OC."""

    research_goal: str
    prompt_file: str
    context_file: str
    chunk: ContextChunk
    seed: int | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def to_meta_dict(self) -> dict[str, Any]:
        return {
            "prompt_file": self.prompt_file,
            "context_file": self.context_file,
            "seed": self.seed,
            "chunk_index": self.chunk.index,
            "num_chunks": self.chunk.num_chunks,
            "video_start": self.chunk.video_start,
            "video_end": self.chunk.video_end,
            "video_indices": self.chunk.video_indices,
            "video_count": len(self.chunk.video_indices),
            "chunk_chars": self.chunk.char_count,
            "approx_tokens": self.chunk.char_count // 4,
            "titles": self.chunk.titles,
            **self.meta,
        }


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def _resolve_path(env_name: str, default: Path) -> Path:
    raw = os.getenv(env_name)
    if raw and raw.strip():
        return Path(raw).expanduser().resolve()
    return default.resolve()


def _split_videos(context_text: str) -> list[str]:
    parts = _VIDEO_SPLIT_RE.split(context_text)
    return [p for p in parts[1:] if p.strip()]


def _video_title(video_text: str, fallback: str) -> str:
    m = _TITLE_RE.search(video_text)
    return m.group(1).strip() if m else fallback


def _truncate_video(video_text: str, max_chars: int) -> str:
    if max_chars < 1 or len(video_text) <= max_chars:
        return video_text
    # Keep title line + truncated body so the talk identity remains.
    lines = video_text.splitlines(keepends=True)
    if not lines:
        return video_text[:max_chars]
    title = lines[0]
    body_budget = max(0, max_chars - len(title) - 80)
    body = "".join(lines[1:])[:body_budget]
    return (
        title
        + body
        + "\n\n[... transcript truncated for context budget ...]\n"
    )


def build_video_windows(
    context_text: str,
    *,
    max_videos: int = DEFAULT_MAX_VIDEOS,
    max_chars_per_video: int = DEFAULT_MAX_CHARS_PER_VIDEO,
) -> list[ContextChunk]:
    """Build every contiguous window of 1..max_videos talks.

    Each window is a selectable ``ContextChunk``. Whole talks are preserved
    (never cut mid-transcript except via per-video char cap).
    """
    if max_videos < 1:
        raise ValueError("max_videos must be >= 1")

    videos = _split_videos(context_text)
    if not videos:
        return [
            ContextChunk(
                index=0,
                num_chunks=1,
                video_start=0,
                video_end=1,
                titles=["(full context file)"],
                text=context_text.strip() + "\n",
            )
        ]

    capped = [
        _truncate_video(v, max_chars_per_video) for v in videos
    ]
    windows: list[ContextChunk] = []
    # Prefer windows of exactly max_videos when possible; also allow smaller
    # windows at the end of the playlist so every talk can be sampled.
    for size in range(max_videos, 0, -1):
        for start in range(0, len(capped) - size + 1):
            end = start + size
            body = "".join(capped[start:end]).strip() + "\n"
            titles = [
                _video_title(capped[i], f"video_{i}")
                for i in range(start, end)
            ]
            windows.append(
                ContextChunk(
                    index=len(windows),
                    num_chunks=0,  # filled after all windows built
                    video_start=start,
                    video_end=end,
                    titles=titles,
                    text=body,
                )
            )
        # Only generate smaller sizes if we cannot fill max_videos windows
        # (e.g. playlist shorter than max_videos). For a normal playlist we
        # stop after size == max_videos so sampling stays at 1–2 talks.
        if len(capped) >= max_videos:
            break

    n = len(windows)
    for w in windows:
        w.num_chunks = n
    return windows


def sample_random_videos(
    context_text: str,
    *,
    num_videos: int = DEFAULT_MAX_VIDEOS,
    max_chars_per_video: int = DEFAULT_MAX_CHARS_PER_VIDEO,
    seed: int | None = None,
    video_indices: list[int] | None = None,
) -> ContextChunk:
    """Draw ``num_videos`` talks at random (no adjacency constraint).

    Talks are emitted in playlist order so the sample still reads coherently.
    Pass ``video_indices`` to pin an exact selection instead of sampling.
    """
    if num_videos < 1:
        raise ValueError("num_videos must be >= 1")

    videos = _split_videos(context_text)
    if not videos:
        return ContextChunk(
            index=0,
            num_chunks=1,
            video_start=0,
            video_end=1,
            titles=["(full context file)"],
            text=context_text.strip() + "\n",
        )

    total = len(videos)
    if video_indices is not None:
        chosen = sorted({i for i in video_indices if 0 <= i < total})
        if not chosen:
            raise ValueError(f"video_indices out of range [0, {total - 1}]")
    else:
        rng = random.Random(seed)
        chosen = sorted(rng.sample(range(total), k=min(num_videos, total)))

    capped = [_truncate_video(videos[i], max_chars_per_video) for i in chosen]
    body = "\n\n".join(v.strip() for v in capped) + "\n"
    return ContextChunk(
        index=0,
        num_chunks=total,
        video_start=chosen[0],
        video_end=chosen[-1] + 1,
        titles=[_video_title(v, f"video_{i}") for v, i in zip(capped, chosen)],
        text=body,
        video_indices=chosen,
    )


def split_playlist_into_chunks(
    context_text: str,
    *,
    num_chunks: int | None = None,
    max_videos: int = DEFAULT_MAX_VIDEOS,
    max_chars_per_video: int = DEFAULT_MAX_CHARS_PER_VIDEO,
) -> list[ContextChunk]:
    """Compatibility wrapper: return selectable 1–2 video windows.

    ``num_chunks`` is ignored for sizing (legacy). Prefer ``max_videos``.
    """
    del num_chunks  # legacy no-op
    return build_video_windows(
        context_text,
        max_videos=max_videos,
        max_chars_per_video=max_chars_per_video,
    )


def select_chunk(
    chunks: list[ContextChunk],
    *,
    chunk_index: int | None = None,
    seed: int | None = None,
) -> tuple[ContextChunk, int | None]:
    """Pick a chunk: fixed index if given, else random (optionally seeded)."""
    if not chunks:
        raise ValueError("no context chunks available")
    if chunk_index is not None:
        if chunk_index < 0 or chunk_index >= len(chunks):
            raise ValueError(
                f"chunk_index={chunk_index} out of range [0, {len(chunks) - 1}]"
            )
        return chunks[chunk_index], seed

    rng = random.Random(seed)
    chosen = rng.choice(chunks)
    return chosen, seed


def _embed_chunk_block(chunk: ContextChunk) -> str:
    title_lines = "\n".join(f"- {t}" for t in chunk.titles)
    n_videos = len(chunk.video_indices) or (chunk.video_end - chunk.video_start)
    positions = ", ".join(str(i + 1) for i in chunk.video_indices)
    return (
        f"### IAU404 transcript sample "
        f"({n_videos} randomly selected talk(s) — corpus positions {positions} "
        f"of {chunk.num_chunks}; {chunk.char_count} chars)\n\n"
        "Talks included in this run:\n"
        f"{title_lines}\n\n"
        "Use the mechanisms, observables, and detection logic in the transcripts "
        "below as inspiration. Synthesize **original** bio-technosignature "
        "hypotheses — do not copy any talk verbatim. Open-coscientist will "
        "separately retrieve and analyze published literature; treat this sample "
        "as compact symposium grounding for novelty and framing.\n\n"
        "---- BEGIN IAU404 TRANSCRIPT SAMPLE ----\n\n"
        f"{chunk.text.rstrip()}\n\n"
        "---- END IAU404 TRANSCRIPT SAMPLE ----\n"
    )


def build_research_goal(
    prompt_text: str,
    chunk: ContextChunk,
) -> str:
    """Inject the selected transcript sample into the technosignatures prompt."""
    block = _embed_chunk_block(chunk)
    if CONTEXT_PLACEHOLDER in prompt_text:
        return prompt_text.replace(CONTEXT_PLACEHOLDER, "\n\n" + block + "\n")
    return (
        prompt_text.rstrip()
        + "\n\n## IAU Symposium 404 Inspiration Corpus (this run)\n\n"
        + block
    )


def load_iau404_research_goal(
    *,
    prompt_file: Path | str | None = None,
    context_file: Path | str | None = None,
    num_chunks: int | None = None,
    max_videos: int | None = None,
    max_chars_per_video: int | None = None,
    chunk_index: int | None = None,
    seed: int | None = None,
) -> LoadedIau404Goal:
    """Load prompt + N random playlist talks → research goal.

    Env overrides (when args are None):
      - ``IAU404_PROMPT_FILE`` / ``PROMPT_FILE``
      - ``IAU404_CONTEXT_FILE`` / ``CONTEXT_FILE``
      - ``IAU404_NUM_VIDEOS`` / ``IAU404_MAX_VIDEOS`` (default 2)
      - ``IAU404_MAX_CHARS_PER_VIDEO`` (default 24000)
      - ``IAU404_VIDEO_INDICES`` (comma-separated, pins the exact talks)
      - ``IAU404_CHUNK_SEED`` (reproducible random draw)
    """
    del num_chunks, chunk_index  # legacy no-ops; see IAU404_VIDEO_INDICES

    prompt_path = (
        Path(prompt_file).expanduser().resolve()
        if prompt_file is not None
        else _resolve_path(
            "IAU404_PROMPT_FILE",
            Path(os.getenv("PROMPT_FILE") or DEFAULT_PROMPT_FILE),
        )
    )
    if context_file is not None:
        context_path = Path(context_file).expanduser().resolve()
    elif os.getenv("IAU404_CONTEXT_FILE", "").strip():
        context_path = Path(os.environ["IAU404_CONTEXT_FILE"]).expanduser().resolve()
    elif os.getenv("CONTEXT_FILE", "").strip():
        context_path = Path(os.environ["CONTEXT_FILE"]).expanduser().resolve()
    else:
        context_path = DEFAULT_CONTEXT_FILE.resolve()

    if max_videos is not None:
        n_videos = max_videos
    else:
        n_videos = _env_int(
            "IAU404_NUM_VIDEOS", _env_int("IAU404_MAX_VIDEOS", DEFAULT_MAX_VIDEOS)
        )
    n_videos = max(1, n_videos)

    char_cap = (
        max_chars_per_video
        if max_chars_per_video is not None
        else _env_int("IAU404_MAX_CHARS_PER_VIDEO", DEFAULT_MAX_CHARS_PER_VIDEO)
    )

    raw_indices = (os.getenv("IAU404_VIDEO_INDICES") or "").strip()
    pinned = (
        [int(p) for p in re.split(r"[,\s]+", raw_indices) if p]
        if raw_indices
        else None
    )

    if seed is None:
        raw_seed = os.getenv("IAU404_CHUNK_SEED")
        if raw_seed is not None and raw_seed.strip() != "":
            seed = int(raw_seed)

    if not prompt_path.is_file():
        raise FileNotFoundError(f"IAU404 prompt not found: {prompt_path}")
    if not context_path.is_file():
        raise FileNotFoundError(f"IAU404 context playlist not found: {context_path}")

    prompt_text = prompt_path.read_text(encoding="utf-8")
    context_text = context_path.read_text(encoding="utf-8")
    chosen = sample_random_videos(
        context_text,
        num_videos=n_videos,
        max_chars_per_video=char_cap,
        seed=seed,
        video_indices=pinned,
    )
    goal = build_research_goal(prompt_text, chosen)

    return LoadedIau404Goal(
        research_goal=goal,
        prompt_file=str(prompt_path),
        context_file=str(context_path),
        chunk=chosen,
        seed=seed,
        meta={
            "videos_available": chosen.num_chunks,
            "num_videos": n_videos,
            "max_chars_per_video": char_cap,
            "sampling": "pinned" if pinned else f"random_{n_videos}_talks",
        },
    )


def write_chunk_meta(project_dir: Path | str, loaded: LoadedIau404Goal) -> Path:
    """Persist which sample was used under ``input_files/iau404_chunk_meta.json``."""
    from .config import INPUT_FILES

    out_dir = Path(project_dir) / INPUT_FILES
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "iau404_chunk_meta.json"
    path.write_text(
        json.dumps(loaded.to_meta_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    index_md = out_dir / "iau404_chunk_index.md"
    n_videos = len(loaded.chunk.video_indices)
    positions = ", ".join(str(i + 1) for i in loaded.chunk.video_indices)
    lines = [
        f"# IAU404 context sample ({n_videos} of {loaded.chunk.num_chunks} talks)",
        "",
        f"- corpus positions: {positions}",
        f"- chars: {loaded.chunk.char_count}",
        f"- approx_tokens: {loaded.chunk.char_count // 4}",
        f"- seed: {loaded.seed}",
        "",
        "## Talks in this sample",
        "",
    ]
    for t in loaded.chunk.titles:
        lines.append(f"- {t}")
    index_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
