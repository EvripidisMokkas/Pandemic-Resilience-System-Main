from setuptools import setup, find_packages

setup(
    name="prs-client",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "requests>=2.25.0",
        "fhirclient>=3.2.0",
        "python-dateutil>=2.8.1",
    ],
    author="Pandemic Resilience System Team",
    author_email="support@pandemicresilience.example.com",
    description="Python SDK for the Pandemic Resilience System API",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    url="https://github.com/pandemic-resilience-system/prs-python-sdk",
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
    python_requires=">=3.6",
)
