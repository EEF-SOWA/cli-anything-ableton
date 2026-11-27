from setuptools import find_namespace_packages, setup

setup(
    name="cli-anything-ableton",
    version="1.0.0",
    description="CLI-Anything agent harness for Ableton Live 12 (Live API + .als + Plugin DB)",
    packages=find_namespace_packages(include=["cli_anything.*"]),
    package_data={"cli_anything.ableton": ["skills/*.md"]},
    include_package_data=True,
    install_requires=[
        "click>=8.0.0",
        "prompt-toolkit>=3.0.0",
    ],
    entry_points={
        "console_scripts": [
            "cli-anything-ableton=cli_anything.ableton.ableton_cli:main",
        ],
    },
    python_requires=">=3.10",
)
