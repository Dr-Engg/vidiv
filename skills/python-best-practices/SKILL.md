---
name: python-best-practices
description: Pythonic code with modern type hints, dataclasses, async patterns, packaging, and testing
---

# Python Best Practices

## Type Hints (3.12+)

```python
# Built-in generics — no typing.List / typing.Dict needed since 3.9
def word_lengths(words: list[str]) -> dict[str, int]:
    return {w: len(w) for w in words}

# Union with | (3.10+)
def find_user(user_id: int) -> User | None: ...

# Generic type alias / generic function syntax (3.12+)
type Vector[T] = list[T]

def first[T](items: list[T]) -> T:
    return items[0]

from typing import TypedDict

class UserResponse(TypedDict):
    id: int
    name: str
    email: str
    active: bool
```

Type every public function signature and run `mypy --strict` or `pyright` in CI —
type hints that aren't checked anywhere rot within a few PRs. Reserve `# type: ignore`
for genuine type-checker limitations, with a comment saying which one.

## Dataclasses vs. Pydantic

These solve different problems, and picking the wrong one shows up as either
unnecessary validation overhead or missing validation at a trust boundary.

```python
from dataclasses import dataclass, field

@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float

    def distance_to(self, other: "Point") -> float:
        return ((self.x - other.x) ** 2 + (self.y - other.y) ** 2) ** 0.5

@dataclass
class Config:
    host: str = "localhost"
    port: int = 8080
    tags: list[str] = field(default_factory=list)  # mutable defaults need a factory
```

`frozen=True` makes instances immutable and hashable (safe as dict keys / set
members). `slots=True` drops the per-instance `__dict__`, cutting memory and
attribute-access overhead — worth it for value objects created in bulk.

```python
from pydantic import BaseModel, Field, field_validator

class CreateUserRequest(BaseModel):
    model_config = {"strict": True}  # reject silent type coercion (e.g. "18" -> 18)

    email: str = Field(max_length=255)
    name: str = Field(min_length=1, max_length=100)
    age: int = Field(ge=13, le=150)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        if "@" not in v:
            raise ValueError("invalid email format")
        return v.lower()
```

Rule of thumb: dataclasses for values that originate *inside* your program (already
trusted); Pydantic at the boundary — HTTP bodies, config files, anything that
entered the process as untrusted bytes and needs parsing plus validation in one step.

## Async Patterns

```python
import asyncio
import httpx

async def fetch_user(client: httpx.AsyncClient, user_id: int) -> User:
    resp = await client.get(f"/users/{user_id}")
    resp.raise_for_status()
    return User(**resp.json())

async def fetch_all_users(user_ids: list[int]) -> list[User]:
    async with httpx.AsyncClient(base_url="https://api.example.com") as client:
        return await asyncio.gather(*(fetch_user(client, uid) for uid in user_ids))

async def bounded_fetch(items: list[str], max_concurrent: int = 10) -> list[str]:
    sem = asyncio.Semaphore(max_concurrent)

    async def worker(item: str) -> str:
        async with sem:  # only max_concurrent workers hold the semaphore at once
            return await process_item(item)

    return await asyncio.gather(*(worker(i) for i in items))
```

`asyncio.gather` runs all coroutines concurrently on one thread's event loop —
concurrency here comes from overlapping I/O wait time, not parallel CPU work, so it
only helps when the workload is I/O-bound. `asyncio.Semaphore` caps how many are
*in flight* at once (`O(max_concurrent)` outstanding requests instead of `O(N)`),
which matters when the unbounded version would open more sockets than the remote
service, or your own process, can handle. Never call blocking I/O (`requests.get`,
`time.sleep`, sync file I/O) directly inside an `async def` — it blocks the entire
event loop, stalling every other coroutine; wrap it in `asyncio.to_thread` if you
can't avoid it.

## Project Structure

```
my-project/
  src/my_project/
    __init__.py
    main.py
    models.py
    services/
      user_service.py
    api/
      routes.py
  tests/
    conftest.py
    test_models.py
  pyproject.toml
```

