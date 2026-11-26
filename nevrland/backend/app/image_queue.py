"""The images being made: a first-in, first-out queue (`ImageQueue`) whose
one daemon thread runs a job at a time. A job carries its own `work`, so
the queue knows nothing of the App; which job runs next, whether a new one
is refused and what the badge reads are pure functions of the running and
the waiting jobs.

Every nevrland process over one home folder takes turns: an exclusive OS lock
on the queue's lock file is held for the whole of a job's work. The OS
frees it when a process dies, so no lock is ever stale; the file is never
deleted.

The queue's own lock is never held while a job works, a turn is waited for
or the change hook runs: the app's thread adds jobs, and the hook repaints
what reads the queue."""

import contextlib
import itertools
import sys
import threading
from collections import deque
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, BinaryIO

from nevrland.backend.errors import Conflict, Unavailable

if sys.platform == "win32":
    import msvcrt
else:
    import fcntl

_UNCHANGED_SCENE = (
    "Nothing in the story has changed since the image being made. "
    "When it is done, use Regenerate or Edit on it."
)
_IMAGE_BUSY = "A new version of this image is being made already."
_WAITING = "Waiting"
_WAITING_ELSEWHERE = "Waiting for another terminal"
_RETRY = 0.5  # seconds between two tries for the lock file
_KEPT = 20  # finished jobs remembered
# Seconds the badge goes on telling how the last job ended.
_ANNOUNCED = {"done": 10.0, "failed": 30.0}

# What a job's work tells the queue of itself as it goes: `Job`'s `stage`,
# `notice`, `image_id` and `iteration_id`, by keyword.
Report = Callable[..., None]


@dataclass(frozen=True)
class Job:
    """One image asked for: what a frontend is told of it, `work` that
    makes it, and for a scene the `digest` of the messages it paints."""

    story_id: int
    story_title: str
    source: str
    work: Callable[[Report], None]
    image_id: int | None = None
    digest: str = ""
    id: int = 0  # until queued
    status: str = "waiting"  # 'waiting' | 'running' | 'done' | 'failed'
    stage: str = _WAITING
    error: str = ""
    notice: str = ""
    iteration_id: int | None = None  # the version made, once it is saved


@dataclass(frozen=True)
class Snapshot:
    """The queue as it stands: the running job, the waiting ones in order,
    the last ones finished, newest first, and the badge."""

    running: Job | None
    waiting: tuple[Job, ...]
    finished: tuple[Job, ...]
    badge: str


