import json
import tempfile
from pathlib import Path

import pytest

from q25ctl.state import ProvisionState, DEFAULT_STAGES
from q25ctl.types import (
    STAGE_STATUS_PENDING,
    STAGE_STATUS_COMPLETE,
    STAGE_STATUS_FAILED,
    mask_serial,
    EXIT_SUCCESS,
    EXIT_OPERATIONAL_FAILURE,
    EXIT_USAGE_ERROR,
    EXIT_SAFETY_GATE_REFUSED,
    EXIT_INTERNAL_ERROR,
)


class TestProvisionState:
    def test_missing_file_creates_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            assert not path.exists()
            state = ProvisionState.load(path)
            assert state.data["schemaVersion"] == 1
            assert state.data["stages"] == DEFAULT_STAGES
            assert path.exists()

    def test_save_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            state = ProvisionState.load(path)
            state.set_device_info(serial="abc123", model="Q25")
            state.set_stage("doctor", STAGE_STATUS_COMPLETE)

            state2 = ProvisionState.load(path)
            assert state2.data["device"]["serial"] == "abc123"
            assert state2.data["device"]["model"] == "Q25"
            assert state2.data["stages"]["doctor"] == STAGE_STATUS_COMPLETE

    def test_invalid_stage_status_raises(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            state = ProvisionState.load(path)
            with pytest.raises(ValueError, match="Invalid stage status"):
                state.set_stage("doctor", "bogus_status")

    def test_unknown_stage_raises(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            state = ProvisionState.load(path)
            with pytest.raises(ValueError, match="Unknown stage"):
                state.set_stage("nonexistent_stage", STAGE_STATUS_COMPLETE)

    def test_next_action_returns_pending_stage(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            state = ProvisionState.load(path)
            assert state.next_action() == "doctor"
            state.set_stage("doctor", STAGE_STATUS_COMPLETE)
            assert state.next_action() == "baseline_before_ota"

    def test_next_action_requires_user_action(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            state = ProvisionState.load(path)
            state.set_stage("doctor", STAGE_STATUS_COMPLETE)
            state.set_stage("baseline_before_ota", STAGE_STATUS_COMPLETE)
            state.set_stage("ota_prepare", STAGE_STATUS_COMPLETE)
            state.set_stage("ota_verify", STAGE_STATUS_COMPLETE)
            state.set_stage("factory_reset_after_ota", STAGE_STATUS_COMPLETE)
            state.set_stage("bootloader_unlock", "requires_user_action")
            result = state.next_action()
            assert "waiting for user action" in result

    def test_next_action_all_complete(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            state = ProvisionState.load(path)
            for stage in DEFAULT_STAGES:
                state.set_stage(stage, STAGE_STATUS_COMPLETE)
            assert state.next_action() == "all stages complete"

    def test_set_host_info(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            state = ProvisionState.load(path)
            state.set_host_info("linux", False, "/usr/bin/adb", "/usr/bin/fastboot")
            assert state.data["host"]["os"] == "linux"
            assert state.data["host"]["isWsl"] is False
            assert state.data["host"]["adbPath"] == "/usr/bin/adb"

    def test_set_artifact(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            state = ProvisionState.load(path)
            state.set_artifact("baselineBeforeOta", "/path/to/backup")
            assert state.data["artifacts"]["baselineBeforeOta"] == "/path/to/backup"

    def test_set_artifact_unknown_key(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            state = ProvisionState.load(path)
            with pytest.raises(ValueError, match="Unknown artifact key"):
                state.set_artifact("bogus", "value")

    def test_load_preserves_forward_compat(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "state.json"
            data = {
                "schemaVersion": 1,
                "stages": {"doctor": "complete"},
                "extraField": "should survive",
            }
            path.write_text(json.dumps(data), encoding="utf-8")
            state = ProvisionState.load(path)
            assert state.data["stages"]["doctor"] == "complete"
            assert state.data.get("extraField") == "should survive"

    def test_mask_serial_long(self):
        assert mask_serial("ABCDEF123456") == "ABCD****56"

    def test_mask_serial_short(self):
        assert mask_serial("AB1234") == "AB****"

    def test_mask_serial_none(self):
        assert mask_serial(None) is None

    def test_exit_code_values(self):
        assert EXIT_SUCCESS == 0
        assert EXIT_OPERATIONAL_FAILURE == 1
        assert EXIT_USAGE_ERROR == 2
        assert EXIT_SAFETY_GATE_REFUSED == 3
        assert EXIT_INTERNAL_ERROR == 4
