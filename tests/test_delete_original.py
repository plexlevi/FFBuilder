from app.gui_qt.main_window_mixins.run_flow import RunFlowMixin


def test_valid_original_delete_paths_requires_safe_output(tmp_path):
    source = tmp_path / "source.mp4"
    output = tmp_path / "output.mp4"
    source.write_bytes(b"src")
    output.write_bytes(b"out")
    validated = RunFlowMixin._valid_original_delete_paths(str(source), str(output))
    assert validated is not None
    assert validated[0] == str(source)
    assert validated[1] == str(output)

    assert RunFlowMixin._valid_original_delete_paths(str(source), str(source)) is None
    assert RunFlowMixin._valid_original_delete_paths(str(source), str(tmp_path / "missing.mp4")) is None
    empty = tmp_path / "empty.mp4"
    empty.write_bytes(b"")
    assert RunFlowMixin._valid_original_delete_paths(str(source), str(empty)) is None
    assert RunFlowMixin._valid_original_delete_paths(str(tmp_path / "missing_in.mp4"), str(output)) is None
