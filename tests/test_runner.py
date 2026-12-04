import pytest
from hydra.utils import instantiate

from ale_amend.runner import RunConfigError, Runner
from ale_amend.study import specs

TASK = "health_medicine/nhanes_confounder_sensitivity_analysis"


def plan_for(cfg_for, tmp_path, *overrides):
    cfg = cfg_for(f"task={TASK}", f"paths.runs={tmp_path}", *overrides)
    spec = next(specs(cfg))
    return Runner().plan(spec), spec


def test_full_flags_txt_is_the_recorded_set(cfg_for, tmp_path):
    plan, spec = plan_for(cfg_for, tmp_path)
    lines = dict(l.split("=", 1) for l in plan.files["flags.txt"].splitlines())
    caps = lines.pop("ALE_STRAP_CAPS")
    assert caps.endswith("capabilities.json") and str(spec.run_dir) in caps
    assert lines["ALE_CL_WALL_S"] == "7200" and lines["ALE_P13"] == "0" and len(lines) == 21


def test_seed_goes_per_request(cfg_for, tmp_path):
    plan, _ = plan_for(cfg_for, tmp_path, "seed=3")
    assert "seed: 3" in plan.files["agent.yaml"]
    assert "max_turns: null" in plan.files["agent.yaml"]


def test_upstream_experiment_matches_launcher(cfg_for, tmp_path):
    plan, _ = plan_for(cfg_for, tmp_path)
    exp = next(v for k, v in plan.files.items() if k.startswith("tree:exp_"))
    for line in ("concurrency: 1", "wall_time_s: 7200", "auto_resume: false", "max_attempts: 1", "cleanup_mode: keep"):
        assert line in exp
    assert plan.command[-4:] == ["-m", "ale_run", "run", plan.command[-1]]


def test_wall_mismatch_is_rejected(cfg_for, tmp_path):
    with pytest.raises(RunConfigError, match="ALE_CL_WALL_S"):
        plan_for(cfg_for, tmp_path, "wall_time_s=3600")


def test_unknown_flag_is_rejected(cfg_for, tmp_path):
    with pytest.raises(RunConfigError, match="not read by any patch"):
        plan_for(cfg_for, tmp_path, "arm=U", "+arm.env.ALE_CL1=1")


def test_adapter_needing_p3_is_skipped_on_U(cfg_for, tmp_path):
    plan, _ = plan_for(cfg_for, tmp_path, "arm=U", "model=devstral_small_2_24b")
    assert plan.overlays == [] and plan.skipped_adapters == ["P3m"]
    plan, _ = plan_for(cfg_for, tmp_path, "arm=full", "model=devstral_small_2_24b")
    assert plan.overlays == ["P3m"]


def test_qemu_tasks_are_skipped_by_docker(cfg_for, tmp_path):
    cfg = cfg_for("task=computing_math/k8s_migration_1", f"paths.runs={tmp_path}")
    assert list(specs(cfg)) == []


def test_codex_renders_bare_model_and_own_settings(cfg_for):
    cfg = cfg_for("harness=codex", "model=gpt55_api")
    text = instantiate(cfg.harness, _convert_="all").render(instantiate(cfg.model, _convert_="all"), 1)
    assert "model: gpt-5.5" in text and "reasoning_effort: xhigh" in text
    assert "thinking_level" not in text and "base_url: null" in text


def test_qemu_sandbox_adds_q1_and_its_flags(cfg_for, tmp_path):
    plan, spec = plan_for(cfg_for, tmp_path, "task=engineering/gcode", "sandbox=qemu", "arm=U_p11")
    assert plan.overlays == ["Q1"]
    flags = dict(l.split("=", 1) for l in plan.files["flags.txt"].splitlines())
    assert flags == {"ALE_P11": "1", "ALE_Q1": "1", "ALE_Q1_REFERENCE_ROOT": spec.data.root}
