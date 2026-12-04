import pytest
from omegaconf import OmegaConf

from ale_amend.paths import CONF_DIR

# Flag sets as recorded in the frozen launchers / run receipts. The recorded runs ran the CL4
# time checks at 75% and 90% of the wall clock (ALE_CL4_EVERY_S=0); the arms now check every
# 15 minutes, and +ablate=CL4_recorded restores the recorded flag set.
RECORDED_FULL = {"ALE_P2": "1", "ALE_P3_STRAP": "1", "ALE_P4": "1", "ALE_P5_VM_PREP": "0", "ALE_P5B": "1", "ALE_P6": "0",
        "ALE_P7": "1", "ALE_P8": "1", "ALE_P9": "1", "ALE_P10": "1", "ALE_P11": "1", "ALE_P12": "1", "ALE_P13": "0",
        "ALE_CL1": "1", "ALE_CL1B": "1", "ALE_CL3": "1", "ALE_CL4": "1", "ALE_CL4B": "1", "ALE_CL3B": "1",
        "ALE_CL_WALL_S": "7200", "ALE_CL4_EVERY_S": "0"}
FULL = {**RECORDED_FULL, "ALE_CL4_EVERY_S": "900"}
P_ONLY = {k: v for k, v in FULL.items() if not k.startswith("ALE_CL") and k != "ALE_P13"}
NEWARM = {**FULL, "ALE_P15": "1", "ALE_P19": "1", "ALE_P20": "1", "ALE_CL7": "1"}


def env(cfg):
    return {k: str(v) for k, v in OmegaConf.to_container(cfg.arm.env, resolve=True).items()}


@pytest.mark.parametrize("arm,expected,stack", [
    ("U", {}, "U"), ("P", P_ONLY, "P"), ("full", FULL, "full"),
    ("full_p4b", {**FULL, "ALE_P4B": "1"}, "full_p4b"), ("newarm", NEWARM, "newarm"),
])
def test_arm_matches_recorded_flags(cfg_for, arm, expected, stack):
    cfg = cfg_for(f"arm={arm}")
    assert env(cfg) == expected
    assert cfg.arm.stack == stack


@pytest.mark.parametrize("arm,expected", [
    ("full", RECORDED_FULL), ("newarm", {**NEWARM, "ALE_CL4_EVERY_S": "0"}),
])
def test_cl4_recorded_restores_recorded_flags(cfg_for, arm, expected):
    assert env(cfg_for(f"arm={arm}", "+ablate=CL4_recorded")) == expected


@pytest.mark.parametrize("arm", sorted(p.stem for p in (CONF_DIR / "arm").glob("*.yaml")))
@pytest.mark.parametrize("model", sorted(p.stem for p in (CONF_DIR / "model").glob("*.yaml")))
def test_every_arm_and_model_compose(cfg_for, arm, model):
    cfg = cfg_for(f"arm={arm}", f"model={model}")
    assert cfg.arm.name and cfg.model.name == model


@pytest.mark.parametrize("ablation", sorted(p.stem for p in (CONF_DIR / "ablate").glob("*.yaml")))
def test_ablation_only_turns_flags_off(cfg_for, ablation):
    cfg = cfg_for(f"+ablate={ablation}")
    changed = {k: v for k, v in env(cfg).items() if FULL.get(k) != v}
    assert all(v == "0" for v in changed.values())
    assert (ablation == "none") == (not changed)
    assert cfg.arm.stack == "full"


@pytest.mark.parametrize("exp", sorted(p.stem for p in (CONF_DIR / "experiment").glob("*.yaml")))
def test_experiments_compose(cfg_for, exp):
    cfg = cfg_for(f"+experiment={exp}")
    assert cfg.study == exp


def test_terra_sets_its_adapter_flag_in_both_arms(cfg_for):
    cfg = cfg_for("model=gpt61_terra")
    assert cfg.model.adapters == ["RESP", "RESP2"]
    assert dict(cfg.model.env) == {"ALE_G61_RESPONSES": "1"}
