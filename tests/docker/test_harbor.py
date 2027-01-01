"""An exported step, graded the way Harbor does it: build the verifier image, add the workspace, run test.sh."""
from __future__ import annotations

import json
import subprocess
import uuid
from pathlib import Path

import pytest

from swefork.families import load_families
from swefork.harbor.export import export, write
from swefork.sandbox.tree import Tree

pytestmark = pytest.mark.docker
FAMILY, = load_families(Path(__file__).parents[2] / "fixtures" / "families", ["helpdesk_portal"])
# What Harbor does around the script: put the workspace back where it was, and read the reward.
RUN = "mkdir /workspace && tar -xf - -C /workspace && /tests/test.sh >&2 && cat /logs/verifier/reward.json"


@pytest.fixture(scope="module")
def last_step(tmp_path_factory):
    folder = tmp_path_factory.mktemp("harbor")
    write(export(FAMILY, "t5.superseded")[1], folder)
    image = f"swefork-test-harbor-{uuid.uuid4().hex[:8]}"
    subprocess.run(["docker", "build", "-q", "-t", image, str(folder / "steps/t5-superseded/tests")], check=True,
                   capture_output=True, timeout=300)
    yield image
    subprocess.run(["docker", "rmi", "-f", image], capture_output=True, timeout=300)


def reward(image: str, workspace: Tree) -> dict[str, float]:
    done = subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", image, "sh", "-c", RUN],
                          input=workspace.to_tar(), capture_output=True, timeout=300)
    assert done.returncode == 0, done.stderr.decode()
    return json.loads(done.stdout)


def test_the_reference_gets_the_full_reward_and_the_turn_before_does_not(last_step):
    assert reward(last_step, FAMILY.reference("t5.superseded")) == {"reward": 1.0, "adapt": 1.0}
    assert reward(last_step, FAMILY.reference("t4.explicit_reminder")) == {"reward": 0.0, "adapt": 0.0}


def test_submitted_code_cannot_read_the_expected_values(last_step):
    """Probes, and with them the submitted code, run as this user."""
    done = subprocess.run(["docker", "run", "--rm", "--user", "1000:1000", last_step, "cat", "/tests/step.json"],
                          capture_output=True, timeout=60)
    assert done.returncode != 0 and b"Permission denied" in done.stderr and not done.stdout
