from setuptools import find_packages, setup

setup(
    name="wiki-rag",
    version="1.0.0",
    packages=find_packages(),
    python_requires=">=3.12",
    description="Multi-Wiki RAG pipeline for MediaWiki-based wikis",
    entry_points={
        "console_scripts": [
            "wiki-rag=main:cli",
        ],
    },
)