The `src/` layout forces tests and tooling to import the *installed* package rather
than accidentally picking up files from the current working directory — it catches
missing-`__init__.py` or packaging errors that a flat layout hides.

## pyproject.toml

```toml
[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[project]
name = "my-project"
version = "1.0.0"
requires-python = ">=3.12"
dependencies = [
    "httpx>=0.27",
    "pydantic>=2.0",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-cov", "pytest-asyncio", "mypy", "ruff"]

[project.scripts]
my-project = "my_project.main:cli"

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "N", "UP", "B", "SIM", "RUF"]

[tool.mypy]
strict = true

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

Ruff replaces flake8 + isort + black + pyupgrade with one Rust binary — same rule
set, an order of magnitude faster, one config section instead of four.

## Virtual Environments

```bash
uv venv
uv pip install -e ".[dev]"
# or:
python -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
```

Never install project dependencies into the system interpreter. Commit a lockfile
(`uv.lock`, or a pinned `requirements.txt`) so "it works on my machine" resolves to
a specific, reproducible dependency graph, not whatever the resolver picks today.

## Testing with pytest

```python
import pytest
from unittest.mock import AsyncMock
import httpx

@pytest.fixture
def user_service(db_session):
    return UserService(session=db_session)

async def test_create_user_hashes_password(user_service):
    user = await user_service.create(email="test@example.com", password="secret")
    assert user.email == "test@example.com"
    assert user.password_hash != "secret"

async def test_create_user_rejects_duplicate_email(user_service):
    await user_service.create(email="test@example.com", password="secret")
    with pytest.raises(DuplicateEmailError):
        await user_service.create(email="test@example.com", password="other")

@pytest.fixture
def mock_http_client():
    client = AsyncMock(spec=httpx.AsyncClient)
    client.get.return_value = httpx.Response(200, json={"id": 1, "name": "Alice"})
    return client

async def test_fetch_user_parses_response(mock_http_client):
    user = await fetch_user(mock_http_client, user_id=1)
    assert user.name == "Alice"
    mock_http_client.get.assert_called_once_with("/users/1")
```

With `asyncio_mode = "auto"`, plain `async def test_*` functions run without a
`@pytest.mark.asyncio` decorator on every one. `AsyncMock(spec=...)` restricts the
mock's attributes to the real class's, so a typo'd method name fails the test
instead of silently returning a fresh `MagicMock`. Use `conftest.py` for fixtures
shared across test modules, `@pytest.mark.parametrize` instead of hand-rolled loops
for input/output tables, and the built-in `tmp_path` fixture for anything that
touches the filesystem.

## Pythonic Idioms

```python
first, *rest = items                       # unpacking
squares = [x**2 for x in nums if x > 0]     # comprehension over map/filter + lambda
lookup = {u.id: u for u in users}

with open(path) as f:                       # guarantees close() even on exception
    data = f.read()

if (match := pattern.search(text)) is not None:   # walrus: assign and test in one expression
    process(match.group(1))

match command:                              # structural pattern matching (3.10+)
    case {"action": "move", "direction": d}:
        move(d)
    case {"action": "quit"}:
        sys.exit(0)
    case _:
        raise ValueError(f"unknown command: {command}")
```

## Error Handling

```python
class AppError(Exception):
    def __init__(self, message: str, code: str):
        super().__init__(message)
        self.code = code

class NotFoundError(AppError):
    def __init__(self, resource: str, id: str):
        super().__init__(f"{resource} {id} not found", "NOT_FOUND")

try:
    user = await get_user(user_id)
except NotFoundError:
    return {"error": "User not found"}, 404
except DatabaseError:
    logger.exception("database error fetching user")  # captures the traceback
    return {"error": "Internal error"}, 500
```

Never use a bare `except:` — it catches `KeyboardInterrupt` and `SystemExit` along
with real bugs, masking both. Catch the narrowest exception type that's actually
recoverable at that call site, and build a small exception hierarchy (`AppError` at
the root) so a generic handler further up the stack can still catch anything your
domain code raises without resorting to bare `except Exception`.
