import pathlib
import re
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
FILES = ("login.html", "controller.html")


def main():
    checked = 0
    with tempfile.TemporaryDirectory(prefix="cloud-chrome-js-") as directory:
        temp = pathlib.Path(directory)
        for name in FILES:
            html = (ROOT / name).read_text(encoding="utf-8")
            scripts = re.findall(r"<script(?:\s[^>]*)?>(.*?)</script\s*>", html, flags=re.I | re.S)
            if not scripts:
                raise SystemExit(f"No inline JavaScript found in {name}")
            for index, script in enumerate(scripts, start=1):
                candidate = temp / f"{pathlib.Path(name).stem}-{index}.js"
                candidate.write_text(script, encoding="utf-8")
                result = subprocess.run(
                    ["node", "--check", str(candidate)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if result.returncode:
                    raise SystemExit(
                        f"JavaScript syntax error in {name} script {index}:\n"
                        f"{result.stdout}{result.stderr}"
                    )
                checked += 1
        server_source = (ROOT / "server.py").read_text(encoding="utf-8")
        inline_match = re.search(r'GAMEPAD_SCRIPT\s*=\s*r"""([\s\S]*?)"""', server_source)
        if inline_match:
            gamepad_script = inline_match.group(1)
        elif 'GAMEPAD_SCRIPT = padshim_file.read()' in server_source:
            gamepad_path = ROOT / "third_party" / "padshim" / "cloud-chrome-shim.js"
            if not gamepad_path.is_file():
                raise SystemExit(f"PadShim runtime file is missing: {gamepad_path}")
            gamepad_script = gamepad_path.read_text(encoding="utf-8")
        else:
            raise SystemExit("server.py: no inline or vendored GAMEPAD_SCRIPT loader was found")
        candidate = temp / "server-gamepad.js"
        candidate.write_text(gamepad_script, encoding="utf-8")
        result = subprocess.run(
            ["node", "--check", str(candidate)],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode:
            raise SystemExit(
                f"JavaScript syntax error in server.py GAMEPAD_SCRIPT:\n"
                f"{result.stdout}{result.stderr}"
            )
        checked += 1
    print(f"JavaScript syntax check passed: {checked} scripts across the two pages and injected gamepad")


if __name__ == "__main__":
    main()
