from pathlib import Path

from setuptools import find_packages, setup

ROOT = Path(__file__).parent

version = {}
exec(
    (ROOT / "slsm" / "version.py").read_text(encoding="utf-8"),
    version,
)

setup(
    name="slsm",
    version=version["__version__"],
    description="Self-hosted Stremio add-on for managing local subtitles",
    long_description=(ROOT / "README_PYPI.md").read_text(encoding="utf-8"),
    long_description_content_type="text/markdown",
    author="Dennis Rosa",
    url="https://github.com/dennisrosa/stremio-local-subtitles-manager",
    project_urls={
        "Homepage": "https://github.com/dennisrosa/stremio-local-subtitles-manager",
        "Repository": "https://github.com/dennisrosa/stremio-local-subtitles-manager",
        "Issues": "https://github.com/dennisrosa/stremio-local-subtitles-manager/issues",
    },
    license="MIT",
    license_files=["LICENSE"],
    keywords="stremio, subtitles, addon, flask, local",
    python_requires=">=3.9",
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Environment :: Web Environment",
        "Framework :: Flask",
        "Intended Audience :: End Users/Desktop",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3 :: Only",
        "Topic :: Internet :: WWW/HTTP :: HTTP Servers",
        "Topic :: Multimedia :: Video",
    ],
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
