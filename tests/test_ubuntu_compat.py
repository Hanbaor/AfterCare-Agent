import platform
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from aftercare import cli
from aftercare.config import ROOT


def test_cli_allows_standard_linux(monkeypatch):
    called = []
    monkeypatch.setattr(sys, "argv", ["aftercare", "bootstrap"])
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(platform, "release", lambda: "6.8.0-generic")
    monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
    monkeypatch.setattr(cli, "run", lambda *args: called.append(args))
    cli.main()
    assert called == [("bash", "scripts/bootstrap.sh")]


def test_cli_preserves_wsl2_linux(monkeypatch):
    called = []
    monkeypatch.setattr(sys, "argv", ["aftercare", "bootstrap"])
    monkeypatch.setattr(platform, "system", lambda: "Linux")
    monkeypatch.setattr(platform, "release", lambda: "5.15.167.4-microsoft-standard-WSL2")
    monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu")
    monkeypatch.setattr(cli, "run", lambda *args: called.append(args))
    cli.main()
    assert called == [("bash", "scripts/bootstrap.sh")]


@pytest.mark.parametrize("system_name", ["Windows", "Darwin"])
def test_cli_rejects_non_linux(monkeypatch, capsys, system_name):
    monkeypatch.setattr(sys, "argv", ["aftercare", "bootstrap"])
    monkeypatch.setattr(platform, "system", lambda: system_name)
    monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2
    assert "Linux" in capsys.readouterr().err


def test_browser_demo_fontconfig_is_conditional_and_valid_xml(tmp_path):
    script = (ROOT / "scripts/run-browser-demo.sh").read_text()
    assert "if [[ -d /mnt/c/Windows/Fonts ]]; then" in script
    # Execute only the fontconfig setup section in an isolated temp workspace.
    setup_block = script.split("export QA_ORDER", 1)[0]
    custom_fonts = tmp_path / "custom-fonts"
    custom_fonts.mkdir()
    workdir = tmp_path / "repo"
    (workdir / "scripts").mkdir(parents=True)
    runner = workdir / "scripts/setup-only.sh"
    runner.write_text(setup_block + '\nprintf "%s\\n" "$FONTCONFIG_FILE"\n')
    res = subprocess.run(
        ["bash", str(runner)],
        check=True,
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "AFTERCARE_FONT_DIR": str(custom_fonts)},
    )
    conf_path = workdir / ".runtime/fontconfig/fonts.conf"
    assert res.stdout.strip() == str(conf_path)
    tree = ET.fromstring(conf_path.read_text())
    assert tree.tag == "fontconfig"
    dirs = [el.text for el in tree.findall("dir")]
    assert str(custom_fonts) in dirs
    if not Path("/mnt/c/Windows/Fonts").is_dir():
        assert "/mnt/c/Windows/Fonts" not in dirs


def test_film_script_keeps_windows_font_and_adds_linux_cjk_fallback():
    text = (ROOT / "apps/web/tests/film.mjs").read_text()
    assert "'Microsoft YaHei'" in text
    assert "'Noto Sans CJK SC'" in text
