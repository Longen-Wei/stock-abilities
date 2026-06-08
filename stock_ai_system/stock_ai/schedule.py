from pathlib import Path
from xml.sax.saxutils import escape


def render_launch_agent_plist(
    label: str,
    root: Path,
    hour: int,
    minute: int,
) -> str:
    """Generate a macOS LaunchAgent plist for the daily stock AI run.

    The plist schedules a weekday (Mon–Fri) execution of
    ``{root}/scripts/run_daily.sh`` via ``StartCalendarInterval``.
    """
    escaped_label = escape(label)
    escaped_root = escape(str(root))

    intervals = ""
    for weekday in range(1, 6):
        intervals += f"""\t\t<dict>
            <key>Weekday</key>
            <integer>{weekday}</integer>
            <key>Hour</key>
            <integer>{hour}</integer>
            <key>Minute</key>
            <integer>{minute}</integer>
        </dict>
"""

    plist = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{escaped_label}</string>
    <key>ProgramArguments</key>
    <array>
        <string>{escaped_root}/scripts/run_daily.sh</string>
    </array>
    <key>StartCalendarInterval</key>
    <array>
{intervals}    </array>
    <key>StandardOutPath</key>
    <string>{escaped_root}/reports/launchd.out.log</string>
    <key>StandardErrorPath</key>
    <string>{escaped_root}/reports/launchd.err.log</string>
</dict>
</plist>"""
    return plist
