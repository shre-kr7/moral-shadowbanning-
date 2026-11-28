import shutil
from pathlib import Path

import pytest

from msb.utils import Config, resolve


@pytest.fixture
def mock_cfg(tmp_path: Path) -> Config:
    cfg = Config.load(resolve("configs/mock_demo.yaml"))
    cfg["output_dir"] = str(tmp_path)
    cfg["run_name"] = "test_run"
    cfg["concurrency"] = 4
    yield cfg
    shutil.rmtree(tmp_path, ignore_errors=True)