class ImageQueue:
    """The queue of one process. `lock_path` is the file the processes of
    a home folder take turns by; `on_change` runs after every change, on
    whichever thread made it. Starts nothing and touches no file until the
    first job."""

    def __init__(self, lock_path: Path, on_change: Callable[[], None]) -> None:
        self._lock_path = lock_path
        self._on_change = on_change
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._closed = threading.Event()
        self._ids = itertools.count(1)
        self._running: Job | None = None
        self._waiting: list[Job] = []
        self._finished: deque[Job] = deque(maxlen=_KEPT)
        self._ended = ""  # the last job's status, while the badge tells it
        self._timer: threading.Timer | None = None
        self._thread: threading.Thread | None = None

    def add(self, job: Job) -> tuple[Job, int]:
        """Queue a job: the job as queued, and how many are ahead of it.
        Raises Conflict where the queue refuses it (`refusal`)."""
        with self._lock:
            why = refusal(self._running, self._waiting, job)
            if why:
                raise Conflict(why)
            ahead = len(self._waiting) + (self._running is not None)
            queued = replace(job, id=next(self._ids))
            self._waiting.append(queued)
            if self._thread is None:
                self._thread = threading.Thread(
                    target=self._loop, name="nevrland-images", daemon=True
                )
                self._thread.start()
        self._wake.set()
        self._changed()
        return queued, ahead

    def snapshot(self) -> Snapshot:
        """The queue as it stands. Any thread."""
        with self._lock:
            running, waiting = self._running, tuple(self._waiting)
            return Snapshot(
                running, waiting, tuple(self._finished), badge(running, waiting, self._ended)
            )

    def close(self) -> None:
        """Start no further job and wait for no turn. Does not block: a job
        at work is left to end, or to die with the process."""
        self._closed.set()
        self._wake.set()
        with self._lock:
            if self._timer is not None:
                self._timer.cancel()

    # ---------- the thread ----------

    def _loop(self) -> None:
        while True:
            self._wake.clear()  # before the checks, so no wake-up is lost
            if self._closed.is_set():
                return
            with self._lock:
                job = next_job(self._running, self._waiting)
            if job is None:
                self._wake.wait()
            else:
                self._run(job)

    def _run(self, job: Job) -> None:
        """One job from its turn to its end: `done`, or `failed` with the
        sentence of whatever ended it."""
        status, error = "done", ""
        try:
            with self._turn() as held:
                if not held:
                    return  # closed while waiting
                with self._lock:
                    self._waiting.pop(0)
                    self._running = replace(job, status="running", stage="")
                self._changed()
                job.work(self._report)
        except BaseException as e:  # whatever it is, the job ends and the queue goes on
            status, error = "failed", str(e)
        self._finish(status, error)

    @contextlib.contextmanager
    def _turn(self) -> Iterator[bool]:
        """The lock file held, waited for while another process holds it;
        False where the queue closed first. Raises Unavailable where the
        file cannot be used."""
        file = None
        try:
            while not self._closed.is_set():
                try:
                    file = _try_lock(self._lock_path)
                except OSError as e:
                    raise Unavailable(f"Not painted — the queue's lock file failed: {e}") from e
                if file is not None:
                    break
                self._stall()
                self._closed.wait(_RETRY)
            yield file is not None and not self._closed.is_set()
        finally:
            if file is not None:
                _unlock(file)

    def _stall(self) -> None:
        """The head job told it waits for another process, once."""
        with self._lock:
            if self._waiting[0].stage == _WAITING_ELSEWHERE:
                return
            self._waiting[0] = replace(self._waiting[0], stage=_WAITING_ELSEWHERE)
        self._changed()

    def _report(self, **changes: Any) -> None:
        with self._lock:
            assert self._running is not None
            self._running = replace(self._running, **changes)
        self._changed()

    def _finish(self, status: str, error: str) -> None:
        with self._lock:
            # one that never got its turn (the lock file failed) is still waiting
            job = self._running or self._waiting.pop(0)
            self._running = None
            ended = replace(job, status=status, stage="", error=error)
            self._finished.appendleft(ended)
            self._ended = status
            if self._timer is not None:
                self._timer.cancel()
            self._timer = threading.Timer(_ANNOUNCED[status], self._expire, (ended.id,))
            self._timer.daemon = True
            self._timer.start()
        self._changed()

    def _expire(self, job_id: int) -> None:
        with self._lock:
            if self._finished[0].id != job_id:
                return  # a later job's end is being told
            self._ended = ""
        self._changed()

    def _changed(self) -> None:
        if not self._closed.is_set():
            with contextlib.suppress(Exception):  # a repaint never stops the queue
                self._on_change()


# ---------- the rules ----------


def next_job(running: Job | None, waiting: Sequence[Job]) -> Job | None:
    """The job to run now: the first waiting, where none is running."""
    return waiting[0] if running is None and waiting else None


def refusal(running: Job | None, waiting: Sequence[Job], new: Job) -> str:
    """Why `new` is not queued, "" where it is: a scene job like one running
    or waiting for the same story's same messages, or an edit or a
    regeneration of the image being painted."""
    if new.source == "scene" and any(
        job.source == "scene" and (job.story_id, job.digest) == (new.story_id, new.digest)
        for job in (*((running,) if running else ()), *waiting)
    ):
        return _UNCHANGED_SCENE
    if (
        new.source in ("edit", "regenerate")
        and running is not None
        and running.image_id == new.image_id
    ):
        return _IMAGE_BUSY
    return ""


def badge(running: Job | None, waiting: Sequence[Job], ended: str) -> str:
    """The queue in a word or two: `painting`, `+N` for the jobs waiting
    beside it, `waiting` for another process's turn; else how the last job
    ended (`ended`, its status, "" once that is old news)."""
    if running is None and waiting:
        if waiting[0].stage == _WAITING_ELSEWHERE:
            return "waiting"
        waiting = waiting[1:]  # the head is about to run
    elif running is None:
        return {"done": "image ready", "failed": "image failed"}.get(ended, "")
    return f"painting +{len(waiting)}" if waiting else "painting"


# ---------- the lock file ----------


def _try_lock(path: Path) -> BinaryIO | None:
    """`path` opened and locked for this process alone; None where another
    holds it. Raises OSError where it cannot be used at all."""
    path.parent.mkdir(parents=True, exist_ok=True)
    file = path.open("ab")
    try:
        if sys.platform == "win32":
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, PermissionError):
        file.close()
        return None
    except OSError:
        file.close()
        raise
    return file


def _unlock(file: BinaryIO) -> None:
    with file:  # closing frees it; Windows says when only if asked
        if sys.platform == "win32":
            msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)
