from pathlib import Path

from stock_ai.cli import main
from stock_ai.schedule import render_launch_agent_plist


class TestRenderLaunchAgentPlist:
    def test_contains_label(self):
        plist = render_launch_agent_plist(
            label="com.codex.stock-ai.daily",
            root=Path("/tmp/stock_ai_system"),
            hour=15,
            minute=35,
        )
        assert "com.codex.stock-ai.daily" in plist

    def test_contains_run_daily_script(self):
        plist = render_launch_agent_plist(
            label="com.codex.stock-ai.daily",
            root=Path("/tmp/stock_ai_system"),
            hour=15,
            minute=35,
        )
        assert "/tmp/stock_ai_system/scripts/run_daily.sh" in plist

    def test_contains_hour_integer(self):
        plist = render_launch_agent_plist(
            label="com.codex.stock-ai.daily",
            root=Path("/tmp/stock_ai_system"),
            hour=15,
            minute=35,
        )
        assert "<integer>15</integer>" in plist

    def test_contains_minute_integer(self):
        plist = render_launch_agent_plist(
            label="com.codex.stock-ai.daily",
            root=Path("/tmp/stock_ai_system"),
            hour=15,
            minute=35,
        )
        assert "<integer>35</integer>" in plist

    def test_weekday_appears_five_times(self):
        plist = render_launch_agent_plist(
            label="com.codex.stock-ai.daily",
            root=Path("/tmp/stock_ai_system"),
            hour=15,
            minute=35,
        )
        assert plist.count("<key>Weekday</key>") == 5

    def test_contains_log_paths(self):
        plist = render_launch_agent_plist(
            label="com.codex.stock-ai.daily",
            root=Path("/tmp/stock_ai_system"),
            hour=15,
            minute=35,
        )
        assert "/tmp/stock_ai_system/reports/launchd.out.log" in plist
        assert "/tmp/stock_ai_system/reports/launchd.err.log" in plist

    def test_escapes_xml_special_chars(self):
        plist = render_launch_agent_plist(
            label="com.foo<&>.bar",
            root=Path("/tmp/stock_ai_system"),
            hour=15,
            minute=35,
        )
        assert "com.foo&lt;&amp;&gt;.bar" in plist
        assert "com.foo<&>.bar" not in plist


def test_install_schedule_writes_output_file(tmp_path, capsys):
    output = tmp_path / "com.codex.stock-ai.daily.plist"

    exit_code = main(
        [
            "install-schedule",
            "--root",
            "/tmp/stock_ai_system",
            "--output",
            str(output),
        ]
    )

    assert exit_code == 0
    assert output.exists()
    assert "/tmp/stock_ai_system/scripts/run_daily.sh" in output.read_text(
        encoding="utf-8"
    )
    captured = capsys.readouterr()
    assert "launchctl load" in captured.out
