from pathlib import Path

from setuptools import find_packages, setup

version = {}
exec(
    (Path(__file__).parent / "slsm" / "version.py").read_text(encoding="utf-8"),
    version,
)

setup(
    name="slsm",
    version=version["__version__"],
    packages=find_packages(include=["slsm", "slsm.*"]),
    include_package_data=True,
    install_requires=[
        "Flask>=3.0.0",
        "Flask-Cors>=4.0.0",
    ],
    entry_points={
        "console_scripts": [
            "slsm-server=slsm.server:main",
        ],
    },
)
