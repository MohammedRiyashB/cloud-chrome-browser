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
    print(f"JavaScript syntax check passed: {checked} scripts across {len(FILES)} deployed pages")


if __name__ == "__main__":
    main()
