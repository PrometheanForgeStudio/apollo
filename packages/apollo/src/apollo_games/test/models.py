"""The test runner's configuration and what it records."""

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from hephaestus.lib.paths import get_path


@dataclass
class TestConfig:
    godot_project_dir: Path = field(default_factory=lambda: get_path("godot_game"))
    unreal_project_dir: Path = field(default_factory=lambda: get_path("unreal_game"))
    output_dir: Path = field(default_factory=lambda: get_path("builds") / "test_results")

    godot_executable: str = "godot"
    python_test_dir: Path = field(default_factory=lambda: get_path("manifests").parent / "tests")

    # Test discovery
    test_dirs: List[Path] = field(default_factory=lambda: [
        get_path("godot_game") / "tests",
        get_path("godot_prototypes"),
    ])

    # Performance thresholds
    max_frame_ms: float = 16.67
    max_memory_mb: int = 12288
    max_load_time_s: float = 10.0

    def __post_init__(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "unit").mkdir(exist_ok=True)
        (self.output_dir / "integration").mkdir(exist_ok=True)
        (self.output_dir / "performance").mkdir(exist_ok=True)
        (self.output_dir / "playtest").mkdir(exist_ok=True)
        (self.output_dir / "crash_dumps").mkdir(exist_ok=True)
        (self.output_dir / "reports").mkdir(exist_ok=True)


class TestType(Enum):
    UNIT = "unit"
    INTEGRATION = "integration"
    GAMEPLAY = "gameplay"
    PERFORMANCE = "performance"
    SMOKE = "smoke"
    REGRESSION = "regression"
    PLAYTEST = "playtest"
    STRESS = "stress"


class TestStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"
    TIMEOUT = "timeout"


@dataclass
class TestCase:
    id: str
    name: str
    test_type: TestType
    file_path: str
    function_name: str = ""
    tags: List[str] = field(default_factory=list)
    timeout_seconds: float = 60.0
    requires_gpu: bool = False
    requires_network: bool = False
    skip_ci: bool = False


@dataclass
class TestResult:
    test_case: TestCase
    status: TestStatus = TestStatus.PENDING
    duration_ms: float = 0.0
    output: str = ""
    error: str = ""
    assertions: int = 0
    failed_assertions: List[Dict[str, Any]] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    started_at: str = ""
    completed_at: str = ""


@dataclass
class PerformanceBenchmark:
    id: str
    name: str
    scene: str
    duration_seconds: float = 30.0

    # Results
    avg_frame_ms: float = 0.0
    min_frame_ms: float = 0.0
    max_frame_ms: float = 0.0
    p50_frame_ms: float = 0.0
    p95_frame_ms: float = 0.0
    p99_frame_ms: float = 0.0

    avg_fps: float = 0.0
    min_fps: float = 0.0

    memory_mb: float = 0.0
    vram_mb: float = 0.0
    draw_calls: int = 0
    triangles: int = 0

    load_time_ms: float = 0.0

    passed: bool = True
    violations: List[str] = field(default_factory=list)


@dataclass
class PlaytestSession:
    id: str
    name: str
    level: str
    player_count: int = 1
    duration_seconds: float = 300.0

    # Metrics
    completion_rate: float = 0.0
    avg_completion_time: float = 0.0
    avg_deaths: float = 0.0
    quit_rate: float = 0.0

    # Heatmaps
    death_heatmap: Dict[str, int] = field(default_factory=dict)
    visit_heatmap: Dict[str, int] = field(default_factory=dict)
    progression_funnel: List[Dict[str, Any]] = field(default_factory=list)

    # Feedback
    fun_rating: float = 0.0
    difficulty_rating: float = 0.0
    clarity_rating: float = 0.0


@dataclass
class TestJob:
    id: str
    type: str  # "discover", "run_unit", "run_integration", "run_gameplay", "benchmark", "playtest", "stress", "report"
    name: str = ""
    test_cases: List[TestCase] = field(default_factory=list)
    benchmark: Optional[PerformanceBenchmark] = None
    playtest: Optional[PlaytestSession] = None
    config_overrides: Dict[str, Any] = field(default_factory=dict)
    status: str = "pending"
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None
    results: List[TestResult] = field(default_factory=list)
    timings: Dict[str, float] = field(default_factory=dict)
    summary: Dict[str, Any] = field(default_factory=dict)


SUITE_JOB_TYPES = ("run_unit", "unit", "run_integration", "integration", "run_gameplay", "gameplay")
