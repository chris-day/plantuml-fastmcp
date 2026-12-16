# Installation

Install CPython 3.14.4 with venv support, ksh, a headless Java runtime, Graphviz, fontconfig, DejaVu fonts, and CA certificates. Do not replace the system Python.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -c constraints.txt -e '.[test,docs]'
.venv/bin/python -m pip check
scripts/install-jar.ksh local/plantuml-mit-1.2026.10.jar local/plantuml.jar
cp config.example.toml config.toml
```

The JAR is the MIT build of PlantUML 1.2026.10, release commit `a00edda`, SHA-256 `30a66b81a16127fd3ec560992f31964fe9ae3f1233c614ef4558a4558a21489e`. The [upstream release](https://github.com/plantuml/plantuml/releases/tag/v1.2026.10) lists this artifact. For production, install the verified copy read-only at `/opt/plantuml/plantuml.jar`.
